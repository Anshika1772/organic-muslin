from celery import shared_task
from django.utils import timezone
from apps.commerce.models import Coupon


@shared_task
def deactivate_expired_coupons():
    """PRD 34.10: Expired coupons auto-deactivate."""
    now = timezone.now()
    return Coupon.objects.filter(status="active", ends_at__lt=now).update(status="inactive")
