"""Owner-only what-if calculations. Draft data is supplied by the local runner only."""
from decimal import Decimal as D
from django import forms
from django.core import signing
from .approvals import review, SALT
from django.conf import settings
from django.core.exceptions import ValidationError, PermissionDenied
from django.http import HttpResponseBadRequest
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET
from . import models as m
from .costing import Line, Rate, estimate, recipe_estimate, money, selling_pack
from .reports import IST


class Inputs(forms.Form):
    labour = forms.DecimalField(required=False, min_value=0, max_digits=9, decimal_places=2)
    electricity = forms.DecimalField(required=False, min_value=0, max_digits=9, decimal_places=2)
    packaging = forms.DecimalField(required=False, min_value=0, max_digits=9, decimal_places=2)


def draft_estimate(data, row, extras):
    items = {x['name']: x for x in data['items']}
    lines = []
    for name, quantity, waste in row['lines']:
        x = items[name]
        unit = {'kg':'g', 'litre':'ml', 'piece':'piece'}[x['unit']]
        source = f"Snapshot #{x['ref']}" if x['ref'] else 'Sample'
        warning = 'Purchase #2 has a header discrepancy. Check flour pricing.' if x['ref']=='2' else ''
        rate = Rate(D(str(x['price'])), x['unit'], source, warning)
        lines.append(Line(name, D(str(quantity)), unit, D(str(waste)), rate))
    return estimate(lines, row['yieldQty'], row['pack'], **extras)


@require_GET
def costing(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    data = getattr(settings, 'LOCAL_COSTING_FIXTURE', None)
    mode = request.GET.get('mode', 'draft' if data else 'received')
    draft = mode == 'draft'
    if mode not in ('draft','received') or (draft and not data):
        return HttpResponseBadRequest('Unknown source')
    if draft:
        options = {str(n): r['name'] for n,r in enumerate(data['recipes'],1)}
    else:
        active = {str(r.pk):r for r in m.Recipes.objects.filter(status='Active')
                  .select_related('product').order_by('pk')}
        options = {key:r.recipe_name for key,r in active.items()}
    key = request.GET.get('recipe', next(iter(options), ''))
    if key not in options:
        if not options and not key:
            return render(request,'admin/costing.html',dict(available=bool(data)))
        return HttpResponseBadRequest('Unknown recipe')
    if draft:
        row = data['recipes'][int(key)-1]
        product = m.Products.objects.get(pk=row['id'])
        output, measure, label = row['yieldQty'], row['measure'], row['label']
    else:
        recipe = active[key]
        product = recipe.product
        output, measure, label = recipe.batch_quantity, recipe.batch_unit, 'production unit'
        pack = selling_pack(recipe)
        if pack == 5:
            label = 'pack of 5 cookies'
    form = Inputs(request.GET)
    context = dict(options=options, selected=key, name=options[key], draft=draft,
                   available=bool(data), mode=mode, form=form, output=output,
                   measure=measure, label=label, product=product)
    history = m.CostApproval.objects.filter(product=product).order_by('-revision')
    last = history.first()
    context.update(history=history, current=last.amount if last else product.cost_price,
                   local_demo=bool(data))
    if form.is_valid():
        try:
            result = (draft_estimate(data,row,form.cleaned_data) if draft else
                      recipe_estimate(recipe.pk,timezone.localdate(timezone=IST),pack,**form.cleaned_data))
            context.update(result)
            full = result['estimated_unit_cost']
            context['lines'] = [(n,format(q.normalize(),'f'),u,r,c) for n,q,u,r,c in result['lines']]
            cake = not draft and (measure or '').strip().lower() == 'cake'
            if cake:
                basis = review(request.user,product,recipe,form.cleaned_data,result,last)
                if basis:
                    context['quote'] = signing.dumps(basis,salt=SALT,compress=True)
            if ((draft and product.pk not in (3,4)) or
                    (not draft and (cake or pack == 5) and not result['warnings'])) and full is not None and product.selling_price>0:
                context['profit'] = product.selling_price-full
                context['margin'] = money(100*(product.selling_price-full)/product.selling_price)
        except ValidationError as exc:
            context['error'] = ' '.join(exc.messages)
    return render(request,'admin/costing.html',context)
