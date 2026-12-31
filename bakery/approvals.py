"""Recheck each owner-confirmed received-cost estimate inside a transaction."""
from decimal import Decimal
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from . import models as m
from .costing import recipe_estimate
from .reports import IST

SALT = 'bakery.cost.review.v1'


def review(user, product, recipe, extras, result, last):
    amount = result['estimated_unit_cost']
    old = last.amount if last else product.cost_price
    if result.get('demo_receipts'):
        return None
    if not amount or amount <= 0 or amount >= 100000000 or result['warnings'] or result['missing']:
        return None
    # Pieces may be sold by the pack. Only whole-cake recipes are mapped here.
    if recipe.product_id != product.pk or recipe.batch_unit.strip().lower() != 'cake':
        return None
    if amount == old:
        return None
    return dict(actor=user.pk, product=product.pk, recipe=recipe.pk, name=recipe.recipe_name,
                previous=str(old), amount=str(amount), revision=(last.revision if last else 0)+1,
                selling=str(product.selling_price), yield_size=str(recipe.batch_quantity),
                extras={k:str(v) for k,v in extras.items()},
                lines=[[name,str(q),unit,str(rate.value),rate.unit,rate.source,str(cost)]
                       for name,q,unit,rate,cost in result['lines']])


@require_POST
@transaction.atomic
def approve(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    try:
        data = signing.loads(request.POST.get('quote',''), salt=SALT, max_age=600)
        if data['actor'] != request.user.pk or request.POST.get('confirm') != 'yes':
            raise PermissionDenied
        product = m.Products.objects.select_for_update().get(pk=data['product'])
        recipe = m.Recipes.objects.select_for_update().get(pk=data['recipe'],status='Active',product=product)
        last = m.CostApproval.objects.filter(product=product).order_by('-revision').first()
        extras = {k:Decimal(v) for k,v in data['extras'].items()}
        result = recipe_estimate(recipe.pk,timezone.localdate(timezone=IST),1,**extras)
        current = review(request.user,product,recipe,extras,result,last)
        if data != current:
            raise ValidationError('Stale review')
        m.CostApproval.objects.create(product=product, recipe=recipe,
            previous=last.amount if last else product.cost_price, amount=result['estimated_unit_cost'],
            revision=data['revision'], actor=request.user.get_username(), actor_id=request.user.pk,
            basis=data)
    except (signing.BadSignature, ValidationError, m.Recipes.DoesNotExist, m.Products.DoesNotExist):
        return HttpResponse('Review expired, changed or already submitted. Return to costing and recalculate.',status=409)
    return redirect(reverse('studio_costing')+'?mode=received&recipe='+str(recipe.pk))
