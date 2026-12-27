from celery import shared_task
from django.db import transaction
from django.utils import timezone
from apps.commerce.models import Order, OrderEvent
from apps.inventory.services import release_reserved_stock


@shared_task
def release_expired_reservations():
    """PRD BR-S02 / UAT-04: Release reserved stock when unpaid reservation expires (15 min)."""
    now = timezone.now()
    expired_orders = Order.objects.filter(
        status__in=("pending_payment", "payment_failed"),
        stock_released=False,
        stock_committed=False,
        reservation_expires_at__lte=now,
    )
    count = 0
    for order in expired_orders:
        with transaction.atomic():
            locked = Order.objects.select_for_update().get(pk=order.pk)
            if locked.stock_released or locked.stock_committed:
                continue
            items = [(oi.variant, oi.quantity) for oi in locked.items.select_related("variant", "variant__product")]
            release_reserved_stock(items, locked.id, reason_note="Payment reservation expired (BR-S02)")
            prev = locked.status
            locked.status = "cancelled"
            locked.stock_released = True
            locked.cancel_reason = "Payment reservation expired"
            locked.save(update_fields=["status", "stock_released", "cancel_reason", "updated_at"])
            OrderEvent.objects.create(
                order=locked,
                from_status=prev,
                to_status="cancelled",
                actor_type="system",
                note="Reservation expired; stock released automatically.",
            )
            count += 1
    return count
