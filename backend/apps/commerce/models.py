from django.db import models
from django.db.models import Q
from apps.core.models import UUIDTimeStampedModel


class Country(UUIDTimeStampedModel):
    TAX_MODE_CHOICES = [("inclusive", "Tax Inclusive"), ("exclusive", "Tax Exclusive")]
    DUTY_MODE_CHOICES = [("ddp", "Delivered Duty Paid (DDP)"), ("dap", "Delivered At Place (DAP)")]

    code = models.CharField(max_length=2, unique=True)
    name = models.CharField(max_length=60)
    currency = models.CharField(max_length=3, default="INR")
    active = models.BooleanField(default=False)
    tax_mode = models.CharField(max_length=20, choices=TAX_MODE_CHOICES, default="inclusive")
    tax_rate_bps = models.IntegerField(default=0)  # basis points: 500 = 5% (TBD per tax advisor)
    duty_mode = models.CharField(max_length=10, choices=DUTY_MODE_CHOICES, default="ddp")
    duty_note = models.CharField(
        max_length=240,
        default="Applicable local taxes are shown at checkout. Import duties depend on destination regulations.",
    )
    free_shipping_threshold_minor = models.IntegerField(default=0)
    return_window_days = models.SmallIntegerField(default=15)
    cod_enabled = models.BooleanField(default=False)
    cod_max_order_minor = models.IntegerField(default=0)
    is_proposed = models.BooleanField(default=True)

    class Meta:
        db_table = "countries"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class ShippingRate(UUIDTimeStampedModel):
    country = models.ForeignKey(Country, on_delete=models.CASCADE, related_name="shipping_rates")
    method = models.CharField(max_length=40)
    label = models.CharField(max_length=80)
    min_weight_g = models.IntegerField(default=0)
    max_weight_g = models.IntegerField(default=20000)
    price_minor = models.IntegerField(default=0)
    transit_days_min = models.SmallIntegerField(default=3)
    transit_days_max = models.SmallIntegerField(default=7)
    active = models.BooleanField(default=True)

    class Meta:
        db_table = "shipping_rates"
        indexes = [models.Index(fields=["country", "method"])]
        ordering = ["country", "min_weight_g", "price_minor"]


