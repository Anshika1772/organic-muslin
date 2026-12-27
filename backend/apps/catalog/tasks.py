from datetime import timedelta
from celery import shared_task
from django.conf import settings
from django.utils import timezone
from apps.catalog.models import CertificationRecord
from apps.cms.services import dispatch_email_notification


@shared_task
def check_expiring_certifications():
    """PRD FR-ADM-06 / 34.6: Alert Owner & Operations 30 days before expiry."""
    alert_days = getattr(settings, "DEFAULT_CERT_EXPIRY_ALERT_DAYS", 30)
    cutoff = timezone.now().date() + timedelta(days=alert_days)
    expiring = CertificationRecord.objects.select_related("supplier").filter(
        status="verified",
        expires_at__lte=cutoff,
        expires_at__gte=timezone.now().date(),
        expiry_alert_sent=False,
    )
    count = 0
    for cert in expiring:
        dispatch_email_notification(
            "admin_alert",
            "operations@example.com",
            {
                "alert_type": f"Certificate Expiring ({cert.number})",
                "detail": f"Certificate {cert.number} for supplier {cert.supplier.name} expires on {cert.expires_at.isoformat()}.",
            },
            ref_type="certification",
            ref_id=cert.id,
        )
        cert.expiry_alert_sent = True
        cert.save(update_fields=["expiry_alert_sent", "updated_at"])
        count += 1
    return count
