"""
Commerce business logic services implementing PRD Business Rules:
BR-P01..P10 (Pricing, Discounts, Tax, Shipping)
BR-S01..S10 (Cart, Stock Reservation, Bundles)
BR-O01..O09 (Order numbering, State machine, Cancellation, Shipments)
BR-R01..R10 (Returns, Inspection, Refund allocation & balance guard)
"""
from datetime import timedelta
import hashlib
import hmac
import json
import uuid
from django.conf import settings
from django.core import signing
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.audit.services import log_audit_event
from apps.catalog.models import ProductVariant, VariantPrice
from apps.cms.services import dispatch_email_notification, dispatch_whatsapp_notification
from apps.commerce.models import (
    Cart,
    CartItem,
    CheckoutQuote,
    Coupon,
    CouponRedemption,
    Country,
    Order,
    OrderEvent,
    OrderItem,
    OrderSequence,
    Payment,
    PaymentEvent,
    Refund,
    ReturnItem,
    ReturnRequest,
    Shipment,
    ShipmentItem,
    ShippingRate,
)
from apps.core.adapters.payments import get_payment_provider
from apps.core.adapters.shipping import get_shipping_provider
from apps.core.exceptions import PRDAPIException
from apps.core.money import (
    allocate_discount_proportionally,
    calculate_exclusive_tax_minor,
    extract_inclusive_tax_minor,
    format_minor,
    percent_of_minor,
)
from apps.core.validators import normalize_phone, sanitize_plain_text, validate_customer_email, validate_postal_code
from apps.inventory.services import (
    commit_reserved_stock_to_sale,
    get_variant_available_qty,
    release_reserved_stock,
    reserve_stock_for_items,
    restock_sold_stock,
)

# ---------- Order State Machine (BR-O02) ----------
ALLOWED_ORDER_TRANSITIONS = {
    "pending_payment": {"paid", "payment_failed", "cancelled"},
    "payment_failed": {"paid", "cancelled", "pending_payment"},
    "paid": {"processing", "cancelled"},
    "processing": {"packed", "cancelled"},
    "packed": {"shipped"},
    "shipped": {"delivered", "delivery_failed"},
    "delivery_failed": {"delivered", "returned_to_origin"},
    "delivered": {"completed", "return_requested"},
    "return_requested": {"completed"},
    "returned_to_origin": {"cancelled"},
    "completed": set(),
    "cancelled": set(),
}

ALLOWED_RETURN_TRANSITIONS = {
    "requested": {"approved", "rejected"},
    "approved": {"received"},
    "received": {"inspected"},
    "inspected": {"completed"},
    "rejected": set(),
    "completed": set(),
}


def generate_order_number() -> str:
    """BR-O01: OMD-YYMM-NNNNNN sequential per month, never reused."""
    now = timezone.now()
    yymm = now.strftime("%y%m")
    seq, _ = OrderSequence.objects.select_for_update().get_or_create(yymm=yymm, defaults={"last_number": 0})
    seq.last_number += 1
    seq.save(update_fields=["last_number"])
    return f"OMD-{yymm}-{seq.last_number:06d}"


def generate_return_number() -> str:
    return f"RET-{timezone.now().strftime('%y%m')}-{uuid.uuid4().hex[:6].upper()}"


# ---------- Pricing Helpers ----------

def get_variant_price_for_country(variant: ProductVariant, country_code: str = "IN") -> tuple[int, str, bool]:
    vp = VariantPrice.objects.filter(variant=variant, country=country_code.upper()).first()
    if vp:
        return vp.price_minor, vp.currency, vp.tax_inclusive
    country = Country.objects.filter(code=country_code.upper()).first()
    tax_inclusive = (country.tax_mode == "inclusive") if country else True
    return variant.price_minor, variant.currency, tax_inclusive


# ---------- Cart Services ----------

def get_or_create_cart(request, country_code: str = "IN") -> tuple[Cart, str | None]:
    customer = getattr(request, "customer", None)
    now = timezone.now()
    expires = now + timedelta(days=settings.CART_EXPIRY_DAYS)
    cookie_key = request.COOKIES.get(settings.CART_COOKIE_NAME) or request.META.get("HTTP_X_CART_KEY")

    if customer:
        cart = Cart.objects.filter(customer=customer, status="active").order_by("-updated_at").first()
        if not cart:
            cart = Cart.objects.create(customer=customer, status="active", country=country_code, expires_at=expires)
        return cart, None

    if cookie_key:
        cart = Cart.objects.filter(session_key=cookie_key, status="active", expires_at__gt=now).first()
        if cart:
            return cart, cookie_key

    new_key = uuid.uuid4().hex
    cart = Cart.objects.create(session_key=new_key, status="active", country=country_code, expires_at=expires)
    return cart, new_key


def merge_guest_cart_into_customer(guest_key: str | None, customer):
    """UAT-15: Merge guest cart into customer cart on login, capping quantities by available stock."""
    if not guest_key:
        return
    guest_cart = Cart.objects.filter(session_key=guest_key, status="active").first()
    if not guest_cart:
        return
    now = timezone.now()
    cust_cart, _ = Cart.objects.get_or_create(
        customer=customer,
        status="active",
        defaults={"country": guest_cart.country, "expires_at": now + timedelta(days=settings.CART_EXPIRY_DAYS)},
    )
    if guest_cart.id == cust_cart.id:
        return
    for gi in guest_cart.items.select_related("variant", "variant__product"):
        avail = get_variant_available_qty(gi.variant)
        if avail <= 0:
            continue
        existing = CartItem.objects.filter(cart=cust_cart, variant=gi.variant).first()
        if existing:
            new_qty = min(existing.quantity + gi.quantity, avail, settings.DEFAULT_MAX_CART_QTY)
            existing.quantity = max(1, new_qty)
            existing.save(update_fields=["quantity", "updated_at"])
        else:
            new_qty = min(gi.quantity, avail, settings.DEFAULT_MAX_CART_QTY)
            CartItem.objects.create(cart=cust_cart, variant=gi.variant, quantity=max(1, new_qty))
    if guest_cart.coupon and not cust_cart.coupon:
        cust_cart.coupon = guest_cart.coupon
        cust_cart.save(update_fields=["coupon", "updated_at"])
    guest_cart.status = "converted"
    guest_cart.save(update_fields=["status", "updated_at"])


