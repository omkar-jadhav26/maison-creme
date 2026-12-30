"""Customer storefront using the existing 25 unmanaged bakery models."""
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from pathlib import Path
from secrets import token_hex
from zoneinfo import ZoneInfo
import json
import re

from PIL import Image, ImageOps
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from . import access, gateway
from django.core.exceptions import ValidationError, RequestDataTooBig
from django.core.validators import validate_email
from django.db import transaction, IntegrityError
from django.http import JsonResponse, Http404, FileResponse
from django.shortcuts import render, get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from . import models as m

COVERS = {'PRD001': 7, 'PRD002': 16, 'PRD003': 17, 'PRD004': 18, 'PRD005': 19}
PROFILE = ('first_name', 'last_name', 'phone', 'email', 'city', 'postal_code', 'street_address')
from io import BytesIO


def today():
    return datetime.now(ZoneInfo('Asia/Kolkata')).date()


def require(ok, message='Please check all the required fields.'):
    if not ok:
        raise ValidationError(message)


def insert(model, **data):
    obj = model(**data)
    obj.full_clean()
    obj.save(force_insert=True)
    return obj


def account(request):
    key = request.session.get('maison_account')
    if key:
        user = m.UserAccounts.objects.select_related('customer').filter(
            pk=key, account_role='Customer', account_status='Active', customer__status='Active'
        ).first()
        if user and access.constant_time_compare(request.session.get('customer_stamp', ''), access.stamp(user)):
            return user


@never_cache
@require_GET
def home(request):
    response = render(request, 'maison/home.html')
    # Keep the test checkout's bank window connected to the storefront.
    response['Cross-Origin-Opener-Policy'] = 'same-origin-allow-popups'
    return response


@never_cache
@require_GET
def catalogue(request):
    categories = list(m.Categories.objects.filter(status='Active').order_by('display_order'))
    live = {r.pk for r in categories}
    payload = {'categories': [dict(category_id=r.pk, name=r.category_name) for r in categories],
               'products': []}
    images = {}
    for image in m.ProductImages.objects.order_by('display_order'):
        if re.fullmatch(r'(?:[0-9]|[1-4][0-9]|5[01])\.webp', image.image_path):
            images.setdefault(image.product_id, []).append(int(image.image_path.split('.')[0]))
    for p in m.Products.objects.order_by('pk'):
        pics = images.get(p.pk) or [COVERS.get(p.product_code, 15)]
        payload['products'].append(dict(
            product_id=p.pk, category_id=p.category_id, name=p.product_name,
            description=p.description or '', price=float(p.selling_price), photo=pics[0], gallery=pics,
            availability='Available' if p.category_id in live and p.availability_status=='Available' else 'Sold out',
            ingredients=p.ingredients_description or 'Ask the bakery team for ingredients.',
            allergens=p.allergen_info or 'Confirm allergens with staff before ordering.',
            bestseller=p.is_bestseller, customizable=p.is_customizable))
    a = account(request)
    if a:
        customer = a.customer
        payload['me'] = {k: getattr(customer, k) for k in PROFILE}
        orders = m.Orders.objects.filter(customer=customer).order_by('pk')
        payload['orders'] = [dict(order_id=o.pk, ordered_on=o.order_date.astimezone(ZoneInfo('Asia/Kolkata')).date(), service=o.order_type,
                                  total=float(o.final_amount), status=o.order_status) for o in orders]
        payload['order_items'] = [dict(order_id=i.order_id, product_id=i.product_id, quantity=i.quantity,
                                       inscription=i.special_instructions)
                                  for i in m.OrderItems.objects.filter(order__customer=customer)]
        related = dict(order__customer=customer, customer=customer)
        payload['payments'] = [dict(order_id=p.order_id, method=p.payment_method, status=p.payment_status)
                               for p in m.Payments.objects.filter(**related)]
        payload['deliveries'] = [dict(order_id=d.order_id, tracking=d.tracking_code,
                                      status=d.delivery_status, address=d.delivery_address)
                                 for d in m.Deliveries.objects.filter(**related)]
        payload['customer_feedback'] = list(m.CustomerFeedback.objects.filter(**related).values('order_id'))
    return JsonResponse(payload)


