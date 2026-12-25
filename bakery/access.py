"""Customer email challenges for the approved demo inboxes."""
import logging
import os
import secrets
from datetime import timedelta
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage, get_connection
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac, constant_time_compare
from . import models as m


def digest(label, text):
    return salted_hmac('maison31.' + label, text, algorithm='sha256').hexdigest()


def stamp(account):
    return digest('session', f'{account.pk}:{account.login_email}:{account.password_hash}')


def password(data, customer):
    value = data['password']
    if not isinstance(value, str) or not 12 <= len(value) <= 128 or not value.strip():
        raise ValidationError('Use 12 to 128 characters.')
    if value != data.get('confirm_password'):
        raise ValidationError('The passwords must match.')
    validate_password(value, customer)


def deliver(email, purpose, code):
    title = 'Create your account' if purpose == 'register' else 'Reset your password'
    body = (f'{title}\n\nYour Maison Creme code is {code}. It expires in 10 minutes. '
            'Never share this code. If you did not request it, ignore this message.')
    try:
        sender = os.environ['INVOICE_GMAIL'].strip()
        validate_email(sender)
        connection = get_connection('django.core.mail.backends.smtp.EmailBackend',
            host='smtp.gmail.com', port=587, use_tls=True, timeout=8, username=sender,
            password=os.environ['INVOICE_APP_PASSWORD'].replace(' ', ''))
        EmailMessage('Maison Creme | ' + title, body, sender, [email], connection=connection).send()
    except Exception as exc:
        logging.getLogger(__name__).warning('Customer email failed (%s)', type(exc).__name__)


def eligible(email, purpose):
    addresses = {v.strip().lower() for v in os.getenv('INVOICE_RECIPIENTS','').split(',')}
    addresses.update(v.strip().lower() for v in os.getenv('OTP_RECIPIENTS', '').split(',') if v.strip())
    if email not in addresses:
        return False
    accounts = m.UserAccounts.objects.filter(login_email__iexact=email)
    if purpose == 'register':
        return not accounts.exists() and not m.Customers.objects.filter(email__iexact=email).exists()
    return accounts.count() == 1 and accounts.filter(account_role='Customer', account_status='Active',
        customer__status='Active', customer__email__iexact=email).exists()


def issue(email, purpose):
    if purpose not in ('register', 'reset'):
        raise ValidationError('Choose registration or recovery.')
    response = {'ok': True}
    if not eligible(email, purpose):
        return response
    row, _ = m.CustomerCode.objects.select_for_update().get_or_create(key=digest(purpose, email))
    now = timezone.now()
    if row.issued and now - row.issued < timedelta(minutes=1):
        return response
    if now - row.window >= timedelta(hours=1):
        row.window, row.sends = now, 0
    if row.sends >= 5:
        return response
    code = f'{secrets.randbelow(100000000):08d}'
    row.digest = digest(row.key, code)
    row.issued, row.attempts = now, 0
    row.sends += 1
    row.save()
    transaction.on_commit(lambda: deliver(email, purpose, code))
    return response


def consume(email, purpose, code):
    row = m.CustomerCode.objects.select_for_update().filter(pk=digest(purpose, email)).first()
    if not row or not row.digest or row.attempts >= 5 or timezone.now() - row.issued >= timedelta(minutes=10):
        return False
    valid = constant_time_compare(row.digest, digest(row.key, str(code).strip()))
    if valid:
        row.digest = ''
    row.attempts += 1
    row.save()
    return valid
