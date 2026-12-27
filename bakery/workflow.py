"""Admin changes run inside Django's atomic change form transaction."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from . import models as m
from .invoices import email_invoice

ORDERS = ("Pending", "Processing", "Baking", "Ready", "Completed", "Cancelled")
DELIVERIES = ("Scheduled", "Assigned", "Out for Delivery", "Delivered", "Rescheduled", "Cancelled")
MOVES = {
    "Pending": {"Processing", "Cancelled"},
    "Processing": {"Baking", "Ready", "Cancelled"},
    "Baking": {"Ready", "Cancelled"},
    "Ready": {"Completed", "Cancelled"},
}
ROUTES = {
    "Scheduled": {"Assigned", "Rescheduled", "Cancelled"},
    "Assigned": {"Rescheduled", "Out for Delivery", "Cancelled"},
    "Rescheduled": {"Assigned", "Out for Delivery", "Cancelled"},
    "Out for Delivery": {"Delivered"},
}


def status(value, options):
    key = value.strip().rstrip(".").strip().casefold()
    return next((s for s in options if s.casefold() == key), None)


def check(condition, message):
    if not condition:
        raise ValidationError(message)


def prepare(form, data):
    # Always lock the order first so simultaneous staff edits serialize.
    obj = form.instance
    dispatch = isinstance(obj, m.Deliveries)
    pk = obj.order_id
    order = m.Orders.objects.select_for_update().get(pk=pk)
    check(not m.Payments.objects.filter(order_id=pk, payment_method='Razorpay',
          payment_status='Pending').exists(), 'Awaiting Razorpay confirmation. Check payment before fulfillment.')
    rows = list(m.Deliveries.objects.select_for_update().filter(order_id=pk))
    check(len(rows) == int(order.order_type == "Delivery"),
          "Expected one delivery for a delivery order and none for takeaway. Review the records.")
    delivery = rows[0] if rows else None
    check(not delivery or delivery.customer_id == order.customer_id, "Delivery customer mismatch.")
    current = delivery if dispatch else order
    check(current and current.pk == obj.pk and all(
        getattr(obj, f.attname) == getattr(current, f.attname) for f in obj._meta.fields),
        "Record changed. Refresh and try again.")
    old = status(order.order_status, ORDERS)
    route = status(delivery.delivery_status, DELIVERIES) if delivery else None
    check(old and (not delivery or route), "Unrecognized status. Review this record first.")
    new = data.get("order_status", old)
    target = data.get("delivery_status", route)
    cash = data.get("confirm_cash", False)
    employee = data.get("employee")
    if employee and employee.pk != obj.employee_id:
        check(employee.status == "Active", "Select an active employee.")
    if old in ("Cancelled", "Completed"):
        check(not dispatch and old == new == "Completed" and cash and
              obj.employee_id == getattr(employee, "pk", None),
              "Final orders are locked. Only outstanding cash can be confirmed on a completed order.")
    if dispatch:
        check(route not in ("Delivered", "Cancelled"), "Final deliveries are locked.")
        if target == "Scheduled" and employee:
            target = data["delivery_status"] = "Assigned"
        check(target == route or target in ROUTES.get(route, set()),
              "Assign before dispatch. Once dispatched, only Delivered is allowed.")
        if target in ("Assigned", "Out for Delivery", "Delivered"):
            check(employee and employee.status == "Active", "Select an active delivery employee.")
        if target in ("Out for Delivery", "Delivered"):
            check(old == "Ready", "Mark the order Ready before dispatch.")
        if target == "Delivered":
            day = data.get("delivered_date") or timezone.localdate()
            check(timezone.localdate(order.order_date) <= day <= timezone.localdate(),
                  "Delivery date must be between the order date and today.")
            data["delivered_date"] = day
            new = "Completed"
        else:
            check(not data.get("delivered_date"), "Only delivered orders have a delivery date.")
        if target == "Cancelled":
            new = "Cancelled"
    if new != old:
        check(new in MOVES.get(old, set()), "Invalid order step. Start with Processing, then Baking or Ready.")
        if new == "Completed" and delivery:
            check(dispatch and target == "Delivered", "Complete this order by marking its delivery Delivered.")
    payment = None
    if new == "Cancelled" or cash:
        payments = list(m.Payments.objects.select_for_update().filter(order_id=pk))
        check(len(payments) == 1 and payments[0].customer_id == order.customer_id,
              "Review the payment history before proceeding.")
        payment = payments[0]
        check(order.payment_status == payment.payment_status == "Pending" and payment.amount_paid == 0,
              "Only unpaid orders qualify. Paid orders need a separate refund review.")
        if new == "Cancelled":
            check(not cash and route not in ("Out for Delivery", "Delivered"),
                  "Cannot cancel after dispatch or while confirming cash.")
            target = "Cancelled" if delivery else None
        else:
            check(payment.payment_method == "Cash" and new == "Completed",
                  "Confirm cash only at or after completion on a cash order.")
    form.plan = (order, delivery, payment, new, target, cash, old != new or route != target or cash)


def apply(request, obj, form):
    order, delivery, payment, new, target, cash, notify = form.plan
    if isinstance(obj, m.Orders):
        order = obj
    else:
        delivery = obj
    order.order_status = new
    if payment:
        if cash:
            payment.amount_paid = order.final_amount
            payment.payment_date = timezone.localdate()
            payment.payment_status = "Completed"
            order.payment_status = "Paid"
        else:
            payment.payment_status = order.payment_status = "Cancelled"
        payment.save(update_fields=["payment_status", "amount_paid", "payment_date"])
    order.save(update_fields=["order_status", "payment_status", "employee"])
    if delivery:
        delivery.delivery_status = target
        delivery.save(update_fields=["delivery_status", "employee", "scheduled_date",
                                     "delivered_date", "tracking_code"])
    if notify:
        recipient = order.customer.email
        summary = f"Order: {new}\n" + (f"Delivery: {target}\n" if target else "")
        transaction.on_commit(lambda: email_invoice(order.pk, recipient, summary), robust=True)
