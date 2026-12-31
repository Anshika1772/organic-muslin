"""
Shipping Provider Adapter Interface & Sandbox Implementation.
PRD Section 23: Carrier/aggregator TBD (Shiprocket, Delhivery, DHL, FedEx).
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
import urllib.error
import urllib.request
import uuid
from django.conf import settings

logger = logging.getLogger(__name__)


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


class ShiprocketShippingAdapter(ShippingProviderAdapter):
    """
    Shiprocket adapter with strict dry-run default.
    Will NOT book real shipments unless SHIPROCKET_LIVE_BOOKING_ENABLED=true explicitly.
    """

    BASE_URL = "https://apiv2.shiprocket.in/v1/external"

    def __init__(self):
        self.email = (getattr(settings, "SHIPROCKET_EMAIL", "") or "").strip()
        self.password = getattr(settings, "SHIPROCKET_PASSWORD", "") or ""
        self.api_token = (getattr(settings, "SHIPROCKET_API_TOKEN", "") or "").strip()
        self.pickup_location = (getattr(settings, "SHIPROCKET_PICKUP_LOCATION", "") or "Primary").strip()
        self.live_booking = bool(getattr(settings, "SHIPROCKET_LIVE_BOOKING_ENABLED", False))
        if not self.api_token and (not self.email or not self.password):
            raise RuntimeError(
                "SHIPROCKET_API_TOKEN or SHIPROCKET_EMAIL + SHIPROCKET_PASSWORD must be configured."
            )

    def _request_json(self, path: str, payload: dict, token: str = "") -> dict:
        headers = {"Content-Type": "application/json", "User-Agent": "MriduSut-API/1.0"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(
            f"{self.BASE_URL}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")[:300]
            raise RuntimeError(f"Shiprocket API error HTTP {exc.code}: {err_body}") from exc

    def _get_token(self) -> str:
        if self.api_token:
            return self.api_token
        data = self._request_json("/auth/login", {"email": self.email, "password": self.password})
        tok = str(data.get("token") or "")
        if not tok:
            raise RuntimeError("Shiprocket authentication returned no token.")
        return tok

    def create_shipment(self, order_number: str, destination: dict, weight_g: int, carrier: str = "shiprocket") -> ShipmentLabelResult:
        if not self.live_booking:
            dry_ref = f"SRDRY-{uuid.uuid4().hex[:10].upper()}"
            logger.info(
                "[SHIPROCKET DRY-RUN] Real booking disabled (SHIPROCKET_LIVE_BOOKING_ENABLED=false) for order=%s ref=%s weight_g=%s",
                order_number,
                dry_ref,
                weight_g,
            )
            return ShipmentLabelResult(
                carrier=carrier or "Shiprocket (Dry Run)",
                service="Dry Run — No Real Shipment Booked",
                tracking_no=dry_ref,
                label_url=f"/api/v1/orders/{order_number}/packing-slip/",
                tracking_url=f"{settings.FRONTEND_STOREFRONT_URL}/track/{order_number}",
                mode="shiprocket_dry_run",
            )

        token = self._get_token()
        weight_kg = round(max(50, int(weight_g or 250)) / 1000.0, 3)
        full_name = (destination.get("recipient_name") or "Customer").strip()
        name_parts = full_name.split(" ", 1)
        payload = {
            "order_id": order_number,
            "order_date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
            "pickup_location": self.pickup_location,
            "billing_customer_name": name_parts[0],
            "billing_last_name": name_parts[1] if len(name_parts) > 1 else "",
            "billing_address": destination.get("line1", ""),
            "billing_address_2": destination.get("line2", ""),
            "billing_city": destination.get("city", ""),
            "billing_pincode": destination.get("postal_code", ""),
            "billing_state": destination.get("region", ""),
            "billing_country": destination.get("country", "India"),
            "billing_email": destination.get("email", ""),
            "billing_phone": destination.get("phone", ""),
            "shipping_is_billing": True,
            "order_items": [
                {
                    "name": f"Order {order_number}",
                    "sku": order_number,
                    "units": 1,
                    "selling_price": float(destination.get("order_total", 0) or 0),
                }
            ],
            "payment_method": "Prepaid",
            "sub_total": float(destination.get("order_total", 0) or 0),
            "length": 20,
            "breadth": 15,
            "height": 5,
            "weight": weight_kg,
        }
        res = self._request_json("/orders/create/adhoc", payload, token=token)
        sr_order_id = str(res.get("order_id") or "")
        awb = str(res.get("awb_code") or res.get("shipment_id") or sr_order_id or f"SR-{uuid.uuid4().hex[:8].upper()}")
        return ShipmentLabelResult(
            carrier=str(res.get("courier_name") or "Shiprocket"),
            service="Shiprocket Adhoc",
            tracking_no=awb,
            label_url=f"/api/v1/orders/{order_number}/packing-slip/",
            tracking_url=f"https://shiprocket.co/tracking/{awb}",
            mode="shiprocket_live",
        )


def get_shipping_provider() -> ShippingProviderAdapter:
    provider = getattr(settings, "SHIPPING_PROVIDER", "sandbox").lower()
    if provider == "sandbox":
        return SandboxShippingAdapter()
    if provider == "shiprocket":
        return ShiprocketShippingAdapter()
    raise NotImplementedError(
        f"Shipping provider '{provider}' is not configured yet (PRD Section 23 TBD). "
        "Use SHIPPING_PROVIDER=shiprocket or sandbox for development/testing."
    )
