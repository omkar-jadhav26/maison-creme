"""Django administration for the existing Maison Crème MySQL tables."""
from django.contrib import admin
from . import models as m
from . import production

admin.site.site_header = "Maison Crème Studio"
admin.site.site_title = "Maison Crème"
admin.site.index_title = "Bakery management"


class BakeryAdmin(admin.ModelAdmin):
    list_per_page = 20
    list_select_related = True
    empty_value_display = "—"
    ordering = ("-pk",)


class HistoryAdmin(BakeryAdmin):
    """Inspect linked records without bypassing checkout or stock calculations."""

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class WorkflowAdmin(BakeryAdmin):
    """Limit edits to the workflow fields listed on each admin class."""

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields if f.name not in self.editable_fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(m.Categories)
class CategoriesAdmin(BakeryAdmin):
    list_display = ('category_name', 'category_code', 'parent_category', 'status', 'display_order')
    search_fields = ('category_name', 'category_code')
    list_filter = ('status',)


@admin.register(m.Products)
class ProductsAdmin(BakeryAdmin):
    readonly_fields = ("cost_price",)
    list_display = ('product_name', 'product_code', 'category', 'selling_price', 'availability_status', 'is_bestseller')
    search_fields = ('product_name', 'product_code', 'description')
    list_filter = ('category', 'availability_status', 'is_bestseller')


@admin.register(m.ProductImages)
class ProductImagesAdmin(BakeryAdmin):
    list_display = ('product', 'display_order', 'image_path', 'alt_text')
    search_fields = ('product__product_name', 'alt_text')
    list_filter = ('product',)


@admin.register(m.Customers)
class CustomersAdmin(WorkflowAdmin):
    list_display = ('first_name', 'last_name', 'email', 'phone', 'city', 'status')
    search_fields = ('first_name', 'last_name', 'email', 'phone')
    list_filter = ('status', 'city')
    editable_fields = ('first_name', 'last_name', 'phone', 'street_address', 'city', 'postal_code', 'status')


@admin.register(m.Employees)
class EmployeesAdmin(BakeryAdmin):
    list_display = ('first_name', 'last_name', 'job_title', 'email', 'status')
    search_fields = ('first_name', 'last_name', 'email', 'job_title')
    list_filter = ('status', 'employment_type')



# Maison Creme Step 21: validate admin edits without altering the MySQL schema.
from django import forms
from . import workflow

ORDER_STATES = workflow.ORDERS
DELIVERY_STATES = workflow.DELIVERIES


class LinkedAdmin(WorkflowAdmin):
    def get_form(self, request, obj=None, **kwargs):
        base = super().get_form(request, obj, **kwargs)
        class AuthorizedForm(base):
            def clean(self):
                data = super().clean()
                if self.errors:
                    return data
                workflow.prepare(self, data)
                order, delivery, payment, new, target, cash, notify = self.plan
                if payment and not request.user.has_perm("bakery.change_payments"):
                    raise forms.ValidationError("Payment changes require change payments permission.")
                if delivery and new in ("Cancelled", "Completed") and notify and not cash:
                    if not all(request.user.has_perm("bakery.change_" + name)
                               for name in ("orders", "deliveries")):
                        raise forms.ValidationError("Linked changes require order and delivery permissions.")
                return data
        return AuthorizedForm

    def save_model(self, request, obj, form, change):
        workflow.apply(request, obj, form)


class StatusForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Recognize old capitalization and trailing punctuation on display only.
        for key in ("order_status", "delivery_status"):
            if key in self.fields:
                value = str(self.initial.get(key) or "").strip().rstrip(".").strip().casefold()
                choices = {v.casefold(): v for v, _ in self.fields[key].choices}
                self.initial[key] = choices.get(value, "")
                if value and value not in choices:
                    self.fields[key].help_text = "Unrecognized previous status. Choose the correct status."


class OrderStatusForm(StatusForm):
    confirm_cash = forms.BooleanField(required=False, label="Confirm cash collected",
        help_text="Only tick after receiving the full cash amount on a completed demo order.")
    order_status = forms.ChoiceField(choices=[("", "Choose status")] + [(v, v) for v in ORDER_STATES])

    class Meta:
        model = m.Orders
        fields = ("order_status", "employee")


