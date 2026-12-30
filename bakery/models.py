"""Maison Crème models for the existing maison_ppt_demo schema.
MySQL owns the tables. PROTECT prevents ORM deletion of referenced records.
UserAccounts maps the existing application table, separate from Django admin users.
"""
from decimal import Decimal
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils import timezone


class Categories(models.Model):
    category_id = models.AutoField(primary_key=True)
    category_name = models.CharField(unique=True, max_length=100)
    category_code = models.CharField(unique=True, max_length=20, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    parent_category = models.ForeignKey('self', models.PROTECT, blank=True, null=True)
    status = models.CharField(max_length=20, blank=True, null=True, default='Active')
    display_order = models.IntegerField(blank=True, null=True, default=0)
    created_at = models.DateTimeField(blank=True, null=True, auto_now_add=True)
    updated_at = models.DateTimeField(blank=True, null=True, auto_now=True)

    def __str__(self):
        return f"{self.category_name}"

    class Meta:
        verbose_name_plural = "Categories"
        managed = False
        db_table = 'categories'


class ContactMessages(models.Model):
    message_id = models.AutoField(primary_key=True)
    sender_name = models.CharField(max_length=200)
    email = models.EmailField(max_length=150)
    message = models.TextField()
    message_status = models.CharField(max_length=7, choices=[('New', 'New'), ('Read', 'Read'), ('Replied', 'Replied')], default='New')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.sender_name}"

    class Meta:
        verbose_name_plural = "Contact Messages"
        managed = False
        db_table = 'contact_messages'


class CustomCakeRequests(models.Model):
    request_id = models.AutoField(primary_key=True)
    customer = models.ForeignKey('Customers', models.PROTECT, blank=True, null=True)
    customer_name = models.CharField(max_length=200)
    email = models.EmailField(max_length=150)
    phone = models.CharField(max_length=20, blank=True, null=True)
    occasion = models.CharField(max_length=100)
    flavour = models.CharField(max_length=100)
    cake_size = models.CharField(max_length=80)
    design_preferences = models.TextField()
    special_instructions = models.TextField(blank=True, null=True)
    reference_image_path = models.CharField(max_length=500, blank=True, null=True)
    required_date = models.DateField()
    request_status = models.CharField(max_length=9, choices=[('New', 'New'), ('Accepted', 'Accepted'), ('Declined', 'Declined'), ('Completed', 'Completed'), ('Cancelled', 'Cancelled')], default='New')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.customer_name} · {self.occasion}"

    class Meta:
        verbose_name_plural = "Custom Cake Requests"
        managed = False
        db_table = 'custom_cake_requests'


class CustomerFeedback(models.Model):
    feedback_id = models.AutoField(primary_key=True)
    order = models.ForeignKey('Orders', models.PROTECT)
    customer = models.ForeignKey('Customers', models.PROTECT)
    feedback_code = models.CharField(unique=True, max_length=100)
    rating = models.IntegerField(default=5, validators=[MinValueValidator(1), MaxValueValidator(5)])
    feedback_category = models.CharField(max_length=100, default='Product Quality')
    comments = models.TextField(blank=True, null=True)
    submitted_date = models.DateField()
    response_status = models.CharField(max_length=100, default='Open')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.feedback_code}"

    class Meta:
        verbose_name_plural = "Customer Feedback"
        managed = False
        db_table = 'customer_feedback'


class Customers(models.Model):
    customer_id = models.AutoField(primary_key=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True, max_length=150)
    phone = models.CharField(max_length=20)
    street_address = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    postal_code = models.CharField(max_length=10, blank=True, null=True)
    status = models.CharField(max_length=8, choices=[('Active', 'Active'), ('Inactive', 'Inactive')], default='Active')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

    class Meta:
        verbose_name_plural = "Customers"
        managed = False
        db_table = 'customers'


class Deliveries(models.Model):
    delivery_id = models.AutoField(primary_key=True)
    order = models.ForeignKey('Orders', models.PROTECT)
    customer = models.ForeignKey(Customers, models.PROTECT)
    employee = models.ForeignKey('Employees', models.PROTECT, blank=True, null=True)
    tracking_code = models.CharField(unique=True, max_length=100)
    delivery_address = models.TextField()
    scheduled_date = models.DateField()
    delivered_date = models.DateField(blank=True, null=True)
    delivery_status = models.CharField(max_length=100, default='Scheduled')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.tracking_code}"

    class Meta:
        verbose_name_plural = "Deliveries"
        managed = False
        db_table = 'deliveries'


