"""Read-only dashboard. Query aggregates only for active superusers."""
from datetime import date
from django import template
from django.db.models import Sum, Count, F
from django.db.models.functions import TruncMonth
from django.utils import timezone
from bakery import models as m

register = template.Library()
GROUPS = [
    ('Sales', 'Orders OrderItems Payments Deliveries Customers CustomerFeedback', 'shopping-bag list-checks wallet truck users star'),
    ('Shop', 'Products Categories ProductImages CustomCakeRequests ContactMessages NewsletterSubscribers', 'croissant tags image cake mail send'),
    ('Kitchen', 'Inventory Ingredients StockTransactions Recipes RecipeIngredients ProductionBatches', 'boxes wheat arrow-left-right notebook-text list chef-hat'),
    ('Business', 'Expenses ExpenseCategories Purchases PurchaseItems Suppliers Employees', 'receipt folder shopping-cart package factory contact'),
    ('Access', 'UserAccounts User Group', 'user-check user-round users-round')
]
COVERS = {'PRD001':7,'PRD002':16,'PRD003':17,'PRD004':18,'PRD005':19}


@register.filter
def inr(value):
    amount, fraction = f"{value or 0:.2f}".split(".")
    part, tail = amount[:-3], amount[-3:]
    while part:
        tail = part[-2:] + "," + tail
        part = part[:-2]
    return "₹" + tail + ("" if fraction == "00" else "." + fraction)


def shift(day, n):
    year, month = divmod(day.year * 12 + day.month - 1 + n, 12)
    return date(year, month+1, 1)


def series(qs, field, amount, months, end):
    grouped = qs.filter(**{field+'__gte': months[0], field+'__lt': end}).annotate(
        month=TruncMonth(field)).values('month').annotate(total=Sum(amount)).order_by()
    values = {row['month']: float(row['total']) for row in grouped}
    return [values.get(day, 0) for day in months]


@register.simple_tag(takes_context=True)
def studio_data(context):
    user = context['request'].user
    if not (user.is_active and user.is_staff and user.is_superuser):
        return {}
    menu = {item['object_name']:item for app in context['app_list'] for item in app['models']}
    groups = []
    for title, models, icons in GROUPS:
        links = [(menu[n]['admin_url'], menu[n]['name'], icon)
                 for n,icon in zip(models.split(),icons.split()) if n in menu]
        groups.append((title,links))
    paid = m.Payments.objects.filter(payment_status__iexact='Completed')
    costs = m.Expenses.objects.filter(expense_status__iexact='Paid')
    orders = m.Orders.objects.all()
    low = m.Inventory.objects.filter(quantity_in_stock__lte=F('reorder_level')).select_related('ingredient')
    day = timezone.localdate()
    months = [shift(day, i) for i in range(-11,1)]
    end = shift(day,1)
    statuses = list(orders.values('order_status').annotate(num=Count('pk')).order_by('-num','order_status'))
    chart = dict(labels=[x.strftime('%b %y') for x in months],
                 receipts=series(paid,'payment_date','amount_paid',months,end),
                 expenses=series(costs,'expense_date','amount',months,end),
                 statuses=statuses)
    top = list(m.OrderItems.objects.filter(order__order_status__iexact='Completed')
               .exclude(item_status__iexact='Cancelled')
               .values('product_id','product__product_name','product__product_code')
               .annotate(units=Sum('quantity')).order_by('-units','product_id')[:5])
    for row in top:
        row['cover'] = COVERS.get(row['product__product_code'],15)
    return dict(groups=groups, chart=chart, revenue=paid.aggregate(v=Sum('amount_paid'))['v'] or 0,
                costs=costs.aggregate(v=Sum('amount'))['v'] or 0,
                count=sum(x['num'] for x in statuses), customers=m.Customers.objects.count(),
                pending=orders.filter(order_status__iexact='Pending').count(),
                products=m.Products.objects.count(), low_count=low.count(),
                alerts=low.order_by('ingredient__ingredient_name')[:5], top=top,
                orders=orders.select_related('customer').order_by('-order_date','-pk')[:6],
                transactions=m.Payments.objects.order_by('-payment_date','-pk')[:5])
