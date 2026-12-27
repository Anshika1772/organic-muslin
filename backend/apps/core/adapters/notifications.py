"""
Email & WhatsApp Provider Adapters.
PRD Sections 14, 23, 41: Providers TBD. WhatsApp strictly requires opt-in consent.
"""
from dataclasses import dataclass
import logging
import uuid
from django.conf import settings

logger = logging.getLogger(__name__)


@dataclass
class DeliveryResult:
    status: str  # "sent" | "failed"
    provider_ref: str
    detail: str = ""


def send_email_via_adapter(recipient: str, subject: str, body_text: str, body_html: str = "") -> DeliveryResult:
    provider = getattr(settings, "EMAIL_PROVIDER", "console").lower()
    ref = f"email_{provider}_{uuid.uuid4().hex[:16]}"
    if provider == "console":
        logger.info("[SANDBOX EMAIL] to=%s subject=%r ref=%s\n%s", recipient, subject, ref, body_text[:400])
        return DeliveryResult(status="sent", provider_ref=ref, detail="logged_to_console")
    raise NotImplementedError(
        f"Email provider '{provider}' is not configured yet (PRD Section 23 TBD). "
        "Set EMAIL_PROVIDER=console for local development."
    )


def send_whatsapp_via_adapter(phone_e164: str, template_key: str, variables: dict, has_opt_in: bool) -> DeliveryResult:
    """FR-NTF-02: WhatsApp messages MUST ONLY be sent when explicit opt-in consent is recorded."""
    if not has_opt_in:
        logger.warning("[WHATSAPP BLOCKED] No opt-in consent for template=%s", template_key)
        return DeliveryResult(status="failed", provider_ref="", detail="missing_opt_in_consent")
    provider = getattr(settings, "WHATSAPP_PROVIDER", "sandbox").lower()
    ref = f"wa_{provider}_{uuid.uuid4().hex[:16]}"
    if provider == "sandbox":
        logger.info("[SANDBOX WHATSAPP] to=%s template=%s ref=%s vars=%s", phone_e164, template_key, ref, variables)
        return DeliveryResult(status="sent", provider_ref=ref, detail="sandbox_logged")
    raise NotImplementedError(f"WhatsApp provider '{provider}' is not configured yet (PRD Section 23 TBD).")
