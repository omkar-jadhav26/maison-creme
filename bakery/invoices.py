"""Private demo invoices. No stored PDFs or publicly accessible file URLs."""
import logging
import os
from io import BytesIO

from django.core.mail import EmailMessage, get_connection
from django.core.validators import validate_email
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import simpleSplit

from . import models as m

log = logging.getLogger(__name__)


def number(order):
    return f"MC-{order.pk:06d}"


def pdf(order):
    output = BytesIO()
    page = Canvas(output, pagesize=A4)
    page.setTitle("Maison Crème | " + number(order))

    def label(x, y, value, size=10, font="Helvetica", right=False, ink="#37261e"):
        page.setFillColor(ink)
        page.setFont(font, size)
        draw = page.drawRightString if right else page.drawString
        draw(x, y, " ".join(str(value).split()))

    def header():
        page.setFillColor("#38251f")
        page.rect(0, 736, 596, 106, fill=1, stroke=0)
        label(44, 784, "Maison Crème", 29, "Times-Bold", ink="#fff8ee")
        label(45, 760, "B A K E R Y    /    S T U D I O", 9, ink="#eec88b")
        label(551, 793, "DEMO INVOICE", 10, "Helvetica-Bold", True, "#eec88b")
        label(551, 765, number(order), 18, "Helvetica", True, "#ffffff")
        label(44, 43, "Classroom simulation only  /  No real payment collected", 9)
        label(551, 43, f"Page {page.getPageNumber()}", 9, right=True)
        label(44, 700, "CUSTOMER", 9, "Helvetica-Bold")
        label(551, 700, timezone.localtime(order.order_date).strftime("%d %b %Y  %H:%M IST"), right=True)
        for i, part in enumerate(simpleSplit(" ".join(str(order.customer).split()), "Helvetica", 11, 285)):
            label(44, 679-i*14, part, 11)
        label(551, 678, order.order_type + "  /  Payment " + order.payment_status, right=True)
        label(551, 659, "Order " + order.order_status, right=True)
        page.setFillColor("#f5eee2")
        page.rect(39, 571, 517, 29, fill=1, stroke=0)
        for x, title in [(46,"PRODUCT"), (330,"QTY"), (435,"UNIT (INR)"), (548,"GROSS (INR)")]:
            label(x, 582, title, 9, "Helvetica-Bold", x != 46)
        return 549

    y = header()
    for item in m.OrderItems.objects.filter(order=order).order_by("pk"):
        parts = simpleSplit(" ".join(item.product_name.split()), "Helvetica", 10, 248) or ["Item"]
        if y - 14*len(parts) < 78:
            page.showPage()
            y = header()
        label(330, y, item.quantity, right=True)
        label(435, y, f"{item.unit_price:,.2f}", right=True)
        label(548, y, f"{item.unit_price*item.quantity:,.2f}", right=True)
        for part in parts:
            label(46, y, part)
            y -= 14
        y -= 12
    if y < 210:
        page.showPage()
        y = header()
    page.setStrokeColor("#bea47e")
    page.line(44, y, 551, y)
    for title, amount in [("Subtotal", order.total_amount), ("Discount", -order.discount_amount),
                          ("Tax", order.tax_amount), ("Total (INR)", order.final_amount)]:
        y -= 26
        face = "Helvetica-Bold" if title.startswith("Total") else "Helvetica"
        label(330, y, title, 12, face)
        label(548, y, f"{amount:,.2f}", 12, face, True)
    label(44, y-24, "Thank you for choosing Maison Crème.", 14, "Times-Italic")
    page.save()
    return output.getvalue()


@never_cache
@require_GET
def download(request, pk):
    from .storefront import account
    rows = m.Orders.objects.select_related("customer")
    if not (request.user.is_active and request.user.is_staff and
            (request.user.has_perm("bakery.view_orders") or request.user.has_perm("bakery.change_orders"))):
        owner = account(request)
        if not owner:
            raise Http404
        rows = rows.filter(customer_id=owner.customer_id)
    order = get_object_or_404(rows, pk=pk)
    response = HttpResponse(pdf(order), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{number(order)}.pdf"'
    return response


def email_invoice(pk, recipient, update=None):
    # The demo accepts unverified account emails. Restrict sending to approved addresses.
    approved = {s.strip().lower() for s in os.getenv("INVOICE_RECIPIENTS", "").split(",") if s.strip()}
    if recipient.lower() not in approved:
        return
    try:
        sender = os.environ["INVOICE_GMAIL"].strip()
        validate_email(sender)
        validate_email(recipient)
        order = m.Orders.objects.select_related("customer").get(pk=pk, customer__email=recipient)
        connection = get_connection(
            "django.core.mail.backends.smtp.EmailBackend", host="smtp.gmail.com",
            port=587, use_tls=True, timeout=8, username=sender,
            password=os.environ["INVOICE_APP_PASSWORD"].replace(" ", ""))
        intro = update or "Thank you for your order! Your invoice is attached."
        kind = "Order update" if update else "Demo order"
        message = EmailMessage(
            f"Maison Crème | {kind} {number(order)}",
            f"{intro}\n\n"
            f"Total: INR {order.final_amount:,.2f}\nPayment: {order.payment_status}\n"
            "Classroom simulation only. No real payment was collected.",
            f"Maison Crème <{sender}>", [recipient], connection=connection)
        if not update:
            message.attach(number(order)+".pdf", pdf(order), "application/pdf")
        if not message.send():
            log.warning("Invoice not sent for order %s", pk)
    except Exception as exc:
        log.warning("Invoice email failed for order %s (%s)", pk, type(exc).__name__)
