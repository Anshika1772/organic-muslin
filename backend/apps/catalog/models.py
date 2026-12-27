from django.db import models
from django.db.models import Q
from django.utils import timezone
from apps.core.models import UUIDTimeStampedModel


class Category(UUIDTimeStampedModel):
    STATUS_CHOICES = [("active", "Active"), ("archived", "Archived")]

    parent = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True, related_name="children")
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=80, unique=True)
    description = models.TextField(blank=True, default="")
    image_url = models.TextField(blank=True, default="")
    sort_order = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")

    class Meta:
        db_table = "categories"
        ordering = ["sort_order", "name"]
        indexes = [models.Index(fields=["parent", "sort_order"])]

    def __str__(self):
        return self.name


class CategoryRedirect(UUIDTimeStampedModel):
    old_slug = models.SlugField(max_length=80, unique=True)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="redirects")

    class Meta:
        db_table = "category_redirects"


class Supplier(UUIDTimeStampedModel):
    STATUS_CHOICES = [
        ("candidate", "Candidate"),
        ("approved", "Approved"),
        ("suspended", "Suspended"),
    ]
    name = models.CharField(max_length=120)
    country = models.CharField(max_length=2)
    address = models.TextField(blank=True, default="")
    contact = models.JSONField(default=dict)
    moq = models.IntegerField(null=True, blank=True)
    lead_time_days = models.SmallIntegerField(null=True, blank=True)
    payment_terms = models.CharField(max_length=120, blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="candidate", db_index=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        db_table = "suppliers"
        ordering = ["name"]

    def __str__(self):
        return self.name


class CertificationRecord(UUIDTimeStampedModel):
    TYPE_CHOICES = [
        ("gots_licence", "GOTS Licence"),
        ("transaction_cert", "Transaction Certificate"),
        ("other", "Other"),
    ]
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("verified", "Verified"),
        ("rejected", "Rejected"),
    ]
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="certifications")
    type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    number = models.CharField(max_length=60)
    scope = models.TextField()
    issued_at = models.DateField()
    expires_at = models.DateField()
    file_url = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    verified_by = models.ForeignKey(
        "accounts.AdminUser",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_certifications",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    check_url = models.TextField(blank=True, default="")
    is_demo = models.BooleanField(default=False)
    expiry_alert_sent = models.BooleanField(default=False)

    class Meta:
        db_table = "certification_records"
        indexes = [models.Index(fields=["expires_at", "status"])]
        ordering = ["-expires_at"]

    @property
    def is_valid_for_display(self) -> bool:
        """PRD FR-CAT-03 / BR-C02: Only verified AND unexpired certificates display on storefront."""
        return self.status == "verified" and self.expires_at >= timezone.now().date()

    @property
    def days_until_expiry(self) -> int:
        return (self.expires_at - timezone.now().date()).days


class Product(UUIDTimeStampedModel):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("published", "Published"),
        ("archived", "Archived"),
    ]
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    supplier = models.ForeignKey(Supplier, on_delete=models.SET_NULL, null=True, blank=True, related_name="products")
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    short_description = models.CharField(max_length=240, blank=True, default="")
    description = models.TextField(blank=True, default="")
    material = models.CharField(max_length=200, blank=True, default="")
    material_verified = models.BooleanField(default=False)
    specs = models.JSONField(default=list, blank=True)  # [{label, value, verified}]
    care_text = models.TextField(blank=True, default="")
    size_guide = models.JSONField(default=list, blank=True)  # [{size, age, weight, length, fit_note}]
    faqs = models.JSONField(default=list, blank=True)  # [{question, answer}]
    badges = models.JSONField(default=list, blank=True)  # ["Best Seller", "New Arrival", "Gift Ready"]
    tags = models.JSONField(default=list, blank=True)
    packaging_notes = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft", db_index=True)
    is_bundle = models.BooleanField(default=False)
    is_final_sale = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)
    is_bestseller = models.BooleanField(default=False)
    seo_title = models.CharField(max_length=70, blank=True, default="")
    seo_description = models.CharField(max_length=160, blank=True, default="")
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "products"
        indexes = [models.Index(fields=["status", "category"])]
        ordering = ["-is_featured", "-published_at", "-created_at"]

    def __str__(self):
        return self.name


class ProductCertification(UUIDTimeStampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="certification_links")
    certification = models.ForeignKey(CertificationRecord, on_delete=models.PROTECT, related_name="product_links")

    class Meta:
        db_table = "product_certifications"
        constraints = [
            models.UniqueConstraint(fields=["product", "certification"], name="uniq_product_certification")
        ]