def validate_coupon(code: str, subtotal_minor: int, customer=None, email: str = "", country_code: str = "IN") -> tuple[Coupon, int, bool]:
    """
    Validate coupon rules (FR-CART-04, BR-P06, BR-P07, UAT-07..09).
    Returns: (coupon, discount_minor, free_shipping_flag)
    """
    clean_code = (code or "").strip().upper()
    if not clean_code:
        raise PRDAPIException("COUPON_INVALID", "This code is invalid or has expired.", 422)

    coupon = Coupon.objects.filter(code__iexact=clean_code).first()
    now = timezone.now()
    if not coupon or coupon.status != "active" or coupon.starts_at > now or coupon.ends_at < now:
        raise PRDAPIException("COUPON_INVALID", "This code is invalid or has expired.", 422)

    if coupon.max_uses is not None and coupon.times_used >= coupon.max_uses:
        raise PRDAPIException("COUPON_INVALID", "This code is invalid or has expired.", 422)

    if coupon.per_customer_limit is not None:
        used_count = 0
        if customer:
            used_count = CouponRedemption.objects.filter(coupon=coupon, customer=customer).count()
        elif email:
            used_count = CouponRedemption.objects.filter(coupon=coupon, email__iexact=email).count()
        if used_count >= coupon.per_customer_limit:
            raise PRDAPIException(
                "COUPON_INVALID",
                "This code cannot be used again on your account.",
                422,
                details={"reason": "per_customer_limit_reached"},
            )

    if coupon.min_cart_minor and subtotal_minor < coupon.min_cart_minor:
        raise PRDAPIException(
            "COUPON_INVALID",
            f"Minimum cart value of {format_minor(coupon.min_cart_minor)} required for this code.",
            422,
            details={"reason": "min_cart_not_met", "min_cart_minor": coupon.min_cart_minor},
        )

    elig = coupon.eligibility or {}
    allowed_countries = elig.get("countries")
    if allowed_countries and country_code.upper() not in [c.upper() for c in allowed_countries]:
        raise PRDAPIException("COUPON_INVALID", "This code cannot be used with the items in your cart.", 422)

    free_shipping = False
    discount_minor = 0
    if coupon.type == "percent":
        discount_minor = percent_of_minor(subtotal_minor, coupon.value)
    elif coupon.type == "fixed":
        discount_minor = min(coupon.value, subtotal_minor)
    elif coupon.type == "free_shipping":
        free_shipping = True

    return coupon, discount_minor, free_shipping


def serialize_cart_state(cart: Cart, country_code: str | None = None) -> dict:
    """Re-validates prices and stock on every cart read (PRD 30.5, BR-P05)."""
    cc = (country_code or cart.country or "IN").upper()
    country = Country.objects.filter(code=cc).first()
    currency = country.currency if country else settings.BASE_CURRENCY

    items_data = []
    warnings = []
    subtotal_minor = 0
    total_weight_g = 0

    for ci in cart.items.select_related("variant", "variant__product", "variant__product__category").prefetch_related("variant__product__images"):
        variant = ci.variant
        product = variant.product
        price_minor, var_currency, _ = get_variant_price_for_country(variant, cc)
        currency = var_currency
        available = get_variant_available_qty(variant)
        is_sellable = product.status == "published" and variant.status == "active" and available > 0

        if not is_sellable:
            warnings.append(f"Sorry, {product.name} ({variant.size}) is no longer available.")
        elif ci.quantity > available:
            warnings.append(f"Only {available} left of {product.name} ({variant.size}).")

        line_total = price_minor * ci.quantity if is_sellable else 0
        if is_sellable:
            subtotal_minor += line_total
            total_weight_g += variant.weight_g * ci.quantity

        img = product.images.first()
        items_data.append(
            {
                "id": str(ci.id),
                "variant_id": str(variant.id),
                "product_id": str(product.id),
                "slug": product.slug,
                "name": product.name,
                "sku": variant.sku,
                "size": variant.size,
                "colour": variant.colour,
                "image": img.url if img else "",
                "image_alt": img.alt_text if img else product.name,
                "unit_price_minor": price_minor,
                "compare_at_minor": variant.compare_at_minor,
                "quantity": ci.quantity,
                "line_total_minor": line_total,
                "available_qty": available,
                "available": is_sellable,
            }
        )

    discount_minor = 0
    free_shipping = False
    coupon_info = None
    if cart.coupon and subtotal_minor > 0:
        try:
            coupon, discount_minor, free_shipping = validate_coupon(cart.coupon.code, subtotal_minor, cart.customer, country_code=cc)
            coupon_info = {
                "code": coupon.code,
                "type": coupon.type,
                "value": coupon.value,
                "discount_minor": discount_minor,
                "free_shipping": free_shipping,
            }
        except PRDAPIException as exc:
            warnings.append(exc.error_message)
            cart.coupon = None
            cart.save(update_fields=["coupon", "updated_at"])

    return {
        "id": str(cart.id),
        "country": cc,
        "currency": currency,
        "items": items_data,
        "item_count": sum(i["quantity"] for i in items_data if i["available"]),
        "total_weight_g": total_weight_g,
        "subtotal_minor": subtotal_minor,
        "discount_minor": discount_minor,
        "free_shipping_by_coupon": free_shipping,
        "coupon": coupon_info,
        "estimated_total_minor": max(0, subtotal_minor - discount_minor),
        "free_shipping_threshold_minor": country.free_shipping_threshold_minor if country else settings.DEFAULT_FREE_SHIPPING_THRESHOLD_MINOR,
        "warnings": warnings,
    }


def set_cart_item(cart: Cart, variant_id: str, quantity: int) -> dict:
    """PRD 36.6: Add/update/remove cart line. Enforces stock & qty 0..10."""
    try:
        qty = int(quantity)
    except (TypeError, ValueError):
        raise PRDAPIException("VALIDATION_ERROR", "Quantity must be an integer.", 400, {"quantity": "Invalid quantity."})

    if qty < 0 or qty > settings.DEFAULT_MAX_CART_QTY:
        raise PRDAPIException(
            "VALIDATION_ERROR",
            f"Quantity must be between 0 and {settings.DEFAULT_MAX_CART_QTY}.",
            400,
            {"quantity": f"Max {settings.DEFAULT_MAX_CART_QTY} per line."},
        )

    variant = ProductVariant.objects.select_related("product").filter(id=variant_id).first()
    if not variant or variant.product.status != "published" or variant.status != "active":
        raise PRDAPIException("NOT_FOUND", "Product variant not found.", 404)

    if qty == 0:
        CartItem.objects.filter(cart=cart, variant=variant).delete()
        return serialize_cart_state(cart)

    existing = CartItem.objects.filter(cart=cart, variant=variant).first()
    if not existing and cart.items.count() >= settings.DEFAULT_MAX_CART_LINES:
        raise PRDAPIException("VALIDATION_ERROR", f"Maximum {settings.DEFAULT_MAX_CART_LINES} items allowed in cart.", 400)

    available = get_variant_available_qty(variant)
    if qty > available:
        raise PRDAPIException(
            "STOCK_UNAVAILABLE",
            f"Only {available} available." if available > 0 else "One item is no longer available.",
            409,
            fields={"variant_id": str(variant.id), "available": available},
        )

    if existing:
        existing.quantity = qty
        existing.save(update_fields=["quantity", "updated_at"])
    else:
        CartItem.objects.create(cart=cart, variant=variant, quantity=qty)

    return serialize_cart_state(cart)