def money(x):
    return x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def checkout(customer, d):
    key = d.get("request_id")
    require(isinstance(key, str) and re.fullmatch(r"[0-9a-f]{32}", key),
            "Refresh the shop before checking out.")
    reference_code = f"DEMO-{customer.pk}-{key}"
    m.Customers.objects.select_for_update().get(pk=customer.pk)
    previous = m.Payments.objects.filter(customer=customer, payment_reference=reference_code).first()
    if previous:
        return previous.order_id
    service, method = d['service'], d['method']
    require(service in ('Delivery','Takeaway') and method in ('Cash',gateway.METHOD))
    address = d.get('address','').strip() if service == 'Delivery' else None
    require(service != 'Delivery' or address, 'Please enter a delivery address.')
    require(d['name'].strip() and re.fullmatch(r'[+() 0-9-]{7,20}', d['phone']))
    items = d['items']
    require(isinstance(items,list) and 1 <= len(items) <= 100)
    lines = []
    subtotal = Decimal(0)
    for item in sorted(items, key=lambda x:int(x['id'])):
        product = m.Products.objects.select_for_update().filter(
            pk=int(item['id']), availability_status='Available', category__status='Active').first()
        qty = item['qty']
        require(product and type(qty) is int and 1 <= qty <= 99, 'Check quantities and availability.')
        note = item.get('note') or ''
        require(not note or product.is_customizable)
        subtotal += product.selling_price * qty
        lines.append(dict(product=product, product_name=product.product_name, quantity=qty,
                          unit_price=product.selling_price, special_instructions=note))
    # Allocate the cart discount and demo tax without losing paise to line rounding.
    gross = discount = tax = Decimal(0)
    for line in lines:
        amount = line['quantity'] * line['unit_price']
        gross += amount
        disc = money(gross / 10) if subtotal >= 2000 else Decimal(0)
        vat = money((gross - disc) / 20)
        line.update(discount=disc-discount, tax_amount=vat-tax, subtotal=amount-(disc-discount)+(vat-tax))
        discount, tax = disc, vat
    total = subtotal - discount + tax
    require(total == Decimal(str(d['total'])), 'Prices changed. Refresh your bag.')
    cash = method == 'Cash'
    order = insert(m.Orders, customer=customer, order_type=service, total_amount=subtotal,
                   discount_amount=discount, tax_amount=tax, final_amount=total, delivery_address=address,
                   payment_status='Pending', notes=d['name']+' | '+d['phone'])
    for line in lines:
        item = insert(m.OrderItems, order=order, **line)
        approval = m.CostApproval.objects.filter(product=item.product).order_by("-revision").first()
        m.OrderCost.objects.create(item=item, approval=approval,
                                   amount=approval.amount if approval else item.product.cost_price)
    insert(m.Payments, order=order, customer=customer, payment_reference=reference_code,
           payment_method=method, amount_paid=0, payment_date=today(),
           payment_status='Pending', notes='Classroom simulation only' if cash else gateway.create(total))
    if address:
        insert(m.Deliveries, order=order, customer=customer, tracking_code='DEL-'+token_hex(8),
               delivery_address=address, scheduled_date=today())
    from .invoices import email_invoice
    if cash:
        transaction.on_commit(lambda: email_invoice(order.pk, customer.email))
    return order.pk


def cake(request, customer, d):
    day = date.fromisoformat(d['required_on'])
    require(day >= today(), 'Choose today or later.')
    file = request.FILES.get('reference')
    name = None
    if file:
        require(file.size <= 3*1024*1024, 'Maximum upload is 3 MB.')
        try:
            image = Image.open(file, formats=['JPEG','PNG','WEBP'])
            require(image.width * image.height <= 16000000, 'Maximum 16 megapixels.')
            image = ImageOps.exif_transpose(image).convert('RGB')
            image.thumbnail((1400,1400))
        except (OSError, Image.DecompressionBombError):
            raise ValidationError('Please upload a JPG, PNG or WebP image.')
        name = token_hex(16)+'.webp'
    insert(m.CustomCakeRequests, customer=customer, customer_name=d['name'], email=d['email'],
           occasion=d['occasion'], flavour=d['flavour'], cake_size=d['size'],
           design_preferences=d['design'], special_instructions=d.get('instructions'),
           required_date=day, reference_image_path=name)
    if name:
        buffer = BytesIO()
        image.save(buffer, format='WEBP')
        m.PrivatePhoto.objects.create(name=name, content=buffer.getvalue())


