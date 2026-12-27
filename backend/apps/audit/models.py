from django.db import models
from apps.core.models import UUIDTimeStampedModel


class AuditLog(UUIDTimeStampedModel):
    """
    Immutable append-only audit trail (PRD Section 35.38, BR-R10, FR-ADM-10, UAT-41).
    No updates or deletes permitted.
    """
    ACTOR_TYPES = [("admin", "Admin"), ("system", "System"), ("customer", "Customer")]

    actor_type = models.CharField(max_length=20, choices=ACTOR_TYPES)
    actor_id = models.UUIDField(null=True, blank=True)
    actor_label = models.CharField(max_length=120, blank=True, default="")
    action = models.CharField(max_length=60, db_index=True)
    entity = models.CharField(max_length=40, db_index=True)
    entity_id = models.UUIDField(null=True, blank=True)
    before = models.JSONField(null=True, blank=True)
    after = models.JSONField(null=True, blank=True)
    ip = models.CharField(max_length=64, null=True, blank=True)
    user_agent = models.TextField(blank=True, default="")

    class Meta:
        db_table = "audit_logs"
        indexes = [models.Index(fields=["entity", "entity_id"]), models.Index(fields=["actor_id", "created_at"])]
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("AuditLog is immutable; updates are forbidden.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("AuditLog is immutable; deletes are forbidden.")


class PriceHistory(UUIDTimeStampedModel):
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.CASCADE, related_name="price_history")
    old_price_minor = models.IntegerField()
    new_price_minor = models.IntegerField()
    currency = models.CharField(max_length=3, default="INR")
    changed_by = models.ForeignKey("accounts.AdminUser", on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        db_table = "price_history"
        ordering = ["-created_at"]


class PrivacyRequest(UUIDTimeStampedModel):
    TYPE_CHOICES = [("export", "Data Export"), ("deletion", "Account Deletion")]
    STATUS_CHOICES = [("requested", "Requested"), ("processing", "Processing"), ("completed", "Completed"), ("rejected", "Rejected")]

    customer = models.ForeignKey("accounts.Customer", on_delete=models.CASCADE, related_name="privacy_requests")
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="requested")
    note = models.TextField(blank=True, default="")
    processed_by = models.ForeignKey("accounts.AdminUser", on_delete=models.SET_NULL, null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "privacy_requests"
        ordering = ["-created_at"]
