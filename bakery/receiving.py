"""Full receipts through the transactional Django admin change form."""
from decimal import Decimal, ROUND_HALF_UP
from django import forms
from django.db import connection
from django.utils import timezone
from . import models as m
from .production import convert, require

LIMIT = Decimal('100000000')


def price(item):
    require(item.quantity > 0 and item.unit_price >= 0 and item.discount_amount >= 0,
            'Check the quantity, unit price and discount.')
    total = (item.quantity * item.unit_price - item.discount_amount).quantize(
        Decimal('0.01'), rounding=ROUND_HALF_UP)
    require(0 <= total < LIMIT, 'Check the discount or line total.')
    return total


class Lines(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        if self.errors and any(self.errors):
            return
        total = Decimal(0)
        for form in self.forms:
            if not form.cleaned_data or self._should_delete_form(form):
                continue
            item = form.instance
            row = m.Inventory.objects.filter(ingredient_id=item.ingredient_id).first()
            require(row, 'Set up inventory for each ingredient first.')
            convert(item.quantity, item.unit, row.unit)
            require(not item.expiry_date or item.expiry_date >= timezone.localdate(),
                    'Check the item expiry date.')
            item.line_total = price(item)
            total += item.line_total
        require(total < LIMIT, 'Invoice exceeds the total cost limit.')
        self.instance.total_cost = total


def plan(purchase):
    require(connection.in_atomic_block, 'A receipt requires an atomic transaction.')
    today = timezone.localdate()
    require(purchase.purchase_date <= today, 'Check the purchase date.')
    require(not m.StockTransactions.objects.filter(reference_type__iexact='PURCHASE',
            reference_id=purchase.pk).exists(), 'Stock already recorded for this purchase.')
    items = list(m.PurchaseItems.objects.select_for_update().filter(
        purchase=purchase).order_by('ingredient_id', 'pk'))
    require(items, 'This purchase has no items.')
    require(all(price(i) == i.line_total for i in items) and
            sum(i.line_total for i in items) == purchase.total_cost,
            'Invoice and item totals differ. Review the original purchase before receiving it.')
    rows = {r.ingredient_id: r for r in m.Inventory.objects.select_for_update().filter(
        ingredient_id__in=[i.ingredient_id for i in items]).order_by('ingredient_id')}
    entries = []
    for i in items:
        r = rows.get(i.ingredient_id)
        require(r, 'Missing inventory record.')
        require(not i.expiry_date or i.expiry_date >= today, 'Cannot receive expired items.')
        amount = convert(i.quantity, i.unit, r.unit)
        require(0 < amount < LIMIT and len(r.unit) <= 20, 'Invalid stock amount or unit.')
        if r.quantity_in_stock == 0:
            r.expiry_date = i.expiry_date
        elif i.expiry_date and (not r.expiry_date or i.expiry_date < r.expiry_date):
            r.expiry_date = i.expiry_date
        r.quantity_in_stock += amount
        require(0 < r.quantity_in_stock < LIMIT and r.quantity_in_stock <= r.max_stock_level,
                f'{i.ingredient} exceeds the stock limit. Review capacity before receiving.')
        r.stock_status = 'Low Stock' if r.quantity_in_stock <= r.reorder_level else 'In Stock'
        r.last_purchase_date = today
        entries.append((r, amount, i.batch_number))
    return rows, entries


class ReceiptForm(forms.ModelForm):
    purchase_status = forms.ChoiceField(choices=[('Ordered', 'Ordered'), ('Received', 'Received')])

    class Meta:
        model = m.Purchases
        fields = ('purchase_status', 'expected_delivery_date', 'remarks')

    def clean(self):
        data = super().clean()
        current = m.Purchases.objects.select_for_update().get(pk=self.instance.pk)
        require(current.purchase_status == 'Ordered', 'Purchase already closed. Refresh the list.')
        if data.get('purchase_status') == 'Received':
            self.receipt = plan(current)
        return data

    def _post_clean(self):
        super()._post_clean()
        if self.errors:
            self.instance.purchase_status = 'Ordered'


def post(purchase, receipt):
    rows, entries = receipt
    for row in rows.values():
        row.save(update_fields=['quantity_in_stock', 'last_purchase_date', 'expiry_date',
                                'stock_status', 'last_updated'])
    for row, amount, batch in entries:
        m.StockTransactions.objects.create(ingredient_id=row.ingredient_id,
            transaction_type='IN', quantity=amount, unit=row.unit,
            reference_type='PURCHASE', reference_id=purchase.pk,
            recorded_by_id=purchase.employee_id, remarks=f'{purchase.invoice_number} / {batch}')
