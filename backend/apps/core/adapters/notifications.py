"""
Email & WhatsApp Provider Adapters.
PRD Sections 14, 23, 41: Providers TBD. WhatsApp strictly requires opt-in consent.
"""
from dataclasses import dataclass
import json
import logging
import urllib.error
import urllib.request
import uuid
from django.conf import settings

logger = logging.getLogger(__name__)


@dataclass
class DeliveryResult:
    status: str  # "sent" | "failed"
    provider_ref: str
    detail: str = ""


def _send_via_resend(recipient: str, subject: str, body_text: str, body_html: str = "") -> DeliveryResult:
    api_key = (getattr(settings, "RESEND_API_KEY", "") or "").strip()
    from_addr = (getattr(settings, "EMAIL_FROM_ADDRESS", "") or "").strip()
    if not api_key or not from_addr:
        raise RuntimeError("RESEND_API_KEY and EMAIL_FROM_ADDRESS must be configured for EMAIL_PROVIDER=resend.")

    payload = {
        "from": from_addr,
        "to": [recipient],
        "subject": subject,
        "text": body_text,
    }
    if body_html:
        payload["html"] = body_html

    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "MriduSut-API/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8") or "{}")
            return DeliveryResult(
                status="sent",
                provider_ref=str(data.get("id") or ""),
                detail="resend_sent",
            )
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="ignore")[:300]
        raise RuntimeError(f"Resend API error HTTP {exc.code}: {err_body}") from exc


def send_email_via_adapter(recipient: str, subject: str, body_text: str, body_html: str = "") -> DeliveryResult:
    provider = getattr(settings, "EMAIL_PROVIDER", "console").lower()
    ref = f"email_{provider}_{uuid.uuid4().hex[:16]}"
    if provider == "console":
        logger.info("[SANDBOX EMAIL] to=%s subject=%r ref=%s\n%s", recipient, subject, ref, body_text[:400])
        return DeliveryResult(status="sent", provider_ref=ref, detail="logged_to_console")
    if provider == "resend":
        return _send_via_resend(recipient, subject, body_text, body_html=body_html)
    raise NotImplementedError(
        f"Email provider '{provider}' is not configured yet (PRD Section 23 TBD). "
        "Use EMAIL_PROVIDER=resend or console for local development."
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