class Employees(models.Model):
    employee_id = models.AutoField(primary_key=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True, max_length=150)
    phone = models.CharField(max_length=20)
    job_title = models.CharField(max_length=100)
    hire_date = models.DateField()
    monthly_salary = models.DecimalField(max_digits=10, decimal_places=2)
    employment_type = models.CharField(max_length=9, choices=[('Full-time', 'Full-time'), ('Part-time', 'Part-time'), ('Contract', 'Contract')])
    status = models.CharField(max_length=8, choices=[('Active', 'Active'), ('Inactive', 'Inactive')], default='Active')

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

    class Meta:
        verbose_name_plural = "Employees"
        managed = False
        db_table = 'employees'


class ExpenseCategories(models.Model):
    expense_category_id = models.AutoField(primary_key=True)
    category_name = models.CharField(unique=True, max_length=100)
    category_code = models.CharField(unique=True, max_length=30)
    description = models.TextField(blank=True, null=True)
    is_recurring = models.BooleanField(default=False)
    monthly_budget = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=Decimal('0.00'), validators=[MinValueValidator(0)])
    category_status = models.CharField(max_length=8, choices=[('Active', 'Active'), ('Inactive', 'Inactive')], default='Active')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.category_name}"

    class Meta:
        verbose_name_plural = "Expense Categories"
        managed = False
        db_table = 'expense_categories'


class Expenses(models.Model):
    expense_id = models.AutoField(primary_key=True)
    expense_category = models.ForeignKey(ExpenseCategories, models.PROTECT)
    employee = models.ForeignKey(Employees, models.PROTECT)
    expense_code = models.CharField(unique=True, max_length=30)
    expense_date = models.DateField()
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    payment_method = models.CharField(max_length=13, choices=[('Cash', 'Cash'), ('UPI', 'UPI'), ('Card', 'Card'), ('Bank Transfer', 'Bank Transfer')])
    vendor_name = models.CharField(max_length=150, blank=True, null=True)
    invoice_number = models.CharField(max_length=100, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    expense_status = models.CharField(max_length=9, choices=[('Paid', 'Paid'), ('Pending', 'Pending'), ('Cancelled', 'Cancelled')], default='Paid')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.expense_code}"

    class Meta:
        verbose_name_plural = "Expenses"
        managed = False
        db_table = 'expenses'


class Ingredients(models.Model):
    ingredient_id = models.AutoField(primary_key=True)
    ingredient_name = models.CharField(max_length=150)
    ingredient_code = models.CharField(unique=True, max_length=30)
    description = models.TextField(blank=True, null=True)
    unit_of_measure = models.CharField(max_length=30)
    reorder_level = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=Decimal('0.00'))
    storage_instructions = models.TextField(blank=True, null=True)
    allergen_info = models.CharField(max_length=255, blank=True, null=True)
    ingredient_status = models.CharField(max_length=20, blank=True, null=True, default='Active')
    created_at = models.DateTimeField(blank=True, null=True, auto_now_add=True)
    updated_at = models.DateTimeField(blank=True, null=True, auto_now=True)

    def __str__(self):
        return f"{self.ingredient_name}"

    class Meta:
        verbose_name_plural = "Ingredients"
        managed = False
        db_table = 'ingredients'


class Inventory(models.Model):
    inventory_id = models.AutoField(primary_key=True)
    ingredient = models.OneToOneField(Ingredients, models.PROTECT)
    quantity_in_stock = models.DecimalField(max_digits=14, decimal_places=6, default=Decimal('0.00'), validators=[MinValueValidator(0)])
    unit = models.CharField(max_length=100, default='kg')
    reorder_level = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('10.00'))
    max_stock_level = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('100.00'))
    storage_location = models.CharField(max_length=100, default='Dry Store')
    last_purchase_date = models.DateField(blank=True, null=True)
    expiry_date = models.DateField(blank=True, null=True)
    stock_status = models.CharField(max_length=100, default='In Stock')
    notes = models.TextField(blank=True, null=True)
    last_updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.ingredient}"

    class Meta:
        verbose_name_plural = "Inventory"
        managed = False
        db_table = 'inventory'