class Coupon(UUIDTimeStampedModel):
    TYPE_CHOICES = [
        ("percent", "Percentage"),
        ("fixed", "Fixed Amount"),
        ("free_shipping", "Free Shipping"),
    ]
    STATUS_CHOICES = [("active", "Active"), ("inactive", "Inactive")]

    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=100, blank=True, default="")
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    value = models.IntegerField(default=0)  # percent 1..100 or minor units
    min_cart_minor = models.IntegerField(null=True, blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    max_uses = models.IntegerField(null=True, blank=True)
    per_customer_limit = models.SmallIntegerField(null=True, blank=True)
    times_used = models.IntegerField(default=0)
    eligibility = models.JSONField(default=dict, blank=True)
    stackable = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")

    class Meta:
        db_table = "coupons"
        indexes = [models.Index(fields=["status", "ends_at"])]
        ordering = ["-created_at"]

    def __str__(self):
        return self.code


class Cart(UUIDTimeStampedModel):
    STATUS_CHOICES = [
        ("active", "Active"),
        ("converted", "Converted"),
        ("abandoned", "Abandoned"),
    ]
    customer = models.ForeignKey("accounts.Customer", on_delete=models.SET_NULL, null=True, blank=True, related_name="carts")
    session_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")
    country = models.CharField(max_length=2, default="IN")
    coupon = models.ForeignKey(Coupon, on_delete=models.SET_NULL, null=True, blank=True, related_name="carts")
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "carts"
        indexes = [models.Index(fields=["customer"])]


class CartItem(UUIDTimeStampedModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.CASCADE, related_name="cart_items")
    quantity = models.SmallIntegerField()

    class Meta:
        db_table = "cart_items"
        constraints = [
            models.UniqueConstraint(fields=["cart", "variant"], name="uniq_cart_variant"),
            models.CheckConstraint(condition=Q(quantity__gte=1) & Q(quantity__lte=10), name="chk_cart_qty_1_10"),
        ]


class CheckoutQuote(UUIDTimeStampedModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="quotes")
    country = models.CharField(max_length=2)
    shipping_method_id = models.CharField(max_length=64, blank=True, default="")
    coupon_code = models.CharField(max_length=30, blank=True, default="")
    currency = models.CharField(max_length=3)
    subtotal_minor = models.IntegerField()
    discount_minor = models.IntegerField(default=0)
    shipping_minor = models.IntegerField(default=0)
    tax_minor = models.IntegerField(default=0)
    duty_minor = models.IntegerField(default=0)
    gift_wrap_minor = models.IntegerField(default=0)
    total_minor = models.IntegerField()
    snapshot = models.JSONField(default=dict)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "checkout_quotes"


class OrderSequence(models.Model):
    """Per-month sequential order numbering (BR-O01: OMD-YYMM-NNNNNN)."""
    yymm = models.CharField(max_length=4, primary_key=True)
    last_number = models.IntegerField(default=0)

    class Meta:
        db_table = "order_sequences"


class Order(UUIDTimeStampedModel):
    STATUS_CHOICES = [
        ("pending_payment", "Pending Payment"),
        ("payment_failed", "Payment Failed"),
        ("paid", "Paid"),
        ("processing", "Processing"),
        ("packed", "Packed"),
        ("shipped", "Shipped"),
        ("delivered", "Delivered"),
        ("delivery_failed", "Delivery Failed"),
        ("returned_to_origin", "Returned to Origin"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
        ("return_requested", "Return Requested"),
    ]

    number = models.CharField(max_length=20, unique=True)
    customer = models.ForeignKey("accounts.Customer", on_delete=models.SET_NULL, null=True, blank=True, related_name="orders")
    email = models.EmailField(max_length=254)
    phone = models.CharField(max_length=20)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="pending_payment", db_index=True)
    currency = models.CharField(max_length=3)
    subtotal_minor = models.IntegerField()
    discount_minor = models.IntegerField(default=0)
    shipping_minor = models.IntegerField(default=0)
    tax_minor = models.IntegerField(default=0)
    duty_minor = models.IntegerField(default=0)
    gift_wrap_minor = models.IntegerField(default=0)
    total_minor = models.IntegerField()
    shipping_address = models.JSONField()
    billing_address = models.JSONField(null=True, blank=True)
    shipping_method_label = models.CharField(max_length=80, blank=True, default="Standard Shipping")
    coupon = models.ForeignKey(Coupon, on_delete=models.SET_NULL, null=True, blank=True, related_name="orders")
    is_gift = models.BooleanField(default=False)
    gift_wrap = models.BooleanField(default=False)
    gift_message = models.CharField(max_length=250, blank=True, default="")
    tags = models.JSONField(default=list, blank=True)
    cancel_reason = models.CharField(max_length=200, blank=True, default="")
    idempotency_key = models.CharField(max_length=64, unique=True)
    request_fingerprint = models.CharField(max_length=64, blank=True, default="")
    reservation_expires_at = models.DateTimeField(null=True, blank=True)
    stock_released = models.BooleanField(default=False)
    stock_committed = models.BooleanField(default=False)
    source = models.CharField(max_length=40, blank=True, default="web")
    placed_at = models.DateTimeField(db_index=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "orders"
        indexes = [models.Index(fields=["status", "placed_at"]), models.Index(fields=["customer"])]
        ordering = ["-placed_at"]

    def __str__(self):
        return self.number


class OrderItem(UUIDTimeStampedModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT, related_name="order_items")
    batch = models.ForeignKey("inventory.Batch", on_delete=models.SET_NULL, null=True, blank=True, related_name="order_items")
    name_snapshot = models.CharField(max_length=160)
    sku_snapshot = models.CharField(max_length=40)
    size_snapshot = models.CharField(max_length=30, blank=True, default="")
    colour_snapshot = models.CharField(max_length=30, blank=True, default="")
    image_snapshot = models.TextField(blank=True, default="")
    unit_price_minor = models.IntegerField()
    discount_alloc_minor = models.IntegerField(default=0)
    tax_minor = models.IntegerField(default=0)
    quantity = models.SmallIntegerField()

    class Meta:
        db_table = "order_items"
        indexes = [models.Index(fields=["order"]), models.Index(fields=["variant"])]


class OrderEvent(UUIDTimeStampedModel):
    ACTOR_TYPES = [("customer", "Customer"), ("admin", "Admin"), ("system", "System")]

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="events")
    from_status = models.CharField(max_length=24, null=True, blank=True)
    to_status = models.CharField(max_length=24)
    actor_type = models.CharField(max_length=20, choices=ACTOR_TYPES)
    actor_id = models.UUIDField(null=True, blank=True)
    note = models.TextField(blank=True, default="")

    class Meta:
        db_table = "order_events"
        indexes = [models.Index(fields=["order", "created_at"])]
        ordering = ["created_at"]


class OrderNote(UUIDTimeStampedModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="internal_notes")
    author = models.ForeignKey("accounts.AdminUser", on_delete=models.SET_NULL, null=True, blank=True)
    body = models.TextField()

    class Meta:
        db_table = "order_notes"
        ordering = ["-created_at"]


class Payment(UUIDTimeStampedModel):
    STATUS_CHOICES = [
        ("created", "Created"),
        ("authorised", "Authorised"),
        ("captured", "Captured"),
        ("failed", "Failed"),
        ("cancelled", "Cancelled"),
    ]
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="payments")
    provider = models.CharField(max_length=30)
    provider_ref = models.CharField(max_length=80)
    gateway_payment_id = models.CharField(max_length=80, blank=True, default="", db_index=True)
    method = models.CharField(max_length=30, blank=True, default="card")
    amount_minor = models.IntegerField()
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="created")
    failure_code = models.CharField(max_length=40, blank=True, default="")
    client_secret = models.CharField(max_length=120, blank=True, default="")
    captured_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "payments"
        constraints = [
            models.UniqueConstraint(fields=["provider", "provider_ref"], name="uniq_payment_provider_ref")
        ]
        indexes = [models.Index(fields=["order"])]