class DeliveryStatusForm(StatusForm):
    delivery_status = forms.ChoiceField(choices=[("", "Choose status")] + [(v, v) for v in DELIVERY_STATES])

    class Meta:
        model = m.Deliveries
        fields = ("delivery_status", "employee", "scheduled_date", "delivered_date", "tracking_code")

    delivered_date = forms.DateField(required=False, widget=admin.widgets.AdminDateWidget,
        help_text="Leave blank to use today when marking Delivered.")


@admin.register(m.Orders)
class OrdersAdmin(LinkedAdmin):
    form = OrderStatusForm
    list_display = ('order_id', 'order_date', 'customer', 'order_type', 'final_amount', 'payment_status', 'order_status', 'invoice_pdf')

    @admin.display(description="Invoice")
    def invoice_pdf(self, obj):
        from django.urls import reverse
        from django.utils.html import format_html
        return format_html('<a href="{}">PDF</a>', reverse("maison_invoice", args=[obj.pk]))

    search_fields = ('=order_id', 'customer__first_name', 'customer__last_name', 'customer__email')
    list_filter = ('order_type', 'order_status', 'payment_status', 'order_date')
    editable_fields = ('order_status', 'employee')


@admin.register(m.OrderItems)
class OrderItemsAdmin(HistoryAdmin):
    list_display = ('order', 'product_name', 'quantity', 'unit_price', 'subtotal', 'item_status')
    search_fields = ('=order__order_id', 'product_name')
    list_filter = ('item_status',)


@admin.register(m.Payments)
class PaymentsAdmin(HistoryAdmin):
    list_display = ('payment_reference', 'order', 'payment_method', 'amount_paid', 'payment_status', 'payment_date')
    search_fields = ('payment_reference', '=order__order_id')
    list_filter = ('payment_method', 'payment_status', 'payment_date')


@admin.register(m.Deliveries)
class DeliveriesAdmin(LinkedAdmin):
    form = DeliveryStatusForm
    list_display = ('tracking_code', 'order', 'employee', 'scheduled_date', 'delivery_status')
    search_fields = ('tracking_code', '=order__order_id', 'delivery_address')
    list_filter = ('delivery_status', 'scheduled_date')
    editable_fields = ('delivery_status', 'employee', 'scheduled_date', 'delivered_date', 'tracking_code')


@admin.register(m.CustomerFeedback)
class CustomerFeedbackAdmin(WorkflowAdmin):
    list_display = ('feedback_code', 'order', 'rating', 'feedback_category', 'response_status')
    search_fields = ('feedback_code', 'comments')
    list_filter = ('rating', 'response_status')
    editable_fields = ('response_status',)


@admin.register(m.Ingredients)
class IngredientsAdmin(BakeryAdmin):
    list_display = ('ingredient_name', 'ingredient_code', 'unit_of_measure', 'reorder_level', 'ingredient_status')
    search_fields = ('ingredient_name', 'ingredient_code', 'allergen_info')
    list_filter = ('ingredient_status', 'unit_of_measure')


@admin.register(m.Inventory)
class InventoryAdmin(HistoryAdmin):
    @admin.display(description='Quantity in stock', ordering='quantity_in_stock')
    def balance(self, obj):
        return production.number(obj.quantity_in_stock)

    list_display = ('ingredient', 'balance', 'unit', 'reorder_level', 'stock_status', 'expiry_date')
    search_fields = ('ingredient__ingredient_name', 'storage_location')
    list_filter = ('stock_status', 'unit')


@admin.register(m.StockTransactions)
class StockTransactionsAdmin(HistoryAdmin):
    @admin.display(description='Quantity', ordering='quantity')
    def movement(self, obj):
        return production.number(obj.quantity)

    list_display = ('ingredient', 'transaction_type', 'movement', 'unit', 'transaction_date', 'recorded_by')
    search_fields = ('ingredient__ingredient_name', 'remarks')
    list_filter = ('transaction_type', 'transaction_date')