class NewsletterSubscribers(models.Model):
    subscriber_id = models.AutoField(primary_key=True)
    email = models.EmailField(unique=True, max_length=150)
    subscription_status = models.CharField(max_length=12, choices=[('Subscribed', 'Subscribed'), ('Unsubscribed', 'Unsubscribed')], default='Subscribed')
    subscribed_at = models.DateTimeField(auto_now_add=True)
    unsubscribed_at = models.DateTimeField(blank=True, null=True)

    def __str__(self):
        return f"{self.email}"

    class Meta:
        verbose_name_plural = "Newsletter Subscribers"
        managed = False
        db_table = 'newsletter_subscribers'


class OrderItems(models.Model):
    order_item_id = models.AutoField(primary_key=True)
    order = models.ForeignKey('Orders', models.PROTECT)
    product = models.ForeignKey('Products', models.PROTECT)
    product_name = models.CharField(max_length=150)
    quantity = models.IntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'), validators=[MinValueValidator(0)])
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'), validators=[MinValueValidator(0)])
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    item_status = models.CharField(max_length=30, default='Pending')
    special_instructions = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.product_name} × {self.quantity}"

    class Meta:
        verbose_name_plural = "Order Items"
        managed = False
        db_table = 'order_items'


class Orders(models.Model):
    order_id = models.AutoField(primary_key=True)
    customer = models.ForeignKey(Customers, models.PROTECT)
    employee = models.ForeignKey(Employees, models.PROTECT, blank=True, null=True)
    order_date = models.DateTimeField(default=timezone.now)
    order_type = models.CharField(max_length=30, default='Takeaway')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'), validators=[MinValueValidator(0)])
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'), validators=[MinValueValidator(0)])
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'), validators=[MinValueValidator(0)])
    final_amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    payment_status = models.CharField(max_length=30, default='Pending')
    order_status = models.CharField(max_length=30, default='Pending')
    delivery_address = models.CharField(max_length=255, blank=True, null=True)
    notes = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"Order #{self.pk}"

    class Meta:
        verbose_name_plural = "Orders"
        managed = False
        db_table = 'orders'


class Payments(models.Model):
    payment_id = models.AutoField(primary_key=True)
    order = models.ForeignKey(Orders, models.PROTECT)
    customer = models.ForeignKey(Customers, models.PROTECT)
    payment_reference = models.CharField(unique=True, max_length=100)
    payment_method = models.CharField(max_length=100, default='Cash')
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    payment_status = models.CharField(max_length=100, default='Completed')
    payment_date = models.DateField()
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.payment_reference}"

    class Meta:
        verbose_name_plural = "Payments"
        managed = False
        db_table = 'payments'


class ProductImages(models.Model):
    image_id = models.AutoField(primary_key=True)
    product = models.ForeignKey('Products', models.PROTECT)
    image_path = models.CharField(max_length=500)
    alt_text = models.CharField(max_length=255)
    display_order = models.PositiveSmallIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.alt_text}"

    class Meta:
        verbose_name_plural = "Product Images"
        managed = False
        db_table = 'product_images'
        unique_together = (('product', 'display_order'),)


class ProductionBatches(models.Model):
    batch_id = models.AutoField(primary_key=True)
    batch_code = models.CharField(unique=True, max_length=50)
    recipe = models.ForeignKey('Recipes', models.PROTECT)
    planned_quantity = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    produced_quantity = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=Decimal('0.00'), validators=[MinValueValidator(0)])
    production_date = models.DateField()
    start_time = models.DateTimeField()
    completion_time = models.DateTimeField(blank=True, null=True)
    expiry_date = models.DateField(blank=True, null=True)
    batch_status = models.CharField(max_length=11, blank=True, null=True, choices=[('PLANNED', 'PLANNED'), ('IN_PROGRESS', 'IN_PROGRESS'), ('COMPLETED', 'COMPLETED'), ('CANCELLED', 'CANCELLED')], default='PLANNED')
    produced_by = models.ForeignKey(Employees, models.PROTECT, db_column='produced_by')
    notes = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.batch_code}"

    class Meta:
        verbose_name_plural = "Production Batches"
        managed = False
        db_table = 'production_batches'


