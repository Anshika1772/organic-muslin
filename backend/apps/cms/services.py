"""
Notification & Settings services (PRD Sections 14, 34.14, 41).
WhatsApp strictly requires opt-in consent. All messages logged to notifications table.
"""
from django.conf import settings
from django.utils import timezone
from apps.cms.models import Notification, Setting
from apps.core.adapters.notifications import send_email_via_adapter, send_whatsapp_via_adapter


TEMPLATES = {
    "verify_email": (
        "Confirm your email — {brand}",
        "Hello {name},\n\nPlease confirm your email address using this single-use link (valid 24 hours):\n{link}\n\nIf you did not create this account, you can safely ignore this message.",
    ),
    "welcome": (
        "Welcome to {brand}",
        "Hello {name},\n\nThank you for verifying your email with {brand} — {tagline}\nExplore our organic muslin essentials and care guides at {store_url}.",
    ),
    "password_reset": (
        "Reset your password — {brand}",
        "Hello,\n\nUse this single-use link to reset your password (valid 30 minutes):\n{link}\n\nIf you did not request a password reset, ignore this message.",
    ),
    "order_confirmed": (
        "Order {number} confirmed — {brand}",
        "Thank you for your order {number}.\nTotal: {total}\nTrack your order: {track_url}\n\nThis is a sandbox notification for development.",
    ),
    "payment_failed": (
        "Payment failed for order {number} — {brand}",
        "Your payment for order {number} did not go through. Your cart and items are saved for {reservation_minutes} minutes so you can retry: {retry_url}",
    ),
    "order_shipped": (
        "Your order {number} has shipped — {brand}",
        "Order {number} has been dispatched via {carrier}.\nTracking number: {tracking_no}\nTrack: {track_url}",
    ),
    "order_delivered": (
        "Delivered: order {number} — {brand}",
        "Your order {number} has been delivered. Return window is {return_window} days from delivery.",
    ),
    "order_cancelled": (
        "Order {number} cancelled — {brand}",
        "Your order {number} has been cancelled. Reason: {reason}. If paid, a refund has been initiated to your original payment method.",
    ),
    "return_received": (
        "We received your return request {return_number}",
        "We received return request {return_number} for order {order_number}. Our team will review it within 2 business days.",
    ),
    "return_decision": (
        "Update on return {return_number}",
        "Your return request {return_number} status is now: {status}. Note: {note}",
    ),
    "refund_completed": (
        "Your refund for {number} — {brand}",
        "Your refund of {amount} for order {number} has been processed to your original payment method (typically 5–10 business days).",
    ),
    "admin_alert": (
        "Action needed: {alert_type}",
        "{detail}\nAdmin URL: {admin_url}",
    ),
}


def get_setting(key: str, default=None):
    obj = Setting.objects.filter(key=key).first()
    return obj.value if obj else default


def dispatch_email_notification(template: str, recipient: str, context: dict, ref_type: str = None, ref_id=None) -> Notification:
    subj_tpl, body_tpl = TEMPLATES.get(template, ("Notification — {brand}", "{message}"))
    ctx = {
        "brand": settings.BRAND_NAME,
        "tagline": getattr(settings, "BRAND_TAGLINE", "Little Moments, Wrapped in Love."),
        "store_url": settings.FRONTEND_STOREFRONT_URL,
        "admin_url": settings.FRONTEND_ADMIN_URL,
        **context,
    }
    subject = subj_tpl.format(**{k: ctx.get(k, "") for k in _extract_keys(subj_tpl)})
    body = body_tpl.format(**{k: ctx.get(k, "") for k in _extract_keys(body_tpl)})

    notif = Notification.objects.create(
        channel="email",
        template=template,
        recipient=recipient,
        subject=subject,
        body=body,
        ref_type=ref_type,
        ref_id=ref_id,
        status="queued",
    )
    try:
        res = send_email_via_adapter(recipient, subject, body)
        notif.status = res.status
        notif.provider_ref = res.provider_ref
        notif.sent_at = timezone.now()
    except Exception as exc:
        notif.status = "failed"
        notif.body = f"{body}\n\n[DELIVERY_ERROR]: {exc}"
    notif.save(update_fields=["status", "provider_ref", "sent_at", "body", "updated_at"])
    return notif


def dispatch_whatsapp_notification(
    template: str,
    phone_e164: str,
    variables: dict,
    has_opt_in: bool,
    ref_type: str = None,
    ref_id=None,
) -> Notification | None:
    if not has_opt_in or not phone_e164:
        return None
    notif = Notification.objects.create(
        channel="whatsapp",
        template=template,
        recipient=phone_e164,
        subject=f"WhatsApp: {template}",
        body=str(variables),
        ref_type=ref_type,
        ref_id=ref_id,
        status="queued",
    )
    res = send_whatsapp_via_adapter(phone_e164, template, variables, has_opt_in=True)
    notif.status = res.status
    notif.provider_ref = res.provider_ref
    if res.status == "sent":
        notif.sent_at = timezone.now()
    notif.save(update_fields=["status", "provider_ref", "sent_at", "updated_at"])
    return notif


def _extract_keys(tpl: str) -> list[str]:
    import string
    return [fname for _, fname, _, _ in string.Formatter().parse(tpl) if fname]