@admin.register(m.Recipes)
class RecipesAdmin(BakeryAdmin):
    list_display = ('recipe_name', 'recipe_code', 'product', 'batch_quantity', 'batch_unit', 'status')
    search_fields = ('recipe_name', 'recipe_code', 'product__product_name')
    list_filter = ('status', 'difficulty_level')


@admin.register(m.RecipeIngredients)
class RecipeIngredientsAdmin(BakeryAdmin):
    list_display = ('recipe', 'ingredient', 'quantity_required', 'unit', 'is_optional')
    search_fields = ('recipe__recipe_name', 'ingredient__ingredient_name')
    list_filter = ('is_optional', 'unit')


from django.contrib import messages
from django.utils import timezone


class BatchForm(forms.ModelForm):
    class Meta:
        model = m.ProductionBatches
        fields = '__all__'

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        status = data.get('batch_status')
        if self.instance._state.adding:
            old = None
        else:
            current = m.ProductionBatches.objects.select_for_update().get(pk=self.instance.pk)
            old = current.batch_status
            if old in ('COMPLETED', 'CANCELLED'):
                raise forms.ValidationError('This batch is closed. Refresh the page.')
        moves = {None: ('PLANNED', 'IN_PROGRESS'),
                 'PLANNED': ('PLANNED', 'IN_PROGRESS', 'CANCELLED'),
                 'IN_PROGRESS': ('IN_PROGRESS', 'COMPLETED', 'CANCELLED')}
        if status not in moves.get(old, ()):
            raise forms.ValidationError('Save as IN_PROGRESS before completing a batch.')
        if status != 'COMPLETED' and data.get('produced_quantity'):
            raise forms.ValidationError('Enter actual output only when completing the batch.')
        return data

    def _post_clean(self):
        saved_status = self.instance.batch_status
        super()._post_clean()
        if not self.errors and self.cleaned_data.get('batch_status') == 'COMPLETED':
            try:
                self.stock_plan = production.plan(self.instance)
            except forms.ValidationError as exc:
                self.add_error(None, exc)
        # Admin permissions inspect the model instance again while rendering errors.
        # Keep submitted values in the bound form, but restore the persisted status.
        if self.errors:
            self.instance.batch_status = saved_status


@admin.register(m.ProductionBatches)
class ProductionBatchesAdmin(BakeryAdmin):
    form = BatchForm
    readonly_fields = ('completion_time',)
    actions = None

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return (obj is None or obj.batch_status not in ('COMPLETED', 'CANCELLED')) and super().has_change_permission(request, obj)

    def get_readonly_fields(self, request, obj=None):
        fixed = ('recipe', 'batch_code') if obj else ()
        return self.readonly_fields + fixed

    def save_model(self, request, obj, form, change):
        if obj.batch_status == 'COMPLETED':
            obj.completion_time = timezone.now()
        super().save_model(request, obj, form, change)
        if obj.batch_status == 'COMPLETED':
            for alert in production.consume(obj, form.stock_plan):
                self.message_user(request, alert, level=messages.WARNING)

    list_display = ('batch_code', 'recipe', 'planned_quantity', 'produced_quantity', 'production_date', 'batch_status')
    search_fields = ('batch_code', 'recipe__recipe_name')
    list_filter = ('batch_status', 'production_date')


@admin.register(m.Suppliers)
class SuppliersAdmin(BakeryAdmin):
    list_display = ('supplier_name', 'contact_person', 'phone', 'city', 'status')
    search_fields = ('supplier_name', 'contact_person', 'phone', 'email')
    list_filter = ('status', 'city')


from . import receiving


class PurchaseLines(admin.StackedInline):
    model = m.PurchaseItems
    formset = receiving.Lines
    fields = ('ingredient', 'quantity', 'unit', 'unit_price', 'discount_amount',
              'batch_number', 'expiry_date', 'notes')
    extra = 0
    min_num = 1

    def get_formset(self, request, obj=None, **kwargs):
        return super().get_formset(request, obj, validate_min=True, **kwargs)