class Products(models.Model):
    product_id = models.AutoField(primary_key=True)
    product_name = models.CharField(max_length=150)
    category = models.ForeignKey(Categories, models.PROTECT)
    product_code = models.CharField(unique=True, max_length=30, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    selling_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, validators=[MinValueValidator(0)])
    availability_status = models.CharField(max_length=20, blank=True, null=True, default='Available')
    is_customizable = models.BooleanField(blank=True, null=True, default=False)
    created_at = models.DateTimeField(blank=True, null=True, auto_now_add=True)
    updated_at = models.DateTimeField(blank=True, null=True, auto_now=True)
    ingredients_description = models.TextField(blank=True, null=True)
    allergen_info = models.CharField(max_length=500, blank=True, null=True)
    is_bestseller = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.product_name}"

    class Meta:
        verbose_name_plural = "Products"
        managed = False
        db_table = 'products'


class PurchaseItems(models.Model):
    purchase_item_id = models.AutoField(primary_key=True)
    purchase = models.ForeignKey('Purchases', models.PROTECT)
    ingredient = models.ForeignKey(Ingredients, models.PROTECT)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    unit = models.CharField(max_length=100, default='kg')
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'), validators=[MinValueValidator(0)])
    line_total = models.DecimalField(max_digits=10, decimal_places=2)
    batch_number = models.CharField(unique=True, max_length=100)
    expiry_date = models.DateField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.batch_number}"

    class Meta:
        verbose_name_plural = "Purchase Items"
        managed = False
        db_table = 'purchase_items'


class Purchases(models.Model):
    purchase_id = models.AutoField(primary_key=True)
    supplier = models.ForeignKey('Suppliers', models.PROTECT)
    employee = models.ForeignKey(Employees, models.PROTECT)
    invoice_number = models.CharField(unique=True, max_length=100)
    purchase_date = models.DateField()
    expected_delivery_date = models.DateField(blank=True, null=True)
    total_cost = models.DecimalField(max_digits=10, decimal_places=2)
    purchase_status = models.CharField(max_length=100, default='Ordered')
    remarks = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.invoice_number}"

    class Meta:
        verbose_name_plural = "Purchases"
        managed = False
        db_table = 'purchases'


class RecipeIngredients(models.Model):
    recipe_ingredient_id = models.AutoField(primary_key=True)
    recipe = models.ForeignKey('Recipes', models.PROTECT)
    ingredient = models.ForeignKey(Ingredients, models.PROTECT)
    quantity_required = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    unit = models.CharField(max_length=20)
    preparation_stage = models.CharField(max_length=50, blank=True, null=True)
    sequence_no = models.IntegerField(blank=True, null=True)
    is_optional = models.BooleanField(blank=True, null=True, default=False)
    wastage_percentage = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, default=Decimal('0.00'), validators=[MinValueValidator(0), MaxValueValidator(100)])
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True, auto_now_add=True)

    def __str__(self):
        return f"Recipe Ingredients #{self.pk}"

    class Meta:
        verbose_name_plural = "Recipe Ingredients"
        managed = False
        db_table = 'recipe_ingredients'


class Recipes(models.Model):
    recipe_id = models.AutoField(primary_key=True)
    product = models.ForeignKey(Products, models.PROTECT)
    recipe_name = models.CharField(max_length=100)
    recipe_code = models.CharField(unique=True, max_length=20, blank=True, null=True)
    batch_quantity = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    batch_unit = models.CharField(max_length=20, blank=True, null=True)
    preparation_time_minutes = models.IntegerField(blank=True, null=True)
    baking_temperature_c = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    baking_time_minutes = models.IntegerField(blank=True, null=True)
    instructions = models.TextField(blank=True, null=True)
    difficulty_level = models.CharField(max_length=20, blank=True, null=True)
    status = models.CharField(max_length=20, blank=True, null=True, default='Active')
    created_at = models.DateTimeField(blank=True, null=True, auto_now_add=True)

    def __str__(self):
        return f"{self.recipe_name}"

    class Meta:
        verbose_name_plural = "Recipes"
        managed = False
        db_table = 'recipes'


