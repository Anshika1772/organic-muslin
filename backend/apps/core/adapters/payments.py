"""
Payment Provider Adapter Interface, Sandbox Adapter (local dev only), and Razorpay Adapter.
NEVER stores raw card numbers. Uses Razorpay Checkout + server-side HMAC verification.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
import hashlib
import hmac
import uuid
from django.conf import settings


@dataclass
class PaymentIntentResult:
    provider: str
    provider_ref: str  # Razorpay order_id (order_xxx) or sandbox ref
    client_secret: str
    redirect_url: str
    mode: str  # "sandbox" | "test" | "live"
    key_id: str = ""  # Public checkout key only (NEVER expose secrets)


@dataclass
class RefundResult:
    provider: str
    provider_ref: str
    status: str  # "processing" | "completed" | "failed"
    raw: dict


class PaymentProviderAdapter(ABC):
    @abstractmethod
    def create_intent(self, order_number: str, amount_minor: int, currency: str, return_url: str = "") -> PaymentIntentResult:
        raise NotImplementedError

    @abstractmethod
    def create_refund(self, payment_id: str, amount_minor: int, currency: str, reason: str) -> RefundResult:
        raise NotImplementedError


class SandboxPaymentAdapter(PaymentProviderAdapter):
    """Clearly labelled SANDBOX implementation for LOCAL DEVELOPMENT ONLY."""

    def create_intent(self, order_number: str, amount_minor: int, currency: str, return_url: str = "") -> PaymentIntentResult:
        ref = f"pay_sandbox_{uuid.uuid4().hex[:18]}"
        secret = f"cs_sandbox_{uuid.uuid4().hex[:24]}"
        return PaymentIntentResult(
            provider="sandbox",
            provider_ref=ref,
            client_secret=secret,
            redirect_url=return_url or f"/order/confirmation/{order_number}",
            mode="sandbox",
        )

    def create_refund(self, payment_id: str, amount_minor: int, currency: str, reason: str) -> RefundResult:
        ref = f"ref_sandbox_{uuid.uuid4().hex[:18]}"
        return RefundResult(
            provider="sandbox",
            provider_ref=ref,
            status="completed",
            raw={
                "sandbox": True,
                "original_payment_ref": payment_id,
                "amount_minor": amount_minor,
                "currency": currency,
                "reason": reason,
            },
        )


def verify_razorpay_checkout_signature(order_id: str, payment_id: str, signature: str, secret: str) -> bool:
    """Constant-time HMAC-SHA256 verification of Razorpay Checkout return signature."""
    if not order_id or not payment_id or not signature or not secret:
        return False
    expected = hmac.new(
        secret.encode("utf-8"),
        f"{order_id}|{payment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature.strip())


def verify_razorpay_webhook_signature(raw_body: bytes, signature: str, secret: str) -> bool:
    """Constant-time HMAC-SHA256 verification over Razorpay raw webhook body."""
    if not raw_body or not signature or not secret:
        return False
    expected = hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature.strip())


class RazorpayPaymentAdapter(PaymentProviderAdapter):
    """Production & Test-Mode Razorpay adapter using official server-side Orders & Refunds API."""

    def __init__(self, key_id: str = "", key_secret: str = ""):
        self.key_id = key_id or getattr(settings, "RAZORPAY_KEY_ID", "")
        self.key_secret = key_secret or getattr(settings, "RAZORPAY_KEY_SECRET", "")
        if not self.key_id or not self.key_secret:
            raise RuntimeError("RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET must be configured.")
        import razorpay

        self.client = razorpay.Client(auth=(self.key_id, self.key_secret))

    def create_intent(self, order_number: str, amount_minor: int, currency: str, return_url: str = "") -> PaymentIntentResult:
        rzp_order = self.client.order.create(
            {
                "amount": int(amount_minor),
                "currency": currency.upper(),
                "receipt": order_number[:40],
                "notes": {"order_number": order_number},
            }
        )
        order_id = rzp_order["id"]
        mode = "test" if self.key_id.startswith("rzp_test_") else "live"
        return PaymentIntentResult(
            provider="razorpay",
            provider_ref=order_id,
            client_secret="",
            redirect_url=return_url or f"/order/confirmation/{order_number}",
            mode=mode,
            key_id=self.key_id,
        )

    def create_refund(self, payment_id: str, amount_minor: int, currency: str, reason: str) -> RefundResult:
        if not payment_id or not payment_id.startswith("pay_"):
            raise ValueError("A valid Razorpay payment ID (pay_...) is required to issue a refund.")
        res = self.client.payment.refund(
            payment_id,
            {
                "amount": int(amount_minor),
                "notes": {"reason": (reason or "")[:200]},
            },
        )
        raw_status = (res.get("status") or "pending").lower()
        mapped_status = "completed" if raw_status == "processed" else ("failed" if raw_status == "failed" else "processing")
        return RefundResult(
            provider="razorpay",
            provider_ref=res.get("id", ""),
            status=mapped_status,
            raw=res,
        )


def get_payment_provider() -> PaymentProviderAdapter:
    provider = getattr(settings, "PAYMENT_PROVIDER", "sandbox").lower()
    if provider == "sandbox":
        return SandboxPaymentAdapter()
    if provider == "razorpay":
        return RazorpayPaymentAdapter()
    raise NotImplementedError(
        f"Payment provider '{provider}' is not supported. Use 'razorpay' or 'sandbox' (local dev only)."
    )