@admin.register(m.Purchases)
class PurchasesAdmin(BakeryAdmin):
    actions = None

    def has_add_permission(self, request):
        return super().has_add_permission(request) and request.user.has_perm('bakery.add_purchaseitems')

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return (obj is None or obj.purchase_status == 'Ordered') and super().has_change_permission(request, obj)

    def get_inlines(self, request, obj):
        return [] if obj else [PurchaseLines]

    def get_readonly_fields(self, request, obj=None):
        if not obj:
            return ('purchase_status', 'total_cost')
        return [f.name for f in self.model._meta.fields if f.name not in self.editable_fields] + ['items_summary']

    @admin.display(description='Items on invoice')
    def items_summary(self, obj):
        return ' | '.join(f'{i.ingredient} x {i.quantity} {i.unit} (INR {i.line_total})'
                          for i in obj.purchaseitems_set.select_related('ingredient').all())

    def get_form(self, request, obj=None, **kwargs):
        if obj:
            kwargs['form'] = receiving.ReceiptForm
        return super().get_form(request, obj, **kwargs)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.purchase_status = 'Ordered'
        super().save_model(request, obj, form, change)
        if change and obj.purchase_status == 'Received':
            receiving.post(obj, form.receipt)
            self.message_user(request, f'Received {len(form.receipt[1])} item(s) into inventory.')
    list_display = ('invoice_number', 'supplier', 'purchase_date', 'total_cost', 'purchase_status')
    search_fields = ('invoice_number', 'supplier__supplier_name')
    list_filter = ('purchase_status', 'purchase_date')
    editable_fields = ('purchase_status', 'expected_delivery_date', 'remarks')


@admin.register(m.PurchaseItems)
class PurchaseItemsAdmin(HistoryAdmin):
    list_display = ('purchase', 'ingredient', 'quantity', 'unit', 'line_total', 'batch_number')
    search_fields = ('purchase__invoice_number', 'ingredient__ingredient_name', 'batch_number')
    list_filter = ('unit',)


@admin.register(m.ExpenseCategories)
class ExpenseCategoriesAdmin(BakeryAdmin):
    list_display = ('category_name', 'category_code', 'monthly_budget', 'is_recurring', 'category_status')
    search_fields = ('category_name', 'category_code')
    list_filter = ('category_status', 'is_recurring')


@admin.register(m.Expenses)
class ExpensesAdmin(BakeryAdmin):
    list_display = ('expense_code', 'expense_category', 'vendor_name', 'amount', 'expense_date', 'expense_status')
    search_fields = ('expense_code', 'vendor_name', 'invoice_number')
    list_filter = ('expense_status', 'expense_category', 'expense_date')


@admin.register(m.CustomCakeRequests)
class CustomCakeRequestsAdmin(WorkflowAdmin):
    list_display = ('customer_name', 'occasion', 'cake_size', 'flavour', 'required_date', 'request_status')
    search_fields = ('customer_name', 'email', 'occasion')
    list_filter = ('request_status', 'required_date')
    editable_fields = ('request_status',)


@admin.register(m.ContactMessages)
class ContactMessagesAdmin(WorkflowAdmin):
    list_display = ('sender_name', 'email', 'message_status', 'created_at')
    search_fields = ('sender_name', 'email', 'message')
    list_filter = ('message_status',)
    editable_fields = ('message_status',)


@admin.register(m.NewsletterSubscribers)
class NewsletterSubscribersAdmin(WorkflowAdmin):
    list_display = ('email', 'subscription_status', 'subscribed_at')
    search_fields = ('email',)
    list_filter = ('subscription_status',)
    editable_fields = ('subscription_status', 'unsubscribed_at')


@admin.register(m.UserAccounts)
class UserAccountsAdmin(HistoryAdmin):
    list_display = ('login_email', 'customer', 'employee', 'account_role', 'account_status')
    search_fields = ('login_email',)
    list_filter = ('account_role', 'account_status')
    exclude = ("password_hash",)

# Maison Crème Studio dashboard (Step 23)
admin.site.index_template = "studio/index.html"
