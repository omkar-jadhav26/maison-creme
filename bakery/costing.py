"""Read-only batch estimates. All extras are per batch, except packaging per sale."""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP
from collections import defaultdict
from django.core.exceptions import ValidationError
from django.db.models.functions import Trim, Upper
from .production import convert, require
from .receiving import price
from . import models as m


def money(value):
    return value.quantize(D('0.01'), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Rate:
    value: D
    unit: str
    source: str
    warning: str = ''
    demo: bool = False


@dataclass(frozen=True)
class Line:
    name: str
    amount: D
    unit: str
    waste: D
    rate: Rate | None


def estimate(lines, output, pack, *, labour=None, electricity=None, packaging=None):
    """Output and pack must share a unit. None means unknown, including for extras."""
    output, pack = D(output), D(pack)
    require(output > 0 and pack > 0 and output % pack == 0, 'Check yield and whole packs.')
    count = output / pack
    details, missing, warnings = [], [], []
    total = D(0)
    for line in lines:
        require(line.amount > 0 and 0 <= line.waste <= 100, 'Invalid quantity or waste.')
        adjusted = D(line.amount) * (100 + D(line.waste)) / 100
        rate = line.rate
        cost = None
        if rate is None:
            missing.append(line.name)
        else:
            require(rate.value > 0, 'Review non-positive ingredient prices.')
            cost = convert(adjusted, line.unit, rate.unit) * rate.value
            total += cost
            if rate.warning and rate.warning not in warnings:
                warnings.append(rate.warning)
        details.append((line.name, adjusted, line.unit, rate, cost))
    require(details, 'No required ingredients.')
    extras = (labour, electricity, packaging)
    require(all(x is None or D(x) >= 0 for x in extras), 'Negative additional cost.')
    full = None
    if not missing and None not in extras:
        full = money((total + D(labour) + D(electricity)) / count + D(packaging))
    return dict(units=count, lines=details, missing=missing, warnings=warnings,
                batch=None if missing else money(total),
                ingredients=None if missing else money(total / count),
                estimated_unit_cost=full)


def selling_pack(recipe):
    # The original cookie batch yields pieces. Pack-yield recipes already count packs.
    if (recipe.product_id == 4 and recipe.recipe_code == 'REC004'
            and recipe.product.product_name.strip().casefold() == 'butter cookies'
            and (recipe.batch_unit or '').strip().lower() in ('piece', 'pieces')):
        return 5
    return 1


def receipt_warnings(receipts):
    """Compare every line of each selected receipt with its linked inbound stock."""
    expected, credited = defaultdict(lambda: defaultdict(D)), defaultdict(lambda: defaultdict(D))
    totals, problems = defaultdict(D), defaultdict(list)
    items = m.PurchaseItems.objects.filter(purchase_id__in=receipts).select_related('ingredient')
    for item in items:
        pk = item.purchase_id
        try:
            require(price(item) == item.line_total and item.line_total > 0, 'Invalid line.')
            totals[pk] += item.line_total
            expected[pk][item.ingredient_id] += convert(
                item.quantity, item.unit, item.ingredient.unit_of_measure)
        except ValidationError:
            problems[pk].append('invalid purchase line')
    movements = (m.StockTransactions.objects.filter(reference_id__in=receipts)
                 .annotate(ref=Upper(Trim('reference_type'))).filter(ref='PURCHASE')
                 .select_related('ingredient'))
    for movement in movements:
        pk = movement.reference_id
        try:
            require(movement.transaction_type == 'IN' and movement.quantity > 0, 'Invalid credit.')
            credited[pk][movement.ingredient_id] += convert(
                movement.quantity, movement.unit, movement.ingredient.unit_of_measure)
        except ValidationError:
            problems[pk].append('invalid stock movement')
    for pk, receipt in receipts.items():
        if totals[pk] != receipt.total_cost:
            problems[pk].append('header differs from line totals')
        if not credited[pk]:
            problems[pk].append('no linked stock credit')
        elif credited[pk] != expected[pk]:
            problems[pk].append('stock credits differ from purchase lines')
    return {pk: f"Purchase #{pk} {', '.join(dict.fromkeys(notes))}. Review before approval."
            for pk, notes in problems.items() if notes}


def received_rates(ids, through):
    """Latest received purchase by purchase date, breaking ties by ID.
    Blend multiple lots of the same ingredient on that purchase by quantity.
    """
    rows = list(m.PurchaseItems.objects.filter(
        ingredient_id__in=ids, purchase__purchase_status='Received',
        purchase__purchase_date__lte=through).select_related('purchase', 'ingredient')
        .order_by('ingredient_id', '-purchase__purchase_date', '-purchase_id', 'pk'))
    lots = {}
    for row in rows:
        group = lots.setdefault(row.ingredient_id, [])
        if not group or row.purchase_id == group[0].purchase_id:
            group.append(row)
    warnings = receipt_warnings({g[0].purchase_id: g[0].purchase for g in lots.values()})
    rates = {}
    for key, group in lots.items():
        unit = group[0].ingredient.unit_of_measure
        receipt = group[0].purchase
        amount = cost = D(0)
        for row in group:
            require(price(row) == row.line_total and row.line_total > 0,
                    f'Review purchase line {row.pk}.')
            amount += convert(row.quantity, row.unit, unit)
            cost += row.line_total
        rates[key] = Rate(cost / amount, unit, f'Received #{receipt.pk}',
                          warnings.get(receipt.pk, ''),
                          (receipt.invoice_number or '').upper().startswith('DEMO-D6-'))
    return rates


def recipe_estimate(recipe_id, through, pack, **extras):
    """Current active recipe using received purchases dated through the cutoff."""
    recipe = m.Recipes.objects.get(pk=recipe_id, status='Active')
    require(recipe.batch_quantity and recipe.batch_unit, 'Missing recipe yield or unit.')
    rows = list(m.RecipeIngredients.objects.filter(recipe=recipe).select_related('ingredient')
                .order_by('pk'))
    require(all(row.is_optional is not None for row in rows), 'Confirm optional ingredients.')
    rows = [row for row in rows if not row.is_optional]
    rates = received_rates([row.ingredient_id for row in rows], through)
    lines = [Line(row.ingredient.ingredient_name, row.quantity_required, row.unit,
                  row.wastage_percentage or D(0), rates.get(row.ingredient_id)) for row in rows]
    result = estimate(lines, recipe.batch_quantity, pack, **extras)
    result['demo_receipts'] = any(rate.demo for rate in rates.values())
    return result
