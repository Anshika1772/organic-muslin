from django.db import models
from django.db.models import Q
from apps.core.models import UUIDTimeStampedModel


class Batch(UUIDTimeStampedModel):
    QC_CHOICES = [("pending", "Pending"), ("passed", "Passed"), ("failed", "Failed")]

    supplier = models.ForeignKey("catalog.Supplier", on_delete=models.PROTECT, related_name="batches")
    batch_code = models.CharField(max_length=40, unique=True)
    received_at = models.DateField()
    certification = models.ForeignKey(
        "catalog.CertificationRecord", on_delete=models.SET_NULL, null=True, blank=True, related_name="batches"
    )
    qc_status = models.CharField(max_length=20, choices=QC_CHOICES, default="pending")

    class Meta:
        db_table = "batches"
        ordering = ["-received_at"]

    def __str__(self):
        return self.batch_code


class Inventory(UUIDTimeStampedModel):
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT, related_name="inventory_records")
    location = models.CharField(max_length=30, default="main")
    batch = models.ForeignKey(Batch, on_delete=models.SET_NULL, null=True, blank=True, related_name="inventory_records")
    on_hand = models.IntegerField(default=0)
    reserved = models.IntegerField(default=0)
    damaged = models.IntegerField(default=0)

    class Meta:
        db_table = "inventory"
        constraints = [
            models.CheckConstraint(condition=Q(on_hand__gte=0), name="chk_inv_on_hand_gte_0"),
            models.CheckConstraint(condition=Q(reserved__gte=0), name="chk_inv_reserved_gte_0"),
            models.CheckConstraint(condition=Q(damaged__gte=0), name="chk_inv_damaged_gte_0"),
            models.UniqueConstraint(fields=["variant", "location", "batch"], name="uniq_inv_variant_loc_batch"),
        ]

    @property
    def available(self) -> int:
        """BR-S01: Available = on_hand - reserved - damaged."""
        return max(0, self.on_hand - self.reserved - self.damaged)


class InventoryMovement(UUIDTimeStampedModel):
    """
    Append-only stock ledger (PRD Section 35.10, BR-S04, BR-S08).
    No updates or deletes allowed.
    """
    REASON_CHOICES = [
        ("receive", "Receive Stock"),
        ("sale", "Sale"),
        ("reserve", "Payment Reservation"),
        ("release", "Reservation Release"),
        ("return_restock", "Return Restock"),
        ("damage", "Mark Damaged"),
        ("correction", "Count Correction"),
        ("loss", "Loss"),
        ("other", "Other"),
    ]
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT, related_name="movements")
    batch = models.ForeignKey(Batch, on_delete=models.SET_NULL, null=True, blank=True, related_name="movements")
    delta = models.IntegerField()
    reason = models.CharField(max_length=30, choices=REASON_CHOICES)
    ref_type = models.CharField(max_length=30, null=True, blank=True)
    ref_id = models.UUIDField(null=True, blank=True)
    actor = models.ForeignKey("accounts.AdminUser", on_delete=models.SET_NULL, null=True, blank=True, related_name="stock_movements")
    note = models.TextField(blank=True, default="")

    class Meta:
        db_table = "inventory_movements"
        indexes = [models.Index(fields=["variant", "created_at"])]
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("InventoryMovement ledger is append-only; updates are forbidden.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("InventoryMovement ledger is append-only; deletes are forbidden.")


class LowStockAlert(UUIDTimeStampedModel):
    STATUS_CHOICES = [("open", "Open"), ("resolved", "Resolved")]
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.CASCADE, related_name="low_stock_alerts")
    threshold = models.IntegerField()
    available_at_alert = models.IntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="open")
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "low_stock_alerts"
        ordering = ["-created_at"]