class ProductVariant(UUIDTimeStampedModel):
    STATUS_CHOICES = [("active", "Active"), ("inactive", "Inactive")]

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    sku = models.CharField(max_length=40, unique=True)
    size = models.CharField(max_length=20, blank=True, default="ONE")
    colour = models.CharField(max_length=30, blank=True, default="Ivory")
    colour_hex = models.CharField(max_length=7, blank=True, default="#FAF8F3")
    price_minor = models.IntegerField()
    compare_at_minor = models.IntegerField(null=True, blank=True)
    currency = models.CharField(max_length=3, default="INR")
    weight_g = models.IntegerField(default=250)
    barcode = models.CharField(max_length=32, blank=True, default="")
    low_stock_threshold = models.SmallIntegerField(default=5)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")

    class Meta:
        db_table = "product_variants"
        constraints = [
            models.CheckConstraint(condition=Q(price_minor__gte=0), name="chk_variant_price_gte_0"),
            models.CheckConstraint(condition=Q(weight_g__gt=0), name="chk_variant_weight_gt_0"),
        ]
        ordering = ["price_minor", "sku"]

    def __str__(self):
        return f"{self.sku} ({self.colour} / {self.size})"


class VariantPrice(UUIDTimeStampedModel):
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, related_name="country_prices")
    country = models.CharField(max_length=2)
    currency = models.CharField(max_length=3)
    price_minor = models.IntegerField()
    tax_inclusive = models.BooleanField(default=True)

    class Meta:
        db_table = "variant_prices"
        constraints = [
            models.UniqueConstraint(fields=["variant", "country"], name="uniq_variant_country_price")
        ]


class ProductImage(UUIDTimeStampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    variant = models.ForeignKey(ProductVariant, on_delete=models.SET_NULL, null=True, blank=True, related_name="images")
    url = models.TextField()
    alt_text = models.CharField(max_length=160)
    sort_order = models.IntegerField(default=0)

    class Meta:
        db_table = "product_images"
        ordering = ["sort_order", "created_at"]
        indexes = [models.Index(fields=["product", "sort_order"])]


class BundleItem(UUIDTimeStampedModel):
    bundle_product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="bundle_components")
    variant = models.ForeignKey(ProductVariant, on_delete=models.PROTECT, related_name="in_bundles")
    quantity = models.SmallIntegerField(default=1)

    class Meta:
        db_table = "bundle_items"
        constraints = [
            models.UniqueConstraint(fields=["bundle_product", "variant"], name="uniq_bundle_component"),
            models.CheckConstraint(condition=Q(quantity__gt=0), name="chk_bundle_qty_gt_0"),
        ]


class Collection(UUIDTimeStampedModel):
    TYPE_CHOICES = [("manual", "Manual"), ("rule", "Rule-based")]
    STATUS_CHOICES = [("active", "Active"), ("archived", "Archived")]

    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True, default="")
    image_url = models.TextField(blank=True, default="")
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default="manual")
    rules = models.JSONField(default=dict, blank=True)
    products = models.ManyToManyField(Product, blank=True, related_name="collections")
    sort_order = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")

    class Meta:
        db_table = "collections"
        ordering = ["sort_order", "name"]


class Review(UUIDTimeStampedModel):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("published", "Published"),
        ("rejected", "Rejected"),
        ("hidden", "Hidden"),
    ]
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    customer = models.ForeignKey("accounts.Customer", on_delete=models.CASCADE, related_name="reviews")
    order_item = models.ForeignKey("commerce.OrderItem", on_delete=models.PROTECT, related_name="reviews")
    rating = models.SmallIntegerField()
    title = models.CharField(max_length=100, blank=True, default="")
    body = models.TextField()
    images = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    brand_reply = models.TextField(blank=True, default="")
    reject_reason = models.CharField(max_length=200, blank=True, default="")
    reported_count = models.IntegerField(default=0)
    moderated_by = models.ForeignKey(
        "accounts.AdminUser", on_delete=models.SET_NULL, null=True, blank=True, related_name="moderated_reviews"
    )

    class Meta:
        db_table = "reviews"
        constraints = [
            models.UniqueConstraint(fields=["customer", "order_item"], name="uniq_review_per_order_item"),
            models.CheckConstraint(condition=Q(rating__gte=1) & Q(rating__lte=5), name="chk_review_rating_1_5"),
        ]
        indexes = [models.Index(fields=["product", "status"])]
        ordering = ["-created_at"]


class WishlistItem(UUIDTimeStampedModel):
    customer = models.ForeignKey("accounts.Customer", on_delete=models.CASCADE, related_name="wishlist_items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="wishlisted_by")

    class Meta:
        db_table = "wishlist_items"
        constraints = [
            models.UniqueConstraint(fields=["customer", "product"], name="uniq_wishlist_customer_product")
        ]


class StockAlertSubscription(UUIDTimeStampedModel):
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, related_name="stock_subscriptions")
    email = models.EmailField(max_length=254)
    notified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "stock_alert_subscriptions"
        constraints = [
            models.UniqueConstraint(fields=["variant", "email"], name="uniq_stock_alert_variant_email")
        ]
