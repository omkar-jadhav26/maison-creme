"""Read-only management reports for the classroom demo."""
import csv
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.core.exceptions import PermissionDenied
from django.db.models import Count, F, Sum, Case, When
from django.db.models.functions import TruncDate
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from . import models as m
from .profitability import analyse, export_rows

IST = ZoneInfo("Asia/Kolkata")
DAY = timedelta(days=1)


def money(value):
    return f"{value:,.2f}"


def build(start, end, grain):
    lower = datetime.combine(start, time.min, IST)
    upper = datetime.combine(end + DAY, time.min, IST)
    paid = m.Orders.objects.filter(payment_status="Paid").exclude(order_status="Cancelled")
    orders = paid.filter(order_date__gte=lower, order_date__lt=upper)
    expenses = m.Expenses.objects.filter(expense_status="Paid", expense_date__range=(start, end))
    totals = orders.aggregate(n=Count("pk"), gross=Sum("final_amount"), tax=Sum("tax_amount"))
    gross, tax = totals["gross"] or Decimal(0), totals["tax"] or Decimal(0)
    sales = gross - tax
    costs = expenses.aggregate(v=Sum("amount"))["v"] or Decimal(0)
    buyers = orders.values("customer_id").distinct()
    count = buyers.count()
    returning = buyers.filter(customer_id__in=paid.filter(order_date__lt=lower).values("customer_id")).count()
    lines = m.OrderItems.objects.filter(order__in=orders).exclude(item_status="Cancelled")
    # Only legacy items without a snapshot may use the original catalogue estimate.
    lines = lines.annotate(recorded_cost=Case(
        When(snapshot__isnull=True, then=F("product__cost_price")),
        default=F("snapshot__amount")))
    analysis, profit = analyse(orders, lines)
    covered = profit is not None
    margin = f"{profit * 100 / sales:.1f}%" if covered and sales > 0 else "N/A"
    cards = [
        ("Net sales", money(sales), "After discounts, before tax"),
        ("Paid orders", totals["n"], f"INR {money(gross)} including tax"),
        ("Paid expenses", money(costs), "By expense date"),
        ("Est. gross profit", money(profit) if covered else "N/A", f"Gross margin {margin}"),
    ]
    def bucket(d):
        if grain == "month":
            return d.replace(day=1)
        if grain == "week":
            return d - DAY * d.weekday()
        return d

    series = {bucket(start + i * DAY): Decimal(0) for i in range((end-start).days+1)}
    for row in orders.annotate(day=TruncDate("order_date", tzinfo=IST)).values("day").annotate(
            value=Sum(F("final_amount") - F("tax_amount"))).order_by("day"):
        series[bucket(row["day"])] += row["value"]
    peak = max(max(series.values()), Decimal("0.01"))
    points = [(max(d, start).isoformat(), money(v), max(0, int(v*100/peak))) for d, v in series.items()]
    methods = m.Payments.objects.filter(order__in=orders, payment_status="Completed")
    stock = m.Inventory.objects.filter(quantity_in_stock__lte=F("reorder_level")).select_related("ingredient")
    waste = m.RecipeIngredients.objects.filter(wastage_percentage__gt=0).select_related("ingredient")
    groups = [
        ("Top products", "Units", [(r["product__product_name"], r["v"]) for r in
         lines.values("product_id", "product__product_name").annotate(v=Sum("quantity")).order_by("-v", "product_id")[:10]]),
        ("Payment methods", "INR incl. tax", [(r["payment_method"], money(r["v"])) for r in
         methods.values("payment_method").annotate(v=Sum("amount_paid")).order_by("-v", "payment_method")]),
        ("Customers", "Buyers", [("First paid order in period", count-returning), ("Previously purchased", returning)]),
        ("Expense categories", "INR", [(r["expense_category__category_name"], money(r["v"])) for r in
         expenses.values("expense_category__category_name").annotate(v=Sum("amount")).order_by("-v", "expense_category_id")]),
        ("Low stock now", "Stock / reorder", [(x.ingredient.ingredient_name,
         f"{x.quantity_in_stock.normalize():f} / {x.reorder_level.normalize():f} {x.unit}") for x in stock.order_by("ingredient__ingredient_name")]),
        ("Recipe allowances now", "Waste %", [(f"{x.ingredient.ingredient_name} · Recipe #{x.recipe_id}",
         f"{x.wastage_percentage}%") for x in waste.order_by("-wastage_percentage", "pk")[:10]]),
    ]
    return dict(cards=cards, points=points, groups=groups, tax=money(tax), **analysis)