@never_cache
@require_GET
def reference(request, pk):
    if not request.user.is_staff or not request.user.has_perm('bakery.view_customcakerequests'):
        raise Http404
    name = get_object_or_404(m.CustomCakeRequests, pk=pk).reference_image_path
    if not name or not re.fullmatch('[a-f0-9]{32}\\.webp',name):
        raise Http404
    return FileResponse(BytesIO(get_object_or_404(m.PrivatePhoto,pk=name).content), content_type='image/webp')


@transaction.atomic
def perform(request, action, d):
    a = account(request)
    customer = a.customer if a else None
    if action in ('code','reset','login','register','profile','messages','newsletter','cake_requests'):
        email = d['email'].strip().lower()
        validate_email(email)
        d['email'] = email
    if action == 'code':
        return access.issue(email, d['purpose'])
    if action in ('reset', 'register'):
        if not access.consume(email, action, d.get('code', '')):
            # Return normally so failed attempts commit. Validation exceptions roll back.
            return {'error': 'Invalid or expired code. Check the latest email or request a new code.'}
        require(access.eligible(email, action), 'Check the address or sign in to your existing account.')
    if action == 'reset':
        user = m.UserAccounts.objects.select_for_update().get(login_email__iexact=email,
            account_role='Customer', account_status='Active', customer__status='Active')
        access.password(d, user.customer)
        user.password_hash = make_password(d['password'])
        user.save(update_fields=['password_hash'])
        return {'ok': True}
    if action in ('register','profile'):
        require(re.fullmatch(r'[+() 0-9-]{7,20}', d['phone']), 'Check your phone number.')
        if action == 'register':
            customer = m.Customers(email=email)
        else:
            require(a and email == a.login_email.lower() == customer.email.lower(),
                    'Sign in with your account email. Email changes are disabled.')
        for k in PROFILE:
            if k != 'email':
                setattr(customer,k,d.get(k) or None)
        customer.full_clean()
        if action == 'register':
            access.password(d, customer)
        customer.save()
        if action == 'register':
            a = insert(m.UserAccounts, customer=customer, login_email=email, password_hash=make_password(d['password']))
    elif action == 'login':
        a = m.UserAccounts.objects.filter(login_email__iexact=email, account_status='Active',
            account_role='Customer', customer__status='Active').first()
        if not a:
            make_password(d['password'])
        require(a and check_password(d['password'],a.password_hash), 'Check your email and password.')
    elif action == 'logout':
        request.session.pop('maison_account',None)
        request.session.pop('customer_stamp',None)
        request.session.cycle_key()
    elif action == 'messages':
        insert(m.ContactMessages, sender_name=d['name'], email=email, message=d['message'])
    elif action == 'newsletter':
        insert(m.NewsletterSubscribers, email=email)
    elif action == 'cake_requests':
        cake(request,customer,d)
    elif action in ('feedback','checkout'):
        require(customer,'Sign in to continue.')
        if action == 'checkout':
            pk = checkout(customer, d)
            if d['method'] == gateway.METHOD:
                order, oid = gateway.pending(customer, pk)
                if oid:
                    return gateway.options(order, oid)
            else:
                require(m.Payments.objects.filter(order_id=pk, customer=customer, payment_method='Cash').exists())
            return {'id': pk}
        order = m.Orders.objects.select_for_update().filter(customer=customer, pk=int(d['order_id'])).first()
        require(order and not m.CustomerFeedback.objects.filter(order=order).exists(), 'Order unavailable or already reviewed.')
        insert(m.CustomerFeedback, order=order, customer=customer, feedback_code='FB-'+token_hex(8),
               comments=d['review'], rating=int(d['rating']), submitted_date=today())
    else:
        raise Http404
    if action in ('register','login'):
        request.session.cycle_key()
        request.session['maison_account'] = a.pk
        request.session['customer_stamp'] = access.stamp(a)
    return {'ok':True}


@require_POST
def submit(request,action):
    try:
        data = json.loads(request.body) if request.content_type=='application/json' else request.POST.dict()
        if action in ('verify_payment', 'sync_payment'):
            user = account(request)
            require(user and user.customer, 'Sign in to continue.')
            result = gateway.verify(user.customer, data, sync=action == 'sync_payment')
        else:
            result = perform(request,action,data)
        return JsonResponse(result,status=400 if 'error' in result else 200)
    except ValidationError as exc:
        message = exc.messages[0]
    except IntegrityError:
        message = 'Check for a duplicate entry or linked record.'
    except (InvalidOperation, ValueError, KeyError, TypeError, AttributeError, RequestDataTooBig):
        message = 'Please check the form fields and file size.'
    return JsonResponse({'error':message},status=400)
