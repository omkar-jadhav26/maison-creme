"""Batch consumption. Called inside the Django admin change-form transaction."""
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import connection
from django.utils import timezone
from . import models as m

UNITS = {}
for family, scale, aliases in [
    ('mass', 1, 'g gm gram grams'), ('mass', 1000, 'kg kgs kilogram kilograms'),
    ('volume', 1, 'ml millilitre millilitres milliliter milliliters'),
    ('volume', 1000, 'l lt ltr liter liters litre litres'),
    ('count', 1, 'pc pcs piece pieces unit units'),
]:
    for alias in aliases.split():
        UNITS[alias] = (family, scale)


def number(value):
    return format(value.normalize(), 'f')


def require(ok, message):
    if not ok:
        raise ValidationError(message)


def convert(value, source, target):
    a = UNITS.get(source.strip().lower())
    b = UNITS.get(target.strip().lower())
    require(a and b and a[0] == b[0], f'Check units: {source} to {target}.')
    return value * a[1] / b[1]


def plan(batch):
    require(connection.in_atomic_block, 'Batch completion requires a transaction.')
    if connection.vendor == 'postgresql':
        with connection.cursor() as cur:
            cur.execute("""SELECT count(*) FROM information_schema.columns
                WHERE table_schema=current_schema() AND numeric_scale>=6
                AND numeric_precision-numeric_scale>=8 AND (table_name,column_name)
                IN (('inventory','quantity_in_stock'),('stock_transactions','quantity'))""")
            require(cur.fetchone()[0] == 2, 'Stock precision upgrade required before completion.')
    else:
        require(connection.vendor == 'sqlite' and str(connection.settings_dict['NAME']).startswith('file:memorydb_step29'),
                'Use the isolated Step 29 preview or upgraded PostgreSQL.')
    require(batch.produced_quantity and batch.produced_quantity > 0, 'Enter the actual quantity produced.')
    require(batch.start_time <= timezone.now() and batch.production_date <= timezone.localdate(),
            'Production cannot be completed in the future.')
    require(not m.StockTransactions.objects.filter(reference_type='PRODUCTION', reference_id=batch.pk).exists(),
            'Stock already recorded for this batch.')
    recipe = m.Recipes.objects.select_for_update().get(pk=batch.recipe_id)
    require(recipe.status == 'Active' and recipe.batch_quantity and recipe.batch_quantity > 0,
            'Choose an active recipe with a positive batch yield.')
    lines = list(m.RecipeIngredients.objects.select_for_update().filter(
        recipe=recipe, is_optional=False).order_by('pk'))
    require(lines, 'No required ingredients linked to this recipe.')
    stocks = {s.ingredient_id:s for s in m.Inventory.objects.select_for_update().filter(
        ingredient_id__in=[x.ingredient_id for x in lines]).order_by('ingredient_id')}
    totals = {}
    for line in lines:
        key = line.ingredient_id
        require(key in stocks, f'Missing inventory for ingredient {key}.')
        waste = line.wastage_percentage or Decimal(0)
        require(line.quantity_required > 0 and 0 <= waste <= 100, 'Check recipe quantities and waste.')
        amount = convert(line.quantity_required, line.unit, stocks[key].unit)
        totals[key] = totals.get(key, Decimal(0)) + amount * (100 + waste) / 100
    result = []
    for key, base in totals.items():
        row = stocks[key]
        amount = base * batch.produced_quantity / recipe.batch_quantity
        require(amount > 0 and amount <= row.quantity_in_stock,
                f'Insufficient {row.ingredient}: need {number(amount)} {row.unit}, have {number(row.quantity_in_stock)} {row.unit}. Batch unchanged.')
        require(amount == amount.quantize(Decimal('0.000001')),
                'Choose a batch size representable at six decimal places.')
        result.append((row, amount))
    return result


def consume(batch, plan_rows):
    warnings = []
    for row, amount in plan_rows:
        row.quantity_in_stock -= amount
        row.stock_status = ('Out of Stock' if row.quantity_in_stock == 0 else
                            'Low Stock' if row.quantity_in_stock <= row.reorder_level else 'In Stock')
        row.save(update_fields=['quantity_in_stock', 'stock_status', 'last_updated'])
        m.StockTransactions.objects.create(ingredient_id=row.ingredient_id, transaction_type='OUT',
            quantity=amount, unit=row.unit, reference_type='PRODUCTION', reference_id=batch.pk,
            recorded_by_id=batch.produced_by_id, remarks=f'Production batch {batch.batch_code}')
        if row.stock_status != 'In Stock':
            warnings.append(f'{row.ingredient}: {row.stock_status} ({row.quantity_in_stock.normalize():f} {row.unit})')
    return warnings