# ---------- Checkout Quote & Order Creation ----------

TEST_ACCESS_SIGNING_SALT = "mridu-sut-test-access-v1"


def _derive_test_access_signing_key(configured_key: str) -> str:
    return hashlib.sha256(configured_key.encode("utf-8")).hexdigest()


def sign_test_access_cookie(configured_key: str) -> str:
    """Sign a short-lived test-access cookie bound to the current TEST_CHECKOUT_ACCESS_KEY."""
    signer = signing.TimestampSigner(
        key=_derive_test_access_signing_key(configured_key),
        salt=TEST_ACCESS_SIGNING_SALT,
    )
    return signer.sign("granted")


def verify_test_access_cookie(cookie_val: str | None, configured_key: str | None = None, max_age: int | None = None) -> bool:
    """Verify signature, TTL, and binding to the current TEST_CHECKOUT_ACCESS_KEY (rotation invalidates old cookies)."""
    key = (configured_key if configured_key is not None else getattr(settings, "TEST_CHECKOUT_ACCESS_KEY", "")).strip()
    raw = (cookie_val or "").strip()
    if not key or not raw:
        return False
    ttl = int(max_age if max_age is not None else getattr(settings, "TEST_ACCESS_COOKIE_TTL_SECONDS", 7200))
    signer = signing.TimestampSigner(
        key=_derive_test_access_signing_key(key),
        salt=TEST_ACCESS_SIGNING_SALT,
    )
    try:
        unsigned = signer.unsign(raw, max_age=ttl)
    except (signing.SignatureExpired, signing.BadSignature):
        return False
    return hmac.compare_digest(unsigned, "granted")


def ensure_checkout_enabled(
    test_checkout_key: str | None = None,
    test_access_cookie: str | None = None,
) -> None:
    """
    Enforce backend checkout gates:
    1. Production + sandbox provider -> 503 CHECKOUT_UNAVAILABLE (preview mode).
    2. STORE_MODE=test_closed (or missing/invalid in production) -> fail-closed 503 CHECKOUT_CLOSED
       unless caller presents a valid X-Test-Checkout-Key header OR valid signed omd_test_access cookie.
    """
    is_prod = bool(getattr(settings, "IS_PRODUCTION", False)) or (
        str(getattr(settings, "DJANGO_ENV", "development")).lower() == "production"
    )
    provider = str(getattr(settings, "PAYMENT_PROVIDER", "sandbox")).lower()
    if is_prod and provider == "sandbox":
        raise PRDAPIException(
            "CHECKOUT_UNAVAILABLE",
            "Transactional checkout is unavailable in preview mode.",
            503,
        )

    raw_mode = str(getattr(settings, "STORE_MODE", "") or "").strip().lower()
    if raw_mode in ("open", "test_closed"):
        store_mode = raw_mode
    else:
        store_mode = "test_closed" if is_prod else "open"

    if store_mode == "test_closed":
        configured_key = str(getattr(settings, "TEST_CHECKOUT_ACCESS_KEY", "") or "").strip()
        provided_key = str(test_checkout_key or "").strip()
        header_ok = bool(configured_key and provided_key and hmac.compare_digest(provided_key, configured_key))
        cookie_ok = verify_test_access_cookie(test_access_cookie, configured_key=configured_key)
        if not header_ok and not cookie_ok:
            raise PRDAPIException(
                "CHECKOUT_CLOSED",
                "Store is currently closed to real orders (test mode).",
                503,
            )


