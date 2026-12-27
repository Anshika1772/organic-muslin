"""
Payment Provider Adapter Interface & Sandbox Implementation.
PRD Section 23: Payment provider is NOT YET SELECTED (Razorpay, Stripe, PayPal, Adyen TBD).
NEVER stores raw card numbers. Uses hosted/tokenised flow in production.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
import uuid
from django.conf import settings


@dataclass
class PaymentIntentResult:
    provider: str
    provider_ref: str
    client_secret: str
    redirect_url: str
    mode: str  # "sandbox" | "live"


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
    def create_refund(self, payment_provider_ref: str, amount_minor: int, currency: str, reason: str) -> RefundResult:
        raise NotImplementedError


class SandboxPaymentAdapter(PaymentProviderAdapter):
    """Clearly labelled SANDBOX implementation for testing until a live provider is selected."""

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

    def create_refund(self, payment_provider_ref: str, amount_minor: int, currency: str, reason: str) -> RefundResult:
        ref = f"ref_sandbox_{uuid.uuid4().hex[:18]}"
        return RefundResult(
            provider="sandbox",
            provider_ref=ref,
            status="completed",
            raw={
                "sandbox": True,
                "original_payment_ref": payment_provider_ref,
                "amount_minor": amount_minor,
                "currency": currency,
                "reason": reason,
            },
        )


def get_payment_provider() -> PaymentProviderAdapter:
    provider = getattr(settings, "PAYMENT_PROVIDER", "sandbox").lower()
    if provider == "sandbox":
        return SandboxPaymentAdapter()
    raise NotImplementedError(
        f"Payment provider '{provider}' is not configured with live credentials yet (PRD Section 23 TBD). "
        "Set PAYMENT_PROVIDER=sandbox for development/testing."
    )