def export(data, fmt, start, end, grain):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.utils import simpleSplit
    from .report_files import financial_chart, workbook
    if fmt=="xlsx":
        return workbook(data,start,end,grain)
    rows = [("Summary", name, str(v)) for name, v, _ in data["cards"]]
    rows += [("Summary", "Tax", data["tax"]), ("Summary", "Margin", data["cards"][-1][2])]
    rows.extend(export_rows(data))
    rows += [(f"Sales per {grain}", d, v) for d, v, _ in data["points"]]
    rows += [(title+" / "+unit, label, str(val)) for title, unit, items in data["groups"] for label, val in items]
    response = HttpResponse(content_type="text/csv; charset=utf-8" if fmt=="csv" else "application/pdf")
    response["Content-Disposition"] = f'attachment; filename="Maison-{start}-{end}.{fmt}"'
    if fmt == "csv":
        response.write("\ufeff")
        writer = csv.writer(response)
        writer.writerow(["Demo INR", "From IST", "Through IST", "Section", "Metric", "Value"])
        for section, label, val in rows:
            if label.lstrip().startswith(("=", "+", "-", "@")):
                label = "'" + label
            writer.writerow(["Maison", start, end, section, label, val])
    else:
        pdf = Canvas(response, pagesize=(595, 842))
        pdf.setTitle("Maison Crème | Business Report")
        pdf.setAuthor("Maison Crème")
        pdf.setSubject("Business Analytics and Financial Reports")
        y = 0
        for section, label, val in rows:
            parts = simpleSplit(label, "Helvetica", 10, 206)
            values = simpleSplit(val, "Helvetica", 10, 140)
            height = max(len(parts), len(values))*13 + 9
            if y-height < 45:
                if y:
                    pdf.showPage()
                pdf.setFillColorRGB(.2,.13,.1)
                pdf.rect(0, 752, 595, 90, fill=1, stroke=0)
                pdf.setFillColorRGB(1,.96,.88)
                pdf.setFont("Times-Roman", 23)
                pdf.drawString(30,805,"Maison Crème   /   Business report")
                pdf.setFont("Helvetica",10)
                pdf.drawString(30,778,f"DEMO    {start} to {end}    IST    /    INR    /    Paid orders by order date")
                pdf.setFillColorRGB(.22,.16,.13)
                pdf.drawString(30,22,"Profit uses checkout costs or legacy catalogue estimates. Expenses are separate.")
                pdf.drawRightString(565,22,str(pdf.getPageNumber()))
                y=729
                if pdf.getPageNumber()==1:
                    financial_chart(pdf,data,grain)
                    y=456
            pdf.setFont("Helvetica",9)
            pdf.drawString(30,y,section)
            pdf.setFont("Helvetica",10)
            for i, line in enumerate(parts):
                pdf.drawString(200,y-i*13,line)
            for i, line in enumerate(values):
                pdf.drawRightString(565,y-i*13,line)
            y-=height
        pdf.save()
    return response


@require_GET
def reports(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    today = timezone.localdate(timezone=IST)
    q = request.GET
    try:
        start = date.fromisoformat(q.get("start", str(today-29*DAY)))
        end = date.fromisoformat(q.get("end", str(today)))
        if start.year < 1900 or end > today or not 0 <= (end-start).days < 366:
            raise ValueError
    except ValueError:
        return HttpResponseBadRequest("Choose 1 to 366 days ending today or earlier (IST).")
    grain = q.get("grain", "day")
    fmt = q.get("format", "")
    if grain not in ("day","week","month") or fmt not in ("","csv","pdf","xlsx"):
        return HttpResponseBadRequest("Invalid report options.")
    data = build(start, end, grain)
    if fmt:
        return export(data, fmt, start, end, grain)
    return render(request, "admin/reports.html", dict(data, start=str(start), end=str(end),
        today=str(today), grain=grain, grains=["day","week","month"],
        series=[[d,float(v.replace(",",""))] for d,v,_ in data["points"]], query=urlencode(dict(start=start,end=end,grain=grain))))
