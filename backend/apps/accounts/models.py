from django.db import models
from django.db.models import Q
from apps.core.models import UUIDTimeStampedModel


class Customer(UUIDTimeStampedModel):
    STATUS_CHOICES = [
        ("active", "Active"),
        ("locked", "Locked"),
        ("deactivated", "Deactivated"),
        ("anonymised", "Anonymised"),
    ]

    email = models.EmailField(max_length=254, unique=True)
    password_hash = models.TextField(null=True, blank=True)
    full_name = models.CharField(max_length=80)
    phone = models.CharField(max_length=20, null=True, blank=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active", db_index=True)
    marketing_consent = models.BooleanField(default=False)
    marketing_consent_at = models.DateTimeField(null=True, blank=True)
    whatsapp_consent = models.BooleanField(default=False)
    whatsapp_consent_at = models.DateTimeField(null=True, blank=True)
    tags = models.JSONField(default=list, blank=True)
    internal_notes = models.TextField(blank=True, default="")
    last_login_at = models.DateTimeField(null=True, blank=True)
    failed_login_count = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "customers"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.full_name} <{self.email}>"

    @property
    def is_verified(self) -> bool:
        return self.email_verified_at is not None


class Address(UUIDTimeStampedModel):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="addresses")
    label = models.CharField(max_length=30, null=True, blank=True)
    recipient_name = models.CharField(max_length=80)
    phone = models.CharField(max_length=20)
    line1 = models.CharField(max_length=100)
    line2 = models.CharField(max_length=100, null=True, blank=True)
    city = models.CharField(max_length=60)
    region = models.CharField(max_length=60, null=True, blank=True)
    postal_code = models.CharField(max_length=12)
    country = models.CharField(max_length=2)
    is_default = models.BooleanField(default=False)

    class Meta:
        db_table = "addresses"
        constraints = [
            models.UniqueConstraint(
                fields=["customer"],
                condition=Q(is_default=True),
                name="uniq_default_address_per_customer",
            )
        ]

    def to_snapshot(self) -> dict:
        return {
            "recipient_name": self.recipient_name,
            "phone": self.phone,
            "line1": self.line1,
            "line2": self.line2 or "",
            "city": self.city,
            "region": self.region or "",
            "postal_code": self.postal_code,
            "country": self.country,
        }


class CustomerToken(UUIDTimeStampedModel):
    PURPOSE_CHOICES = [
        ("email_verify", "Email Verification"),
        ("password_reset", "Password Reset"),
    ]
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="tokens")
    purpose = models.CharField(max_length=30, choices=PURPOSE_CHOICES, db_index=True)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "customer_tokens"


class CustomerSession(UUIDTimeStampedModel):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="sessions")
    token_hash = models.CharField(max_length=64, unique=True)
    csrf_token = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    ip = models.CharField(max_length=64, null=True, blank=True)
    user_agent = models.TextField(blank=True, default="")

    class Meta:
        db_table = "customer_sessions"


class Role(UUIDTimeStampedModel):
    NAME_CHOICES = [
        ("owner", "Owner"),
        ("operations", "Operations"),
        ("support", "Support"),
        ("finance", "Finance"),
    ]
    name = models.CharField(max_length=40, unique=True, choices=NAME_CHOICES)
    permissions = models.JSONField(default=dict)

    class Meta:
        db_table = "roles"

    def __str__(self):
        return self.name


class AdminUser(UUIDTimeStampedModel):
    STATUS_CHOICES = [
        ("active", "Active"),
        ("locked", "Locked"),
        ("deactivated", "Deactivated"),
    ]
    email = models.EmailField(max_length=254, unique=True)
    password_hash = models.TextField()
    full_name = models.CharField(max_length=80)
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="admins")
    mfa_secret_enc = models.BinaryField()
    mfa_enabled = models.BooleanField(default=True)
    recovery_codes_hash = models.JSONField(default=list)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")
    failed_login_count = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    last_login_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "admin_users"
        ordering = ["full_name"]

    def __str__(self):
        return f"{self.full_name} ({self.role.name})"


class AdminMFAChallenge(UUIDTimeStampedModel):
    admin_user = models.ForeignKey(AdminUser, on_delete=models.CASCADE, related_name="mfa_challenges")
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    ip = models.CharField(max_length=64, null=True, blank=True)
    user_agent = models.TextField(blank=True, default="")

    class Meta:
        db_table = "admin_mfa_challenges"


class AdminSession(UUIDTimeStampedModel):
    admin_user = models.ForeignKey(AdminUser, on_delete=models.CASCADE, related_name="sessions")
    token_hash = models.CharField(max_length=64, unique=True)
    csrf_token = models.CharField(max_length=64)
    mfa_verified = models.BooleanField(default=False)
    last_activity_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    ip = models.CharField(max_length=64, null=True, blank=True)
    user_agent = models.TextField(blank=True, default="")

    class Meta:
        db_table = "admin_sessions"


class Consent(UUIDTimeStampedModel):
    PURPOSE_CHOICES = [
        ("marketing_email", "Marketing Email"),
        ("whatsapp", "WhatsApp"),
        ("cookies_analytics", "Cookies Analytics"),
    ]
    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True, related_name="consents")
    email = models.EmailField(max_length=254, null=True, blank=True)
    purpose = models.CharField(max_length=30, choices=PURPOSE_CHOICES)
    granted = models.BooleanField()
    source = models.CharField(max_length=40)
    ip = models.CharField(max_length=64, null=True, blank=True)

    class Meta:
        db_table = "consents"
        indexes = [models.Index(fields=["customer", "purpose"])]