def build_checkout_quote(
    cart: Cart,
    country_code: str,
    shipping_method_id: str | None = None,
    coupon_code: str | None = None,
    gift_wrap: bool = False,
    customer=None,
    email: str = "",
    test_checkout_key: str | None = None,
    test_access_cookie: str | None = None,
) -> dict:
    """PRD 36.7: Server-calculated quote valid for 15 minutes."""
    ensure_checkout_enabled(test_checkout_key, test_access_cookie)
    cc = (country_code or "").strip().upper()
    country = Country.objects.filter(code=cc, active=True).first()
    if not country:
        raise PRDAPIException(
            "COUNTRY_NOT_SUPPORTED",
            "We do not ship to this country yet. Leave your email and we will tell you when we do.",
            422,
            fields={"country": "We do not ship to this country yet."},
        )

    cart_items = list(cart.items.select_related("variant", "variant__product"))
    if not cart_items:
        raise PRDAPIException("VALIDATION_ERROR", "Your cart is empty.", 400)

    line_totals = []
    line_details = []
    total_weight_g = 0
    for ci in cart_items:
        avail = get_variant_available_qty(ci.variant)
        if ci.variant.product.status != "published" or ci.variant.status != "active" or ci.quantity > avail:
            raise PRDAPIException(
                "STOCK_UNAVAILABLE",
                f"One item ({ci.variant.product.name}) is no longer available.",
                409,
                fields={"variant_id": str(ci.variant.id), "available": avail},
            )
        price_minor, _, _ = get_variant_price_for_country(ci.variant, cc)
        line_total = price_minor * ci.quantity
        line_totals.append(line_total)
        total_weight_g += ci.variant.weight_g * ci.quantity
        line_details.append({"variant_id": str(ci.variant.id), "qty": ci.quantity, "unit_price_minor": price_minor, "line_total_minor": line_total})

    subtotal_minor = sum(line_totals)

    active_coupon_code = coupon_code if coupon_code is not None else (cart.coupon.code if cart.coupon else "")
    discount_minor = 0
    free_shipping_coupon = False
    applied_coupon = None
    if active_coupon_code:
        applied_coupon, discount_minor, free_shipping_coupon = validate_coupon(
            active_coupon_code, subtotal_minor, customer=customer or cart.customer, email=email, country_code=cc
        )

    discounted_subtotal = max(0, subtotal_minor - discount_minor)

    # Shipping rate lookup by country and weight band (BR-O06)
    rates = list(
        ShippingRate.objects.filter(
            country=country,
            active=True,
            min_weight_g__lte=total_weight_g,
            max_weight_g__gte=total_weight_g,
        ).order_by("price_minor")
    )
    if not rates:
        rates = list(ShippingRate.objects.filter(country=country, active=True).order_by("price_minor"))

    free_by_threshold = (
        country.free_shipping_threshold_minor > 0
        and discounted_subtotal >= country.free_shipping_threshold_minor
    )
    handling_days = settings.DEFAULT_HANDLING_DAYS
    shipping_options = []
    for r in rates:
        effective_price = 0 if (free_shipping_coupon or (free_by_threshold and r.method == "standard")) else r.price_minor
        shipping_options.append(
            {
                "id": str(r.id),
                "method": r.method,
                "label": r.label,
                "price_minor": effective_price,
                "base_price_minor": r.price_minor,
                "eta_min_days": handling_days + r.transit_days_min,
                "eta_max_days": handling_days + r.transit_days_max,
            }
        )

    selected_opt = next((o for o in shipping_options if o["id"] == shipping_method_id or o["method"] == shipping_method_id), None)
    if not selected_opt and shipping_options:
        selected_opt = shipping_options[0]

    shipping_minor = selected_opt["price_minor"] if selected_opt else 0
    gift_wrap_minor = settings.DEFAULT_GIFT_WRAP_PRICE_MINOR if gift_wrap else 0

    # Tax per line (BR-P03, BR-P09)
    allocations = allocate_discount_proportionally(line_totals, discount_minor)
    tax_minor = 0
    for idx, line_total in enumerate(line_totals):
        line_net = max(0, line_total - allocations[idx])
        if country.tax_mode == "inclusive":
            tax_minor += extract_inclusive_tax_minor(line_net, country.tax_rate_bps)
        else:
            tax_minor += calculate_exclusive_tax_minor(line_net, country.tax_rate_bps)

    duty_minor = 0
    total_minor = discounted_subtotal + shipping_minor + gift_wrap_minor + (tax_minor if country.tax_mode == "exclusive" else 0) + duty_minor

    expires_at = timezone.now() + timedelta(minutes=settings.DEFAULT_RESERVATION_MINUTES)
    quote = CheckoutQuote.objects.create(
        cart=cart,
        country=cc,
        shipping_method_id=selected_opt["id"] if selected_opt else "",
        coupon_code=applied_coupon.code if applied_coupon else "",
        currency=country.currency,
        subtotal_minor=subtotal_minor,
        discount_minor=discount_minor,
        shipping_minor=shipping_minor,
        tax_minor=tax_minor,
        duty_minor=duty_minor,
        gift_wrap_minor=gift_wrap_minor,
        total_minor=total_minor,
        snapshot={
            "lines": line_details,
            "allocations": allocations,
            "selected_shipping": selected_opt,
            "tax_mode": country.tax_mode,
        },
        expires_at=expires_at,
    )

    return {
        "quote_id": str(quote.id),
        "currency": country.currency,
        "subtotal_minor": subtotal_minor,
        "discount_minor": discount_minor,
        "coupon_code": applied_coupon.code if applied_coupon else "",
        "shipping_options": shipping_options,
        "selected_shipping_method_id": selected_opt["id"] if selected_opt else "",
        "selected_shipping_minor": shipping_minor,
        "gift_wrap_minor": gift_wrap_minor,
        "tax_minor": tax_minor,
        "tax_mode": country.tax_mode,
        "duty": {
            "mode": country.duty_mode,
            "note": country.duty_note,
        },
        "total_minor": total_minor,
        "expires_at": expires_at.isoformat(),
    }


