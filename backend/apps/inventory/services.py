"""
Inventory management services enforcing BR-S01 to BR-S08:
- Available = on_hand - reserved - damaged (BR-S01)
- Row locking via select_for_update inside transactions (BR-S03)
- Bundles deduct each component variant (BR-S06)
- Low-stock alerts fired once per crossing (BR-S07)
- Append-only movement ledger for every change (BR-S08)
"""
import os
from django.db import transaction
from django.utils import timezone
from apps.audit.services import log_audit_event
from apps.catalog.models import BundleItem, ProductVariant
from apps.cms.services import dispatch_email_notification
from apps.core.exceptions import PRDAPIException
from apps.inventory.models import Batch, Inventory, InventoryMovement, LowStockAlert


def get_primary_inventory(variant: ProductVariant, for_update: bool = False) -> Inventory:
    qs = Inventory.objects.filter(variant=variant, location="main").order_by("created_at")
    if for_update:
        qs = qs.select_for_update()
    inv = qs.first()
    if not inv:
        inv = Inventory.objects.create(variant=variant, location="main", on_hand=0, reserved=0, damaged=0)
        if for_update:
            inv = Inventory.objects.select_for_update().get(pk=inv.pk)
    return inv


def get_variant_available_qty(variant: ProductVariant) -> int:
    """BR-S01 & BR-S06: Bundle availability = min across component variants."""
    if variant.product.is_bundle:
        components = list(BundleItem.objects.select_related("variant").filter(bundle_product=variant.product))
        if components:
            avail_list = []
            for comp in components:
                comp_avail = sum(
                    r.available for r in Inventory.objects.filter(variant=comp.variant)
                )
                avail_list.append(comp_avail // comp.quantity)
            return max(0, min(avail_list))
    return sum(r.available for r in Inventory.objects.filter(variant=variant))


def format_available_display(qty: int) -> str:
    """PRD Section 36.5: Returns exact number only up to 5, else 'more than 5'."""
    if qty <= 0:
        return "0"
    if qty <= 5:
        return str(qty)
    return "more than 5"


def _expand_variant_requirements(variant: ProductVariant, quantity: int) -> list[tuple[ProductVariant, int]]:
    """Expand bundle products into component SKUs (BR-S06)."""
    if variant.product.is_bundle:
        components = list(BundleItem.objects.select_related("variant").filter(bundle_product=variant.product))
        if components:
            return [(c.variant, c.quantity * quantity) for c in components]
    return [(variant, quantity)]


def _check_and_create_low_stock_alert(variant: ProductVariant, inv: Inventory):
    available = inv.available
    threshold = variant.low_stock_threshold
    if available <= threshold:
        existing_open = LowStockAlert.objects.filter(variant=variant, status="open").exists()
        if not existing_open:
            LowStockAlert.objects.create(
                variant=variant,
                threshold=threshold,
                available_at_alert=available,
                status="open",
            )
            alert_recipient = os.getenv("ADMIN_ALERT_EMAIL", "").strip() or "operations@example.com"
            dispatch_email_notification(
                "admin_alert",
                alert_recipient,
                {
                    "alert_type": f"Low Stock ({variant.sku})",
                    "detail": f"Variant {variant.sku} has {available} available (threshold {threshold}).",
                },
                ref_type="variant",
                ref_id=variant.id,
            )
    else:
        LowStockAlert.objects.filter(variant=variant, status="open").update(
            status="resolved", resolved_at=timezone.now()
        )


def reserve_stock_for_items(items: list[tuple[ProductVariant, int]], order_id):
    """
    Atomically lock inventory rows and reserve stock during payment (BR-S02, BR-S03).
    Raises 409 STOCK_UNAVAILABLE if any item lacks sufficient available stock.
    """
    expanded: dict[str, tuple[ProductVariant, int]] = {}
    for variant, qty in items:
        for target_var, req_qty in _expand_variant_requirements(variant, qty):
            key = str(target_var.id)
            if key in expanded:
                expanded[key] = (target_var, expanded[key][1] + req_qty)
            else:
                expanded[key] = (target_var, req_qty)

    # Sort by variant id to avoid deadlocks
    for _, (target_var, req_qty) in sorted(expanded.items(), key=lambda kv: kv[0]):
        inv = get_primary_inventory(target_var, for_update=True)
        if inv.available < req_qty:
            raise PRDAPIException(
                code="STOCK_UNAVAILABLE",
                message=f"One item ({target_var.product.name}) is no longer available.",
                status_code=409,
                fields={"variant_id": str(target_var.id), "available": inv.available},
            )
        inv.reserved += req_qty
        inv.save(update_fields=["reserved", "updated_at"])
        InventoryMovement.objects.create(
            variant=target_var,
            batch=inv.batch,
            delta=-req_qty,
            reason="reserve",
            ref_type="order",
            ref_id=order_id,
            note="Stock reserved for pending payment",
        )
        _check_and_create_low_stock_alert(target_var, inv)


def commit_reserved_stock_to_sale(items: list[tuple[ProductVariant, int]], order_id):
    """BR-S04: Convert reserved stock to sold when payment is captured."""
    expanded: dict[str, tuple[ProductVariant, int]] = {}
    for variant, qty in items:
        for target_var, req_qty in _expand_variant_requirements(variant, qty):
            key = str(target_var.id)
            if key in expanded:
                expanded[key] = (target_var, expanded[key][1] + req_qty)
            else:
                expanded[key] = (target_var, req_qty)

    for _, (target_var, req_qty) in sorted(expanded.items(), key=lambda kv: kv[0]):
        inv = get_primary_inventory(target_var, for_update=True)
        inv.reserved = max(0, inv.reserved - req_qty)
        inv.on_hand = max(0, inv.on_hand - req_qty)
        inv.save(update_fields=["reserved", "on_hand", "updated_at"])
        InventoryMovement.objects.create(
            variant=target_var,
            batch=inv.batch,
            delta=-req_qty,
            reason="sale",
            ref_type="order",
            ref_id=order_id,
            note="Reserved stock converted to sold on payment capture",
        )
        _check_and_create_low_stock_alert(target_var, inv)


def release_reserved_stock(items: list[tuple[ProductVariant, int]], order_id, reason_note: str = "Reservation released"):
    """BR-S02: Release held stock on expiry, payment failure, or cancellation."""
    expanded: dict[str, tuple[ProductVariant, int]] = {}
    for variant, qty in items:
        for target_var, req_qty in _expand_variant_requirements(variant, qty):
            key = str(target_var.id)
            if key in expanded:
                expanded[key] = (target_var, expanded[key][1] + req_qty)
            else:
                expanded[key] = (target_var, req_qty)

    for _, (target_var, req_qty) in sorted(expanded.items(), key=lambda kv: kv[0]):
        inv = get_primary_inventory(target_var, for_update=True)
        inv.reserved = max(0, inv.reserved - req_qty)
        inv.save(update_fields=["reserved", "updated_at"])
        InventoryMovement.objects.create(
            variant=target_var,
            batch=inv.batch,
            delta=req_qty,
            reason="release",
            ref_type="order",
            ref_id=order_id,
            note=reason_note,
        )
        _check_and_create_low_stock_alert(target_var, inv)


def restock_sold_stock(items: list[tuple[ProductVariant, int]], ref_type: str, ref_id, reason: str = "return_restock", actor=None, note: str = ""):
    expanded: dict[str, tuple[ProductVariant, int]] = {}
    for variant, qty in items:
        for target_var, req_qty in _expand_variant_requirements(variant, qty):
            key = str(target_var.id)
            if key in expanded:
                expanded[key] = (target_var, expanded[key][1] + req_qty)
            else:
                expanded[key] = (target_var, req_qty)

    for _, (target_var, req_qty) in sorted(expanded.items(), key=lambda kv: kv[0]):
        inv = get_primary_inventory(target_var, for_update=True)
        inv.on_hand += req_qty
        inv.save(update_fields=["on_hand", "updated_at"])
        InventoryMovement.objects.create(
            variant=target_var,
            batch=inv.batch,
            delta=req_qty,
            reason=reason,
            ref_type=ref_type,
            ref_id=ref_id,
            actor=actor,
            note=note or "Restocked after inspection/cancellation",
        )
        _check_and_create_low_stock_alert(target_var, inv)


def adjust_inventory(
    *,
    variant: ProductVariant,
    delta: int,
    reason: str,
    note: str = "",
    batch: Batch | None = None,
    mark_damaged: bool = False,
    actor=None,
    request=None,
) -> tuple[Inventory, InventoryMovement]:
    """BR-S08 & PRD 36.14: Manual stock adjustment with reason, negative guard, ledger & audit log."""
    valid_reasons = {c[0] for c in InventoryMovement.REASON_CHOICES}
    if reason not in valid_reasons:
        raise PRDAPIException("VALIDATION_ERROR", "Select a valid reason.", 400, {"reason": "Select a reason."})
    if delta == 0:
        raise PRDAPIException("VALIDATION_ERROR", "Adjustment quantity cannot be zero.", 400, {"delta": "Enter a non-zero quantity."})

    with transaction.atomic():
        inv = get_primary_inventory(variant, for_update=True)
        before = {"on_hand": inv.on_hand, "reserved": inv.reserved, "damaged": inv.damaged, "available": inv.available}

        if mark_damaged:
            dmg_qty = abs(delta)
            if inv.on_hand - inv.reserved - inv.damaged < dmg_qty:
                raise PRDAPIException(
                    "NEGATIVE_STOCK",
                    "Adjustment would make available stock negative.",
                    422,
                    {"delta": "Adjustment would make stock negative."},
                )
            inv.damaged += dmg_qty
            ledger_delta = -dmg_qty
        else:
            new_on_hand = inv.on_hand + delta
            if new_on_hand < 0 or (new_on_hand - inv.reserved - inv.damaged) < 0:
                raise PRDAPIException(
                    "NEGATIVE_STOCK",
                    "Adjustment would make stock negative.",
                    422,
                    {"delta": "Adjustment would make stock negative."},
                )
            inv.on_hand = new_on_hand
            ledger_delta = delta

        if batch is not None:
            inv.batch = batch
        inv.save(update_fields=["on_hand", "damaged", "batch", "updated_at"])

        movement = InventoryMovement.objects.create(
            variant=variant,
            batch=batch or inv.batch,
            delta=ledger_delta,
            reason=reason,
            ref_type="adjustment",
            actor=actor,
            note=note,
        )
        _check_and_create_low_stock_alert(variant, inv)

        after = {"on_hand": inv.on_hand, "reserved": inv.reserved, "damaged": inv.damaged, "available": inv.available}
        log_audit_event(
            actor_type="admin",
            actor_id=actor.id if actor else None,
            action="inventory_adjust",
            entity="inventory",
            entity_id=inv.id,
            before=before,
            after={**after, "reason": reason, "delta": delta, "sku": variant.sku, "note": note},
            request=request,
        )
    return inv, movement