class PaymentEvent(UUIDTimeStampedModel):
    """Idempotent webhook event log (PRD Section 35.17 & 37)."""
    provider = models.CharField(max_length=30)
    event_id = models.CharField(max_length=80)
    type = models.CharField(max_length=60)
    payload = models.JSONField(default=dict)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "payment_events"
        constraints = [
            models.UniqueConstraint(fields=["provider", "event_id"], name="uniq_payment_event")
        ]


class Shipment(UUIDTimeStampedModel):
    STATUS_CHOICES = [
        ("created", "Created"),
        ("in_transit", "In Transit"),
        ("out_for_delivery", "Out for Delivery"),
        ("delivered", "Delivered"),
        ("failed", "Failed"),
        ("returned", "Returned"),
    ]
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="shipments")
    carrier = models.CharField(max_length=40)
    service = models.CharField(max_length=40, blank=True, default="Standard")
    tracking_no = models.CharField(max_length=60, blank=True, default="")
    label_url = models.TextField(blank=True, default="")
    tracking_url = models.TextField(blank=True, default="")
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="created")
    events = models.JSONField(default=list, blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "shipments"
        indexes = [models.Index(fields=["order"]), models.Index(fields=["tracking_no"])]


class ShipmentItem(UUIDTimeStampedModel):
    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="items")
    order_item = models.ForeignKey(OrderItem, on_delete=models.PROTECT, related_name="shipment_items")
    quantity = models.SmallIntegerField()

    class Meta:
        db_table = "shipment_items"
        constraints = [
            models.UniqueConstraint(fields=["shipment", "order_item"], name="uniq_shipment_order_item")
        ]


class ReturnRequest(UUIDTimeStampedModel):
    STATUS_CHOICES = [
        ("requested", "Requested"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("received", "Received"),
        ("inspected", "Inspected"),
        ("completed", "Completed"),
    ]
    RESOLUTION_CHOICES = [("refund", "Refund"), ("exchange", "Exchange")]

    number = models.CharField(max_length=20, unique=True)
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="returns")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="requested", db_index=True)
    resolution = models.CharField(max_length=20, choices=RESOLUTION_CHOICES, null=True, blank=True)
    reason = models.CharField(max_length=60)
    comment = models.TextField(blank=True, default="")
    photos = models.JSONField(default=list, blank=True)
    decided_by = models.ForeignKey(
        "accounts.AdminUser", on_delete=models.SET_NULL, null=True, blank=True, related_name="decided_returns"
    )
    decision_note = models.TextField(blank=True, default="")
    inspection_note = models.TextField(blank=True, default="")

    class Meta:
        db_table = "returns"
        ordering = ["-created_at"]


class ReturnItem(UUIDTimeStampedModel):
    CONDITION_CHOICES = [("restock", "Restock"), ("damaged", "Damaged")]
    return_request = models.ForeignKey(ReturnRequest, on_delete=models.CASCADE, related_name="items")
    order_item = models.ForeignKey(OrderItem, on_delete=models.PROTECT, related_name="return_items")
    quantity = models.SmallIntegerField()
    condition = models.CharField(max_length=20, choices=CONDITION_CHOICES, null=True, blank=True)

    class Meta:
        db_table = "return_items"
        constraints = [
            models.UniqueConstraint(fields=["return_request", "order_item"], name="uniq_return_order_item")
        ]


class Refund(UUIDTimeStampedModel):
    STATUS_CHOICES = [
        ("requested", "Requested"),
        ("approved", "Approved"),
        ("processing", "Processing"),
        ("completed", "Completed"),
        ("failed", "Failed"),
    ]
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    return_request = models.ForeignKey(
        ReturnRequest, on_delete=models.SET_NULL, null=True, blank=True, related_name="refunds"
    )
    amount_minor = models.IntegerField()
    reason = models.CharField(max_length=120)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="requested")
    provider_ref = models.CharField(max_length=80, blank=True, default="")
    requested_by = models.ForeignKey(
        "accounts.AdminUser", on_delete=models.SET_NULL, null=True, blank=True, related_name="requested_refunds"
    )
    approved_by = models.ForeignKey(
        "accounts.AdminUser", on_delete=models.SET_NULL, null=True, blank=True, related_name="approved_refunds"
    )
    note = models.TextField(blank=True, default="")

    class Meta:
        db_table = "refunds"
        constraints = [models.CheckConstraint(condition=Q(amount_minor__gt=0), name="chk_refund_amount_gt_0")]
        indexes = [models.Index(fields=["payment"])]
        ordering = ["-created_at"]


class CouponRedemption(UUIDTimeStampedModel):
    coupon = models.ForeignKey(Coupon, on_delete=models.PROTECT, related_name="redemptions")
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="coupon_redemptions")
    customer = models.ForeignKey("accounts.Customer", on_delete=models.SET_NULL, null=True, blank=True)
    email = models.EmailField(max_length=254, blank=True, default="")
    amount_minor = models.IntegerField()

    class Meta:
        db_table = "coupon_redemptions"
        indexes = [models.Index(fields=["coupon"]), models.Index(fields=["customer", "coupon"])]