def _compute_fingerprint(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def create_order_from_checkout(
    *,
    cart: Cart,
    idempotency_key: str,
    email: str,
    phone: str,
    shipping_address: dict,
    billing_address: dict | None = None,
    shipping_method_id: str | None = None,
    quote_id: str | None = None,
    coupon_code: str | None = None,
    gift: dict | None = None,
    marketing_consent: bool = False,
    customer=None,
    return_url: str = "",
    test_checkout_key: str | None = None,
    test_access_cookie: str | None = None,
) -> tuple[dict, bool]:
    """
    PRD 36.8: Single atomic DB transaction:
    - Idempotency-Key check (duplicate returns original result; mismatched body returns 409)
    - Re-validates address, country, prices, stock, coupon server-side
    - Locks inventory rows & reserves stock for 15 minutes
    - Creates Order, OrderItems (snapshots), OrderEvent, Payment intent (Sandbox/adapter)
    Returns (response_dict, created_bool)
    """
    ensure_checkout_enabled(test_checkout_key, test_access_cookie)
    if not idempotency_key or len(idempotency_key) > 64:
        raise PRDAPIException("VALIDATION_ERROR", "Idempotency-Key header is required.", 400, {"idempotency_key": "Required."})

    fingerprint = _compute_fingerprint(
        {
            "email": email,
            "country": shipping_address.get("country"),
            "postal_code": shipping_address.get("postal_code"),
            "shipping_method_id": shipping_method_id,
            "coupon": coupon_code,
            "gift": gift,
        }
    )

    existing_order = Order.objects.prefetch_related("payments").filter(idempotency_key=idempotency_key).first()
    if existing_order:
        if existing_order.request_fingerprint and existing_order.request_fingerprint != fingerprint:
            raise PRDAPIException(
                "DUPLICATE_REQUEST",
                "Idempotency key already used with a different request.",
                409,
            )
        payment = existing_order.payments.first()
        return _format_order_created_response(existing_order, payment), False

    try:
        clean_email = validate_customer_email(email)
    except ValueError as exc:
        raise PRDAPIException("VALIDATION_ERROR", str(exc), 400, {"email": str(exc)})

    country_code = (shipping_address.get("country") or "").strip().upper()
    country = Country.objects.filter(code=country_code, active=True).first()
    if not country:
        raise PRDAPIException("COUNTRY_NOT_SUPPORTED", "We do not ship to this country yet.", 422, {"country": "Unsupported country."})

    try:
        clean_phone = normalize_phone(phone or shipping_address.get("phone", ""), country_code)
    except ValueError as exc:
        raise PRDAPIException("VALIDATION_ERROR", str(exc), 400, {"phone": str(exc)})

    try:
        clean_postal = validate_postal_code(shipping_address.get("postal_code", ""), country_code)
    except ValueError as exc:
        raise PRDAPIException("VALIDATION_ERROR", str(exc), 400, {"postal_code": str(exc)})

    line1 = (shipping_address.get("line1") or "").strip()
    city = (shipping_address.get("city") or "").strip()
    recipient_name = (shipping_address.get("recipient_name") or shipping_address.get("name") or "").strip()
    if len(line1) < 3:
        raise PRDAPIException("VALIDATION_ERROR", "Enter your street address.", 400, {"line1": "Enter your street address."})
    if len(city) < 2:
        raise PRDAPIException("VALIDATION_ERROR", "Enter your city.", 400, {"city": "Enter your city."})

    clean_ship_addr = {
        "recipient_name": recipient_name or clean_email.split("@")[0],
        "phone": clean_phone,
        "line1": line1[:100],
        "line2": (shipping_address.get("line2") or "").strip()[:100],
        "city": city[:60],
        "region": (shipping_address.get("region") or "").strip()[:60],
        "postal_code": clean_postal,
        "country": country_code,
    }

    is_gift = bool((gift or {}).get("is_gift", False))
    gift_wrap = bool((gift or {}).get("gift_wrap", False)) and is_gift
    try:
        gift_message = sanitize_plain_text((gift or {}).get("message", ""), max_length=250) if is_gift else ""
    except ValueError as exc:
        raise PRDAPIException("VALIDATION_ERROR", str(exc), 400, {"gift_message": str(exc)})

    with transaction.atomic():
        # Re-quote authoritatively server-side
        quote_data = build_checkout_quote(
            cart=cart,
            country_code=country_code,
            shipping_method_id=shipping_method_id,
            coupon_code=coupon_code,
            gift_wrap=gift_wrap,
            customer=customer,
            email=clean_email,
            test_checkout_key=test_checkout_key,
            test_access_cookie=test_access_cookie,
        )

        # If client supplied an older quote_id whose total differs, notify PRICE_CHANGED (BR-P05, 36.7)
        if quote_id:
            prev_quote = CheckoutQuote.objects.filter(id=quote_id, cart=cart).first()
            if prev_quote and prev_quote.total_minor != quote_data["total_minor"]:
                raise PRDAPIException(
                    "PRICE_CHANGED",
                    "Prices have changed. Review your updated total.",
                    409,
                    details={"updated_quote": quote_data},
                )

        cart_items = list(cart.items.select_related("variant", "variant__product").prefetch_related("variant__product__images"))
        order_number = generate_order_number()
        applied_coupon = Coupon.objects.filter(code__iexact=quote_data["coupon_code"]).first() if quote_data["coupon_code"] else None
        selected_ship = next(
            (o for o in quote_data["shipping_options"] if o["id"] == quote_data["selected_shipping_method_id"]),
            {"label": "Standard Shipping"},
        )
        now = timezone.now()
        reservation_expires = now + timedelta(minutes=settings.DEFAULT_RESERVATION_MINUTES)

        order = Order.objects.create(
            number=order_number,
            customer=customer,
            email=clean_email,
            phone=clean_phone,
            status="pending_payment",
            currency=quote_data["currency"],
            subtotal_minor=quote_data["subtotal_minor"],
            discount_minor=quote_data["discount_minor"],
            shipping_minor=quote_data["selected_shipping_minor"],
            tax_minor=quote_data["tax_minor"],
            duty_minor=0,
            gift_wrap_minor=quote_data["gift_wrap_minor"],
            total_minor=quote_data["total_minor"],
            shipping_address=clean_ship_addr,
            billing_address=billing_address or clean_ship_addr,
            shipping_method_label=selected_ship["label"],
            coupon=applied_coupon,
            is_gift=is_gift,
            gift_wrap=gift_wrap,
            gift_message=gift_message,
            idempotency_key=idempotency_key,
            request_fingerprint=fingerprint,
            reservation_expires_at=reservation_expires,
            placed_at=now,
        )

        # Reserve stock atomically with row locks (BR-S02, BR-S03)
        reserve_stock_for_items([(ci.variant, ci.quantity) for ci in cart_items], order.id)

        # Snapshot order items with proportional discount allocation (BR-P08)
        line_totals = []
        line_prices = []
        for ci in cart_items:
            p_minor, _, _ = get_variant_price_for_country(ci.variant, country_code)
            line_prices.append(p_minor)
            line_totals.append(p_minor * ci.quantity)
        allocations = allocate_discount_proportionally(line_totals, quote_data["discount_minor"])

        for idx, ci in enumerate(cart_items):
            line_net = max(0, line_totals[idx] - allocations[idx])
            tax_line = (
                extract_inclusive_tax_minor(line_net, country.tax_rate_bps)
                if country.tax_mode == "inclusive"
                else calculate_exclusive_tax_minor(line_net, country.tax_rate_bps)
            )
            img = ci.variant.product.images.first()
            OrderItem.objects.create(
                order=order,
                variant=ci.variant,
                name_snapshot=ci.variant.product.name,
                sku_snapshot=ci.variant.sku,
                size_snapshot=ci.variant.size,
                colour_snapshot=ci.variant.colour,
                image_snapshot=img.url if img else "",
                unit_price_minor=line_prices[idx],
                discount_alloc_minor=allocations[idx],
                tax_minor=tax_line,
                quantity=ci.quantity,
            )

        OrderEvent.objects.create(
            order=order,
            from_status=None,
            to_status="pending_payment",
            actor_type="customer" if customer else "system",
            actor_id=customer.id if customer else None,
            note="Order created; stock reserved for payment.",
        )

        # Create payment intent via adapter (Sandbox until live provider configured)
        adapter = get_payment_provider()
        intent = adapter.create_intent(order.number, order.total_minor, order.currency, return_url=return_url)
        payment = Payment.objects.create(
            order=order,
            provider=intent.provider,
            provider_ref=intent.provider_ref,
            method="sandbox_card" if intent.provider == "sandbox" else "razorpay",
            amount_minor=order.total_minor,
            currency=order.currency,
            status="created",
            client_secret=intent.client_secret,
        )

        if marketing_consent:
            from apps.accounts.models import Consent
            Consent.objects.create(
                customer=customer,
                email=clean_email,
                purpose="marketing_email",
                granted=True,
                source="checkout",
            )

        return _format_order_created_response(order, payment), True


def _format_order_created_response(order: Order, payment: Payment | None) -> dict:
    provider = payment.provider if payment else "sandbox"
    key_id = ""
    mode = "sandbox"
    if provider == "razorpay":
        key_id = getattr(settings, "RAZORPAY_KEY_ID", "")
        mode = "test" if key_id.startswith("rzp_test_") else "live"
    return {
        "order_id": str(order.id),
        "order_number": order.number,
        "status": order.status,
        "currency": order.currency,
        "subtotal_minor": order.subtotal_minor,
        "discount_minor": order.discount_minor,
        "shipping_minor": order.shipping_minor,
        "gift_wrap_minor": order.gift_wrap_minor,
        "tax_minor": order.tax_minor,
        "total_minor": order.total_minor,
        "reservation_expires_at": order.reservation_expires_at.isoformat() if order.reservation_expires_at else None,
        "payment": {
            "provider": provider,
            "provider_ref": payment.provider_ref if payment else "",
            "gateway_payment_id": payment.gateway_payment_id if payment else "",
            "key_id": key_id,
            "client_secret": payment.client_secret if payment else "",
            "mode": mode,
            "status": payment.status if payment else "created",
        },
    }


# ---------- Payment Webhook Processing (PRD 36.9, 37, UAT-05, UAT-06) ----------

def process_payment_webhook(provider: str, event_id: str, event_type: str, payload: dict) -> dict:
    """Idempotent payment webhook handler."""
    now = timezone.now()
    with transaction.atomic():
        try:
            event, created = PaymentEvent.objects.get_or_create(
                provider=provider,
                event_id=event_id,
                defaults={"type": event_type, "payload": payload, "processed_at": now},
            )
        except IntegrityError:
            return {"status": "duplicate_ignored"}

        if not created:
            return {"status": "duplicate_ignored"}

        provider_ref = payload.get("provider_ref") or payload.get("order_id") or payload.get("payment_id") or ""
        gateway_payment_id = payload.get("gateway_payment_id") or payload.get("payment_id") or ""
        order_number = payload.get("order_number") or ""
        payment = None
        if provider_ref:
            payment = Payment.objects.select_related("order").filter(provider=provider, provider_ref=provider_ref).first()
        if not payment and gateway_payment_id:
            payment = Payment.objects.select_related("order").filter(provider=provider, gateway_payment_id=gateway_payment_id).first()
        if not payment and payload.get("refund_id"):
            ref_match = (
                Refund.objects.select_related("payment", "payment__order")
                .filter(provider_ref=payload["refund_id"], payment__provider=provider)
                .first()
            )
            if ref_match:
                payment = ref_match.payment
        if not payment and order_number:
            order = Order.objects.filter(number=order_number).first()
            if order:
                payment = order.payments.first()

        if not payment:
            log_audit_event(
                actor_type="system",
                action="webhook_unknown_payment",
                entity="payment_events",
                entity_id=event.id,
                after={"provider": provider, "event_id": event_id, "order_number": order_number},
            )
            return {"status": "unknown_order_logged"}

        order = Order.objects.select_for_update().get(pk=payment.order_id)

        if event_type in ("payment.captured", "payment_intent.succeeded", "order.paid", "captured"):
            # Cross-check captured amount/currency when provided by the gateway webhook
            wh_amount = payload.get("amount_minor")
            wh_currency = (payload.get("currency") or "").strip().upper()
            if wh_amount is not None and int(wh_amount) != order.total_minor:
                log_audit_event(
                    actor_type="system",
                    action="webhook_amount_mismatch",
                    entity="payment_events",
                    entity_id=event.id,
                    after={
                        "order_number": order.number,
                        "expected_minor": order.total_minor,
                        "received_minor": int(wh_amount),
                    },
                )
                return {"status": "amount_mismatch_logged", "order_number": order.number}
            if wh_currency and wh_currency != order.currency.upper():
                log_audit_event(
                    actor_type="system",
                    action="webhook_currency_mismatch",
                    entity="payment_events",
                    entity_id=event.id,
                    after={
                        "order_number": order.number,
                        "expected_currency": order.currency.upper(),
                        "received_currency": wh_currency,
                    },
                )
                return {"status": "currency_mismatch_logged", "order_number": order.number}

            if gateway_payment_id and not payment.gateway_payment_id:
                payment.gateway_payment_id = gateway_payment_id
            if payment.status == "captured":
                if gateway_payment_id:
                    payment.save(update_fields=["gateway_payment_id", "updated_at"])
                return {"status": "already_captured"}
            payment.status = "captured"
            payment.captured_at = now
            payment.method = payload.get("method", payment.method)
            payment.save(update_fields=["status", "captured_at", "method", "gateway_payment_id", "updated_at"])

            prev_status = order.status
            late_capture_oos = False
            if not order.stock_committed:
                items = [(oi.variant, oi.quantity) for oi in order.items.select_related("variant", "variant__product")]
                if order.stock_released:
                    try:
                        # Re-reserve if somehow released before late capture
                        reserve_stock_for_items(items, order.id)
                        order.stock_released = False
                    except PRDAPIException:
                        late_capture_oos = True
                        log_audit_event(
                            actor_type="system",
                            action="webhook_late_capture_oos",
                            entity="orders",
                            entity_id=order.id,
                            after={"order_number": order.number, "provider_ref": payment.provider_ref},
                        )
                        import os
                        dispatch_email_notification(
                            "admin_alert",
                            os.getenv("ADMIN_ALERT_EMAIL", "").strip() or "operations@example.com",
                            {
                                "alert_type": f"Late Payment Capture OOS ({order.number})",
                                "detail": f"Order {order.number} captured after reservation expired and stock is insufficient. Manual refund or restock required.",
                            },
                            ref_type="order",
                            ref_id=order.id,
                        )
                if not late_capture_oos:
                    commit_reserved_stock_to_sale(items, order.id)
                    order.stock_committed = True

            order.status = "paid"
            order.save(update_fields=["status", "stock_committed", "stock_released", "updated_at"])
            OrderEvent.objects.create(
                order=order,
                from_status=prev_status,
                to_status="paid",
                actor_type="system",
                note=f"Payment captured via {provider} ({payment.provider_ref}).",
            )

            # Record coupon redemption & increment uses once
            if order.coupon and not CouponRedemption.objects.filter(order=order, coupon=order.coupon).exists():
                CouponRedemption.objects.create(
                    coupon=order.coupon,
                    order=order,
                    customer=order.customer,
                    email=order.email,
                    amount_minor=order.discount_minor,
                )
                order.coupon.times_used += 1
                order.coupon.save(update_fields=["times_used", "updated_at"])

            # Clear customer active cart
            if order.customer:
                Cart.objects.filter(customer=order.customer, status="active").update(status="converted")

            dispatch_email_notification(
                "order_confirmed",
                order.email,
                {
                    "number": order.number,
                    "total": format_minor(order.total_minor, order.currency),
                    "track_url": f"{settings.FRONTEND_STOREFRONT_URL}/track/{order.number}",
                },
                ref_type="order",
                ref_id=order.id,
            )
            if order.customer and order.customer.whatsapp_consent:
                dispatch_whatsapp_notification(
                    "order_confirmed",
                    order.phone,
                    {"number": order.number, "total": format_minor(order.total_minor, order.currency)},
                    has_opt_in=True,
                    ref_type="order",
                    ref_id=order.id,
                )
            return {"status": "captured", "order_number": order.number}

        elif event_type in ("payment.failed", "payment_intent.payment_failed", "failed"):
            if gateway_payment_id and not payment.gateway_payment_id:
                payment.gateway_payment_id = gateway_payment_id
            payment.status = "failed"
            payment.failure_code = (payload.get("failure_code") or "card_declined")[:40]
            payment.save(update_fields=["status", "failure_code", "gateway_payment_id", "updated_at"])
            prev_status = order.status
            if prev_status == "pending_payment":
                order.status = "payment_failed"
                order.save(update_fields=["status", "updated_at"])
                OrderEvent.objects.create(
                    order=order,
                    from_status=prev_status,
                    to_status="payment_failed",
                    actor_type="system",
                    note=f"Payment failed ({payment.failure_code}). Stock held until reservation expires.",
                )
                dispatch_email_notification(
                    "payment_failed",
                    order.email,
                    {
                        "number": order.number,
                        "reservation_minutes": settings.DEFAULT_RESERVATION_MINUTES,
                        "retry_url": f"{settings.FRONTEND_STOREFRONT_URL}/checkout",
                    },
                    ref_type="order",
                    ref_id=order.id,
                )
            return {"status": "failed", "order_number": order.number}

        elif event_type == "refund.processed":
            refund_ref = payload.get("refund_id") or ""
            if refund_ref:
                Refund.objects.filter(payment=payment, provider_ref=refund_ref).exclude(status="completed").update(
                    status="completed",
                    updated_at=now,
                )
            return {"status": "refund_processed", "order_number": order.number}

        elif event_type == "refund.failed":
            refund_ref = payload.get("refund_id") or ""
            if refund_ref:
                Refund.objects.filter(payment=payment, provider_ref=refund_ref).exclude(status="completed").update(
                    status="failed",
                    updated_at=now,
                )
                log_audit_event(
                    actor_type="system",
                    action="webhook_refund_failed",
                    entity="refunds",
                    after={"order_number": order.number, "refund_ref": refund_ref},
                )
            return {"status": "refund_failed", "order_number": order.number}

        return {"status": "ignored"}


# ---------- Order Lifecycle Transitions (BR-O02, BR-O03, BR-O04) ----------

def transition_order_status(order: Order, target_status: str, actor_type: str = "admin", actor=None, note: str = "", cancel_reason: str = "", request=None) -> Order:
    with transaction.atomic():
        locked = Order.objects.select_for_update().get(pk=order.pk)
        current = locked.status
        allowed = ALLOWED_ORDER_TRANSITIONS.get(current, set())
        if target_status not in allowed:
            raise PRDAPIException(
                "INVALID_TRANSITION",
                f"Cannot move from {current} to {target_status}.",
                422,
                fields={"status": f"Invalid transition from {current} to {target_status}."},
            )

        if target_status == "shipped" and not locked.shipments.filter(tracking_no__gt="").exists():
            raise PRDAPIException(
                "INVALID_TRANSITION",
                "Create a shipment with a tracking number before marking the order as shipped.",
                422,
            )

        if target_status == "cancelled":
            items = [(oi.variant, oi.quantity) for oi in locked.items.select_related("variant", "variant__product")]
            if not locked.stock_committed and not locked.stock_released:
                release_reserved_stock(items, locked.id, reason_note=cancel_reason or "Order cancelled")
                locked.stock_released = True
            elif locked.stock_committed:
                restock_sold_stock(items, "order", locked.id, reason="return_restock", actor=actor, note="Order cancelled before packing")
                # Trigger refund request automatically (BR-O04)
                payment = locked.payments.filter(status="captured").first()
                if payment:
                    refundable = get_refundable_balance(payment)
                    if refundable > 0:
                        Refund.objects.create(
                            payment=payment,
                            amount_minor=refundable,
                            reason=cancel_reason or "Order cancelled before packing",
                            status="requested",
                            requested_by=actor if actor_type == "admin" else None,
                            note="Auto-created on cancellation of paid order (BR-O04)",
                        )
            locked.cancel_reason = cancel_reason or note
            dispatch_email_notification(
                "order_cancelled",
                locked.email,
                {"number": locked.number, "reason": locked.cancel_reason or "Requested"},
                ref_type="order",
                ref_id=locked.id,
            )

        if target_status == "delivered":
            locked.delivered_at = timezone.now()
            dispatch_email_notification(
                "order_delivered",
                locked.email,
                {"number": locked.number, "return_window": settings.DEFAULT_RETURN_WINDOW_DAYS},
                ref_type="order",
                ref_id=locked.id,
            )

        locked.status = target_status
        locked.save()
        OrderEvent.objects.create(
            order=locked,
            from_status=current,
            to_status=target_status,
            actor_type=actor_type,
            actor_id=actor.id if actor else None,
            note=note or cancel_reason,
        )
        if actor_type == "admin":
            log_audit_event(
                actor_type="admin",
                actor_id=actor.id if actor else None,
                action="order_status_changed",
                entity="orders",
                entity_id=locked.id,
                before={"status": current},
                after={"status": target_status, "note": note},
                request=request,
            )
        return locked


def create_shipment_for_order(order: Order, carrier: str = "Sandbox Express", actor=None, request=None) -> Shipment:
    if order.status not in ("packed", "processing", "paid"):
        raise PRDAPIException(
            "INVALID_TRANSITION",
            "Order must be paid, processing, or packed before creating a shipment.",
            422,
        )
    weight_g = sum(oi.variant.weight_g * oi.quantity for oi in order.items.select_related("variant"))
    adapter = get_shipping_provider()
    label = adapter.create_shipment(order.number, order.shipping_address, max(100, weight_g), carrier=carrier)
    now = timezone.now()

    with transaction.atomic():
        shipment = Shipment.objects.create(
            order=order,
            carrier=label.carrier,
            service=label.service,
            tracking_no=label.tracking_no,
            label_url=label.label_url,
            tracking_url=label.tracking_url,
            status="in_transit",
            shipped_at=now,
            events=[
                {
                    "time": now.isoformat(),
                    "status": "Label Created",
                    "location": "Fulfilment Centre",
                },
                {
                    "time": now.isoformat(),
                    "status": "In Transit",
                    "location": order.shipping_address.get("city", "Origin Hub"),
                },
            ],
        )
        for oi in order.items.all():
            ShipmentItem.objects.create(shipment=shipment, order_item=oi, quantity=oi.quantity)

        if order.status == "packed":
            transition_order_status(order, "shipped", "admin", actor, note=f"Shipped via {label.carrier} ({label.tracking_no})", request=request)

        dispatch_email_notification(
            "order_shipped",
            order.email,
            {
                "number": order.number,
                "carrier": label.carrier,
                "tracking_no": label.tracking_no,
                "track_url": label.tracking_url,
            },
            ref_type="order",
            ref_id=order.id,
        )
        if order.customer and order.customer.whatsapp_consent:
            dispatch_whatsapp_notification(
                "order_shipped",
                order.phone,
                {"number": order.number, "tracking_no": label.tracking_no},
                has_opt_in=True,
                ref_type="order",
                ref_id=order.id,
            )
    return shipment


# ---------- Returns & Refunds (BR-R01..R10) ----------

def get_refundable_balance(payment: Payment) -> int:
    if payment.status != "captured":
        return 0
    refunded = (
        Refund.objects.filter(payment=payment)
        .exclude(status="failed")
        .aggregate(total=Sum("amount_minor"))["total"]
        or 0
    )
    return max(0, payment.amount_minor - refunded)


def compute_return_refund_amount(return_req: ReturnRequest) -> int:
    """BR-R06 & Section 33.3: Refund = item price paid - proportional discount; shipping only for defect/wrong item."""
    total = 0
    for ri in return_req.items.select_related("order_item"):
        oi = ri.order_item
        per_unit_net = max(0, (oi.unit_price_minor * oi.quantity - oi.discount_alloc_minor) // oi.quantity)
        total += per_unit_net * ri.quantity
    if return_req.reason.lower() in ("defect", "damaged", "wrong_item"):
        total += return_req.order.shipping_minor
    return total


def create_return_request(order: Order, items_payload: list[dict], reason: str, comment: str = "", photos: list[str] | None = None) -> ReturnRequest:
    if order.status not in ("delivered", "completed"):
        raise PRDAPIException(
            "RETURN_NOT_ELIGIBLE",
            "Only delivered orders are eligible for returns.",
            422,
        )
    country = Country.objects.filter(code=order.shipping_address.get("country", "IN")).first()
    window_days = country.return_window_days if country else settings.DEFAULT_RETURN_WINDOW_DAYS
    delivered_ref = order.delivered_at or order.updated_at
    if (timezone.now() - delivered_ref).days > window_days:
        raise PRDAPIException(
            "RETURN_NOT_ELIGIBLE",
            "This item is outside the return window. Contact us if you think this is a mistake.",
            422,
        )
    if reason.lower() in ("defect", "damaged") and not (photos and len(photos) >= 1):
        raise PRDAPIException(
            "VALIDATION_ERROR",
            "Add at least one photo of the issue.",
            400,
            {"photos": "Add at least one photo of the issue."},
        )
    if not items_payload:
        raise PRDAPIException("VALIDATION_ERROR", "Select at least one item to return.", 400)

    with transaction.atomic():
        ret = ReturnRequest.objects.create(
            number=generate_return_number(),
            order=order,
            status="requested",
            reason=reason,
            comment=sanitize_plain_text(comment, 1000),
            photos=(photos or [])[:3],
        )
        for item_data in items_payload:
            oi = OrderItem.objects.filter(id=item_data.get("order_item_id"), order=order).first()
            if not oi:
                raise PRDAPIException("VALIDATION_ERROR", "Invalid order item.", 400)
            qty = int(item_data.get("quantity", 1))
            already = (
                ReturnItem.objects.filter(order_item=oi)
                .exclude(return_request__status="rejected")
                .aggregate(s=Sum("quantity"))["s"]
                or 0
            )
            if qty <= 0 or qty > (oi.quantity - already):
                raise PRDAPIException("RETURN_NOT_ELIGIBLE", "Return quantity exceeds remaining purchased quantity.", 422)
            ReturnItem.objects.create(return_request=ret, order_item=oi, quantity=qty)

        if order.status == "delivered":
            order.status = "return_requested"
            order.save(update_fields=["status", "updated_at"])

        dispatch_email_notification(
            "return_received",
            order.email,
            {"return_number": ret.number, "order_number": order.number},
            ref_type="return",
            ref_id=ret.id,
        )
    return ret


def execute_refund(
    *,
    payment: Payment,
    amount_minor: int,
    reason: str,
    actor,
    return_request: ReturnRequest | None = None,
    note: str = "",
    request=None,
) -> Refund:
    """BR-R09 & PRD 36.16: Strictly enforce sum(refunds) <= captured amount."""
    if amount_minor <= 0:
        raise PRDAPIException("VALIDATION_ERROR", "Refund amount must be greater than zero.", 400)

    with transaction.atomic():
        locked_payment = Payment.objects.select_for_update().get(pk=payment.pk)
        refundable = get_refundable_balance(locked_payment)
        if amount_minor > refundable:
            raise PRDAPIException(
                "REFUND_EXCEEDS_BALANCE",
                f"Refund exceeds refundable balance ({format_minor(refundable, locked_payment.currency)}).",
                422,
                details={"refundable_balance_minor": refundable},
            )
        adapter = get_payment_provider()
        refund_target = locked_payment.gateway_payment_id or locked_payment.provider_ref
        res = adapter.create_refund(refund_target, amount_minor, locked_payment.currency, reason)

        refund = Refund.objects.create(
            payment=locked_payment,
            return_request=return_request,
            amount_minor=amount_minor,
            reason=reason,
            status=res.status,
            provider_ref=res.provider_ref,
            requested_by=actor,
            approved_by=actor,
            note=note,
        )
        log_audit_event(
            actor_type="admin",
            actor_id=actor.id,
            action="refund_executed",
            entity="refunds",
            entity_id=refund.id,
            after={
                "order_number": locked_payment.order.number,
                "amount_minor": amount_minor,
                "status": refund.status,
                "reason": reason,
            },
            request=request,
        )
        if refund.status == "completed":
            dispatch_email_notification(
                "refund_completed",
                locked_payment.order.email,
                {
                    "number": locked_payment.order.number,
                    "amount": format_minor(amount_minor, locked_payment.currency),
                },
                ref_type="refund",
                ref_id=refund.id,
            )
        return refund
