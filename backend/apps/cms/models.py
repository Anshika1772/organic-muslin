from django.db import models
from apps.core.models import UUIDTimeStampedModel


class ContentItem(UUIDTimeStampedModel):
    TYPE_CHOICES = [
        ("banner", "Banner"),
        ("section", "Homepage Section"),
        ("faq", "FAQ"),
        ("page", "Policy / Brand Page"),
        ("blog", "Blog Post"),
    ]
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("pending_approval", "Pending Approval"),
        ("published", "Published"),
        ("archived", "Archived"),
    ]

    type = models.CharField(max_length=30, choices=TYPE_CHOICES, db_index=True)
    slug = models.SlugField(max_length=120, null=True, blank=True)
    title = models.CharField(max_length=160)
    body = models.JSONField(default=dict)
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="draft", db_index=True)
    version = models.IntegerField(default=1)
    requires_owner_approval = models.BooleanField(default=False)
    is_tbd = models.BooleanField(default=False)
    publish_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        "accounts.AdminUser", on_delete=models.SET_NULL, null=True, blank=True, related_name="published_content"
    )
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "content_items"
        constraints = [
            models.UniqueConstraint(fields=["type", "slug"], name="uniq_content_type_slug")
        ]
        ordering = ["type", "title"]


class Notification(UUIDTimeStampedModel):
    CHANNEL_CHOICES = [("email", "Email"), ("whatsapp", "WhatsApp")]
    STATUS_CHOICES = [
        ("queued", "Queued"),
        ("sent", "Sent"),
        ("delivered", "Delivered"),
        ("failed", "Failed"),
    ]
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES)
    template = models.CharField(max_length=60)
    recipient = models.CharField(max_length=254)
    subject = models.CharField(max_length=200, blank=True, default="")
    body = models.TextField(blank=True, default="")
    ref_type = models.CharField(max_length=30, null=True, blank=True)
    ref_id = models.UUIDField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="queued", db_index=True)
    provider_ref = models.CharField(max_length=80, blank=True, default="")
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "notifications"
        indexes = [models.Index(fields=["status"]), models.Index(fields=["ref_type", "ref_id"])]
        ordering = ["-created_at"]


class Setting(UUIDTimeStampedModel):
    key = models.CharField(max_length=80, unique=True)
    value = models.JSONField(default=dict)
    description = models.CharField(max_length=240, blank=True, default="")
    updated_by = models.ForeignKey(
        "accounts.AdminUser", on_delete=models.SET_NULL, null=True, blank=True, related_name="updated_settings"
    )

    class Meta:
        db_table = "settings"
        ordering = ["key"]


class NewsletterSubscriber(UUIDTimeStampedModel):
    email = models.EmailField(max_length=254, unique=True)
    consent_granted = models.BooleanField(default=True)
    source = models.CharField(max_length=40, default="footer")
    unsubscribed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "newsletter_subscribers"


class ContactMessage(UUIDTimeStampedModel):
    CATEGORY_CHOICES = [
        ("order", "Order Inquiry"),
        ("sizing", "Sizing & Fit"),
        ("product", "Product & Materials"),
        ("returns", "Returns & Refunds"),
        ("gifting", "Gifting"),
        ("other", "Other"),
    ]
    STATUS_CHOICES = [("open", "Open"), ("replied", "Replied"), ("closed", "Closed")]

    name = models.CharField(max_length=80)
    email = models.EmailField(max_length=254)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default="other")
    order_number = models.CharField(max_length=30, blank=True, default="")
    message = models.TextField()
    attachment_url = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="open")

    class Meta:
        db_table = "contact_messages"
        ordering = ["-created_at"]


class CountryWaitlist(UUIDTimeStampedModel):
    email = models.EmailField(max_length=254)
    country_code = models.CharField(max_length=2)

    class Meta:
        db_table = "country_waitlist"
        constraints = [
            models.UniqueConstraint(fields=["email", "country_code"], name="uniq_waitlist_email_country")
        ]
