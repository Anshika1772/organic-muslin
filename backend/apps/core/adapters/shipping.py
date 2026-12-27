"""
Shipping Provider Adapter Interface & Sandbox Implementation.
PRD Section 23: Carrier/aggregator TBD (Shiprocket, Delhivery, DHL, FedEx).
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
import uuid
from django.conf import settings


@dataclass
class ShipmentLabelResult:
    carrier: str
    service: str
    tracking_no: str
    label_url: str
    tracking_url: str
    mode: str


class ShippingProviderAdapter(ABC):
    @abstractmethod
    def create_shipment(self, order_number: str, destination: dict, weight_g: int, carrier: str = "sandbox_express") -> ShipmentLabelResult:
        raise NotImplementedError


class SandboxShippingAdapter(ShippingProviderAdapter):
    def create_shipment(self, order_number: str, destination: dict, weight_g: int, carrier: str = "sandbox_express") -> ShipmentLabelResult:
        token = uuid.uuid4().hex[:10].upper()
        tracking_no = f"OMDTRK{token}"
        return ShipmentLabelResult(
            carrier=carrier or "Sandbox Express",
            service="Standard (Sandbox)",
            tracking_no=tracking_no,
            label_url=f"/api/v1/orders/{order_number}/packing-slip/",
            tracking_url=f"{settings.FRONTEND_STOREFRONT_URL}/track/{order_number}",
            mode="sandbox",
        )


def get_shipping_provider() -> ShippingProviderAdapter:
    provider = getattr(settings, "SHIPPING_PROVIDER", "sandbox").lower()
    if provider == "sandbox":
        return SandboxShippingAdapter()
    raise NotImplementedError(
        f"Shipping provider '{provider}' is not configured yet (PRD Section 23 TBD). "
        "Set SHIPPING_PROVIDER=sandbox for development/testing."
    )