class StockTransactions(models.Model):
    transaction_id = models.AutoField(primary_key=True)
    ingredient = models.ForeignKey(Ingredients, models.PROTECT)
    transaction_type = models.CharField(max_length=10, choices=[('IN', 'IN'), ('OUT', 'OUT'), ('ADJUSTMENT', 'ADJUSTMENT')])
    quantity = models.DecimalField(max_digits=14, decimal_places=6, validators=[MinValueValidator(Decimal('0.000001'))])
    unit = models.CharField(max_length=20)
    transaction_date = models.DateTimeField(blank=True, null=True, default=timezone.now)
    reference_type = models.CharField(max_length=30, blank=True, null=True)
    reference_id = models.IntegerField(blank=True, null=True)
    remarks = models.TextField(blank=True, null=True)
    recorded_by = models.ForeignKey(Employees, models.PROTECT, db_column='recorded_by')

    def __str__(self):
        return f"Stock Transactions #{self.pk}"

    class Meta:
        verbose_name_plural = "Stock Transactions"
        managed = False
        db_table = 'stock_transactions'


class Suppliers(models.Model):
    supplier_id = models.AutoField(primary_key=True)
    supplier_name = models.CharField(max_length=150)
    contact_person = models.CharField(max_length=100, blank=True, null=True)
    phone = models.CharField(unique=True, max_length=15)
    email = models.EmailField(unique=True, max_length=100, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    postal_code = models.CharField(max_length=10, blank=True, null=True)
    status = models.CharField(max_length=20, blank=True, null=True, default='Active')
    created_at = models.DateTimeField(blank=True, null=True, auto_now_add=True)
    updated_at = models.DateTimeField(blank=True, null=True, auto_now=True)

    def __str__(self):
        return f"{self.supplier_name}"

    class Meta:
        verbose_name_plural = "Suppliers"
        managed = False
        db_table = 'suppliers'


class UserAccounts(models.Model):
    account_id = models.AutoField(primary_key=True)
    customer = models.OneToOneField(Customers, models.PROTECT, blank=True, null=True)
    employee = models.OneToOneField(Employees, models.PROTECT, blank=True, null=True)
    login_email = models.EmailField(unique=True, max_length=150)
    password_hash = models.CharField(max_length=255, editable=False)
    account_role = models.CharField(max_length=8, choices=[('Customer', 'Customer'), ('Employee', 'Employee'), ('Manager', 'Manager'), ('Admin', 'Admin')], default='Customer')
    account_status = models.CharField(max_length=8, choices=[('Active', 'Active'), ('Disabled', 'Disabled')], default='Active')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.login_email}"

    class Meta:
        verbose_name_plural = "User Accounts"
        managed = False
        db_table = 'user_accounts'

class PrivatePhoto(models.Model):
    name = models.CharField(max_length=40, primary_key=True)
    content = models.BinaryField()
    class Meta:
        managed = False
        db_table = "private_cake_photos"


class CustomerCode(models.Model):
    key = models.CharField(primary_key=True, max_length=64)
    digest = models.CharField(max_length=64, default='')
    issued = models.DateTimeField(null=True)
    window = models.DateTimeField(default=timezone.now)
    sends = models.IntegerField(default=0)
    attempts = models.IntegerField(default=0)

    class Meta:
        managed = False
        db_table = 'maison_customer_code'


class CostApproval(models.Model):
    product = models.ForeignKey(Products, models.PROTECT)
    recipe = models.ForeignKey(Recipes, models.PROTECT)
    previous = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    approved_at = models.DateTimeField(auto_now_add=True)
    actor = models.CharField(max_length=150)
    actor_id = models.BigIntegerField()
    basis = models.JSONField()
    revision = models.PositiveIntegerField()

    class Meta:
        managed = False
        db_table = 'maison_cost_approval'
        unique_together = (('product', 'revision'),)


class OrderCost(models.Model):
    item = models.OneToOneField(OrderItems, models.PROTECT, primary_key=True, related_name='snapshot')
    approval = models.ForeignKey(CostApproval, models.PROTECT, null=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    captured_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'maison_order_cost'
