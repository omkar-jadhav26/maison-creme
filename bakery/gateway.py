"""Razorpay sandbox. Store gateway identifiers only in new Razorpay payment notes."""
import base64
import hmac
import http.client
import json
import logging
import os
import re
import ssl
from secrets import token_hex

import certifi
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from . import models as m
from .invoices import email_invoice

METHOD = 'Razorpay'
PREFIX = 'Razorpay test: '
UNAVAILABLE = 'Test checkout unavailable. Check order history before trying again.'


def check(ok, message='Could not verify payment. Check payment status in order history.'):
    if not ok:
        raise ValidationError(message)


def credentials():
    key = os.getenv('RAZORPAY_KEY_ID', '').strip()
    secret = os.getenv('RAZORPAY_KEY_SECRET', '').strip()
    check(re.fullmatch(r'rzp_test_[a-zA-Z0-9]+', key) and secret, UNAVAILABLE)
    return key, secret


def api(path, body=None):
    key, secret = credentials()
    token = base64.b64encode(f'{key}:{secret}'.encode()).decode()
    conn = http.client.HTTPSConnection('api.razorpay.com', timeout=8,
        context=ssl.create_default_context(cafile=certifi.where()))
    try:
        conn.request('POST' if body else 'GET', '/v1/' + path,
                     json.dumps(body) if body else None,
                     {'Authorization': 'Basic ' + token, 'Content-Type': 'application/json'})
        response = conn.getresponse()
        if response.status != 200:
            logging.getLogger(__name__).warning('Razorpay test HTTP %d', response.status)
            raise ValidationError(UNAVAILABLE)
        result = json.loads(response.read())
        check(isinstance(result, dict), UNAVAILABLE)
        return result
    except (OSError, http.client.HTTPException, ValueError) as exc:
        logging.getLogger(__name__).warning('Razorpay test failure %s', type(exc).__name__)
        raise ValidationError(UNAVAILABLE) from None
    finally:
        conn.close()


def create(total):
    amount = int(total * 100)
    check(amount >= 100, 'Minimum test payment is INR 1.')
    result = api('orders', dict(amount=amount, currency='INR', receipt='mc_' + token_hex(16)))
    check(result.get('amount') == amount and result.get('currency') == 'INR'
          and result.get('status') == 'created'
          and re.fullmatch('order_[a-zA-Z0-9]+', result.get('id', '')))
    return PREFIX + result['id']


def pending(customer, pk):
    order = m.Orders.objects.filter(pk=pk, customer=customer).first()
    check(order and order.order_status != 'Cancelled', 'Order unavailable.')
    payment = m.Payments.objects.filter(order=order, customer=customer,
        payment_method=METHOD, notes__startswith=PREFIX).first()
    check(payment)
    if order.payment_status == 'Paid' and payment.payment_status == 'Completed':
        return order, None
    check(payment.payment_status == order.payment_status == 'Pending' and payment.amount_paid == 0)
    oid = payment.notes[len(PREFIX):]
    check(re.fullmatch('order_[a-zA-Z0-9]+', oid))
    return order, oid


def options(order, oid):
    return dict(id=order.pk, key=credentials()[0], order_id=oid,
                currency='INR', amount=int(order.final_amount * 100))


def verify(customer, data, sync=False):
    pk = int(data['id'])
    order, oid = pending(customer, pk)
    if not oid:
        return {'id': pk, 'paid': True}
    if sync:
        # Recover missed callbacks using the authenticated provider API only.
        items = api('orders/' + oid + '/payments').get('items')
        check(isinstance(items, list))
        captured = [p for p in items if p.get('status') == 'captured']
        if not captured:
            # An abandoned Checkout can leave several created attempts.
            # Reuse only this provider order, with its entire balance outstanding.
            check(all(p.get('status') in ('failed', 'created') for p in items),
                  'Payment still processing. Check again shortly.')
            remote = api('orders/' + oid)
            amount = int(order.final_amount * 100)
            check(remote.get('id') == oid and remote.get('currency') == 'INR'
                  and remote.get('status') in ('created', 'attempted')
                  and remote.get('amount') == remote.get('amount_due') == amount
                  and remote.get('amount_paid') == 0,
                  'Payment status changed. Check payment status again before retrying.')
            return options(order, oid)
        check(len(captured) == 1)
        result = captured[0]
        pid = result.get('id', '')
    else:
        pid = data['razorpay_payment_id']
        sig = data['razorpay_signature']
        check(data['razorpay_order_id'] == oid and re.fullmatch('pay_[a-zA-Z0-9]+', pid)
              and re.fullmatch('[0-9a-f]{64}', sig))
        expected = hmac.digest(credentials()[1].encode(), f'{oid}|{pid}'.encode(), 'sha256').hex()
        check(hmac.compare_digest(expected, sig))
        result = api('payments/' + pid)
    check(re.fullmatch('pay_[a-zA-Z0-9]+', pid) and result.get('id') == pid
          and result.get('order_id') == oid and result.get('currency') == 'INR'
          and result.get('status') == 'captured' and result.get('captured') is True
          and result.get('amount_refunded', 0) == 0)
    with transaction.atomic():
        locked = m.Orders.objects.select_for_update().get(pk=pk, customer=customer)
        p = m.Payments.objects.select_for_update().get(order=locked, customer=customer, payment_method=METHOD)
        completed = PREFIX + oid + ' / ' + pid
        check(locked.order_status != 'Cancelled' and result.get('amount') == int(locked.final_amount * 100))
        if p.payment_status == 'Completed':
            check(p.notes == completed and locked.payment_status == 'Paid')
        else:
            check(p.notes == PREFIX + oid and locked.payment_status == p.payment_status == 'Pending'
                  and p.amount_paid == 0)
            p.notes, p.amount_paid = completed, locked.final_amount
            p.payment_date, p.payment_status = timezone.localdate(), 'Completed'
            p.save(update_fields=['notes','amount_paid','payment_date','payment_status'])
            locked.payment_status = 'Paid'
            locked.save(update_fields=['payment_status'])
            transaction.on_commit(lambda: email_invoice(pk, customer.email), robust=True)
    return {'id': pk, 'paid': True}
