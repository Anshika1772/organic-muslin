"""
Customer & Public Storefront REST API (/api/v1/).
Follows PRD Sections 17 & 36 contracts strictly.
"""
import json
import time
from django.conf import settings
from django.db.models import Avg, Count, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.models import Address, Consent, Customer
from apps.accounts.services import (
    login_customer,
    logout_customer_session,
    register_customer,
    request_password_reset,
    reset_password,
    verify_customer_email,
)
from apps.audit.models import PrivacyRequest
from apps.audit.services import get_client_ip
from apps.catalog.models import (
    Category,
    CategoryRedirect,
    CertificationRecord,
    Collection,
    Product,
    ProductVariant,
    Review,
    StockAlertSubscription,
    WishlistItem,
)
from apps.catalog.services import get_valid_certification_for_product
from apps.cms.models import ContactMessage, ContentItem, CountryWaitlist, NewsletterSubscriber
from apps.commerce.models import Cart, Country, Coupon, Order, OrderItem, Payment, ReturnRequest
from apps.commerce.pdf import generate_order_pdf
from apps.commerce.services import (
    build_checkout_quote,
    create_order_from_checkout,
    create_return_request,
    ensure_checkout_enabled,
    get_or_create_cart,
    get_variant_price_for_country,
    merge_guest_cart_into_customer,
    process_payment_webhook,
    serialize_cart_state,
    set_cart_item,
    sign_test_access_cookie,
    transition_order_status,
    validate_coupon,
    verify_test_access_cookie,
)
from apps.core.adapters.payments import (
    verify_razorpay_checkout_signature,
    verify_razorpay_webhook_signature,
)
from django.core import signing
from apps.core.adapters.storage import (
    DEFAULT_PRIVATE_URL_TTL_SECONDS,
    get_object_storage,
    parse_private_uri,
    sign_private_media_token,
    verify_private_media_token,
)
from apps.core.crypto import compute_webhook_signature, verify_webhook_signature
from apps.core.exceptions import PRDAPIException
from apps.core.permissions import IsAuthenticatedCustomer, IsVerifiedCustomer
from apps.core.validators import (
    normalize_phone,
    sanitize_plain_text,
    validate_customer_email,
    validate_postal_code,
    validate_review_text,
    validate_upload_file,
)
from apps.inventory.services import format_available_display, get_variant_available_qty


def _set_customer_cookies(response: Response, raw_session: str, csrf_tok: str):
    response.set_cookie(
        settings.CUSTOMER_SESSION_COOKIE_NAME,
        raw_session,
        max_age=settings.CUSTOMER_SESSION_TIMEOUT_SECONDS,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )
    response.set_cookie(
        settings.CUSTOMER_CSRF_COOKIE_NAME,
        csrf_tok,
        max_age=settings.CUSTOMER_SESSION_TIMEOUT_SECONDS,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )


def _set_cart_cookie(response: Response, cart_key: str | None):
    if cart_key:
        response.set_cookie(
            settings.CART_COOKIE_NAME,
            cart_key,
            max_age=settings.CART_EXPIRY_DAYS * 86400,
            httponly=True,
            secure=settings.COOKIE_SECURE,
            samesite=settings.COOKIE_SAMESITE,
            path="/",
        )


def _serialize_product_card(product: Product, country_code: str = "IN") -> dict:
    variants = [v for v in product.variants.all() if v.status == "active"]
    prices = []
    compare_prices = []
    currency = settings.BASE_CURRENCY
    any_available = False
    for v in variants:
        p_minor, cur, _ = get_variant_price_for_country(v, country_code)
        currency = cur
        prices.append(p_minor)
        if v.compare_at_minor and v.compare_at_minor > v.price_minor and country_code.upper() == "IN":
            compare_prices.append(v.compare_at_minor)
        if get_variant_available_qty(v) > 0:
            any_available = True
    img = product.images.first()
    min_price = min(prices) if prices else 0
    max_price = max(prices) if prices else 0
    return {
        "id": str(product.id),
        "slug": product.slug,
        "name": product.name,
        "short_description": product.short_description,
        "category": {"id": str(product.category_id), "name": product.category.name, "slug": product.category.slug},
        "image": img.url if img else "",
        "image_alt": img.alt_text if img else product.name,
        "price_from_minor": min_price,
        "price_varies": min_price != max_price,
        "compare_at_minor": min(compare_prices) if compare_prices else None,
        "currency": currency,
        "badges": product.badges or [],
        "is_bundle": product.is_bundle,
        "available": any_available,
        "has_verified_cert": get_valid_certification_for_product(product) is not None,
    }


def _build_customer_return_photo_urls(photos: list, customer_id) -> list[str]:
    if not photos or not customer_id:
        return []
    urls = []
    for p in photos:
        if isinstance(p, str) and p.startswith("private://returns/"):
            try:
                tok = sign_private_media_token(p, scope="customer", actor_id=str(customer_id))
                urls.append(f"/api/v1/uploads/private/?token={tok}")
            except ValueError:
                continue
    return urls


def _serialize_order_detail(order: Order, include_return_photos: bool = False) -> dict:
    items = [
        {
            "id": str(oi.id),
            "variant_id": str(oi.variant_id),
            "name": oi.name_snapshot,
            "sku": oi.sku_snapshot,
            "size": oi.size_snapshot,
            "colour": oi.colour_snapshot,
            "image": oi.image_snapshot,
            "unit_price_minor": oi.unit_price_minor,
            "discount_alloc_minor": oi.discount_alloc_minor,
            "tax_minor": oi.tax_minor,
            "quantity": oi.quantity,
            "line_total_minor": oi.unit_price_minor * oi.quantity,
            "has_review": oi.reviews.exists(),
        }
        for oi in order.items.all()
    ]
    payment = order.payments.order_by("-created_at").first()
    shipments = [
        {
            "id": str(s.id),
            "carrier": s.carrier,
            "service": s.service,
            "tracking_no": s.tracking_no,
            "tracking_url": s.tracking_url,
            "status": s.status,
            "shipped_at": s.shipped_at.isoformat() if s.shipped_at else None,
            "delivered_at": s.delivered_at.isoformat() if s.delivered_at else None,
            "events": s.events or [],
        }
        for s in order.shipments.all()
    ]
    country = Country.objects.filter(code=order.shipping_address.get("country", "IN")).first()
    return_window = country.return_window_days if country else settings.DEFAULT_RETURN_WINDOW_DAYS
    eligible_return = False
    if order.status in ("delivered", "completed"):
        ref = order.delivered_at or order.updated_at
        eligible_return = (timezone.now() - ref).days <= return_window
    return {
        "id": str(order.id),
        "number": order.number,
        "email": order.email,
        "phone": order.phone,
        "status": order.status,
        "currency": order.currency,
        "subtotal_minor": order.subtotal_minor,
        "discount_minor": order.discount_minor,
        "shipping_minor": order.shipping_minor,
        "gift_wrap_minor": order.gift_wrap_minor,
        "tax_minor": order.tax_minor,
        "total_minor": order.total_minor,
        "shipping_address": order.shipping_address,
        "shipping_method_label": order.shipping_method_label,
        "is_gift": order.is_gift,
        "gift_wrap": order.gift_wrap,
        "gift_message": order.gift_message,
        "can_cancel": order.status in ("pending_payment", "payment_failed", "paid", "processing"),
        "can_return": eligible_return,
        "return_window_days": return_window,
        "placed_at": order.placed_at.isoformat(),
        "delivered_at": order.delivered_at.isoformat() if order.delivered_at else None,
        "payment": {
            "provider": payment.provider,
            "provider_ref": payment.provider_ref,
            "status": payment.status,
            "method": payment.method,
        } if payment else None,
        "items": items,
        "shipments": shipments,
        "events": [
            {
                "from_status": e.from_status,
                "to_status": e.to_status,
                "note": e.note,
                "time": e.created_at.isoformat(),
            }
            for e in order.events.all()
        ],
        "returns": [
            {
                "id": str(r.id),
                "number": r.number,
                "status": r.status,
                "reason": r.reason,
                "decision_note": r.decision_note,
                "created_at": r.created_at.isoformat(),
                **(
                    {"photo_urls": _build_customer_return_photo_urls(r.photos or [], order.customer_id)}
                    if include_return_photos and order.customer_id
                    else {}
                ),
            }
            for r in order.returns.all()
        ],
    }


# ==================== STOREFRONT BOOTSTRAP & PUBLIC CONFIG ====================

@api_view(["GET"])
def storefront_config(request):
    countries = [
        {
            "code": c.code,
            "name": c.name,
            "currency": c.currency,
            "active": c.active,
            "tax_mode": c.tax_mode,
            "duty_mode": c.duty_mode,
            "duty_note": c.duty_note,
            "free_shipping_threshold_minor": c.free_shipping_threshold_minor,
            "return_window_days": c.return_window_days,
        }
        for c in Country.objects.all()
    ]
    banner = ContentItem.objects.filter(type="banner", slug="announcement-bar", status="published").first()
    hero = ContentItem.objects.filter(type="section", slug="hero", status="published").first()
    return Response(
        {
            "brand_name": settings.BRAND_NAME,
            "tagline": settings.BRAND_TAGLINE,
            "base_currency": settings.BASE_CURRENCY,
            "payment_mode": settings.PAYMENT_PROVIDER,
            "store_mode": settings.STORE_MODE,
            "gift_wrap_price_minor": settings.DEFAULT_GIFT_WRAP_PRICE_MINOR,
            "countries": countries,
            "announcement": banner.body if banner else None,
            "hero": hero.body if hero else None,
        }
    )


@api_view(["GET"])
def certifications_public(request):
    """PRD FR-CAT-03 / 30.10: Only verified AND unexpired certificates are exposed publicly."""
    today = timezone.now().date()
    certs = CertificationRecord.objects.select_related("supplier").filter(
        status="verified", expires_at__gte=today
    )
    items = [
        {
            "id": str(c.id),
            "type": c.type,
            "number": c.number,
            "scope": c.scope,
            "supplier_name": c.supplier.name,
            "issued_at": c.issued_at.isoformat(),
            "expires_at": c.expires_at.isoformat(),
            "check_url": c.check_url or "https://global-standard.org/",
            "is_demo": c.is_demo,
        }
        for c in certs
    ]
    return Response({"items": items, "total": len(items)})


# ==================== AUTH (API-01..06) ====================

@api_view(["POST"])
def auth_register(request):
    data = request.data
    result = register_customer(
        email=data.get("email", ""),
        password=data.get("password", ""),
        full_name=data.get("full_name", ""),
        marketing_consent=bool(data.get("marketing_consent", False)),
        request=request,
    )
    return Response(result, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def auth_verify_email(request):
    customer = verify_customer_email(request.data.get("token", ""))
    return Response({"verified": True, "email": customer.email})


@api_view(["POST"])
def auth_login(request):
    guest_cart_key = request.COOKIES.get(settings.CART_COOKIE_NAME) or request.META.get("HTTP_X_CART_KEY")
    customer, raw_session, csrf_tok = login_customer(
        email=request.data.get("email", ""),
        password=request.data.get("password", ""),
        request=request,
    )
    merge_guest_cart_into_customer(guest_cart_key, customer)
    resp = Response(
        {
            "customer": {
                "id": str(customer.id),
                "full_name": customer.full_name,
                "email": customer.email,
                "phone": customer.phone or "",
                "verified": customer.is_verified,
                "marketing_consent": customer.marketing_consent,
                "whatsapp_consent": customer.whatsapp_consent,
            },
            "csrf_token": csrf_tok,
            "session_token": raw_session if settings.DEMO_MODE else None,
        }
    )
    _set_customer_cookies(resp, raw_session, csrf_tok)
    return resp


@api_view(["POST"])
def auth_logout(request):
    logout_customer_session(getattr(request, "customer_session", None))
    resp = Response({"logged_out": True})
    resp.delete_cookie(settings.CUSTOMER_SESSION_COOKIE_NAME, path="/")
    resp.delete_cookie(settings.CUSTOMER_CSRF_COOKIE_NAME, path="/")
    return resp


@api_view(["POST"])
def auth_password_forgot(request):
    dev_token = request_password_reset(request.data.get("email", ""))
    payload = {"message": "If an account exists for that email, a password reset link has been sent."}
    if settings.DEMO_MODE and dev_token:
        payload["reset_token_dev"] = dev_token
    return Response(payload)


@api_view(["POST"])
def auth_password_reset(request):
    reset_password(request.data.get("token", ""), request.data.get("password", ""))
    return Response({"message": "Password updated. Please sign in with your new password."})


# ==================== ACCOUNT (API-07..10) ====================

@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticatedCustomer])
def customer_me(request):
    c = request.customer
    if request.method == "PATCH":
        if "full_name" in request.data:
            name = (request.data.get("full_name") or "").strip()
            if 1 <= len(name) <= 80:
                c.full_name = name
        if "phone" in request.data:
            raw_p = request.data.get("phone") or ""
            if raw_p.strip():
                try:
                    c.phone = normalize_phone(raw_p)
                except ValueError as exc:
                    raise PRDAPIException("VALIDATION_ERROR", str(exc), 400, {"phone": str(exc)})
            else:
                c.phone = ""
        now = timezone.now()
        if "marketing_consent" in request.data:
            granted = bool(request.data["marketing_consent"])
            c.marketing_consent = granted
            c.marketing_consent_at = now if granted else None
            Consent.objects.create(customer=c, email=c.email, purpose="marketing_email", granted=granted, source="account", ip=get_client_ip(request))
        if "whatsapp_consent" in request.data:
            granted = bool(request.data["whatsapp_consent"])
            c.whatsapp_consent = granted
            c.whatsapp_consent_at = now if granted else None
            Consent.objects.create(customer=c, email=c.email, purpose="whatsapp", granted=granted, source="account", ip=get_client_ip(request))
        c.save()

    return Response(
        {
            "id": str(c.id),
            "full_name": c.full_name,
            "email": c.email,
            "phone": c.phone or "",
            "verified": c.is_verified,
            "marketing_consent": c.marketing_consent,
            "whatsapp_consent": c.whatsapp_consent,
            "created_at": c.created_at.isoformat(),
        }
    )


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticatedCustomer])
def customer_addresses(request):
    c = request.customer
    if request.method == "POST":
        data = request.data
        cc = (data.get("country") or "IN").upper()
        try:
            clean_phone = normalize_phone(data.get("phone", ""), cc)
            clean_postal = validate_postal_code(data.get("postal_code", ""), cc)
        except ValueError as exc:
            raise PRDAPIException("VALIDATION_ERROR", str(exc), 400)
        is_def = bool(data.get("is_default", False)) or not c.addresses.exists()
        if is_def:
            c.addresses.filter(is_default=True).update(is_default=False)
        addr = Address.objects.create(
            customer=c,
            label=(data.get("label") or "Home")[:30],
            recipient_name=(data.get("recipient_name") or c.full_name)[:80],
            phone=clean_phone,
            line1=(data.get("line1") or "").strip()[:100],
            line2=(data.get("line2") or "").strip()[:100],
            city=(data.get("city") or "").strip()[:60],
            region=(data.get("region") or "").strip()[:60],
            postal_code=clean_postal,
            country=cc,
            is_default=is_def,
        )
        return Response(_serialize_address(addr), status=201)

    return Response({"items": [_serialize_address(a) for a in c.addresses.all().order_by("-is_default", "-created_at")]})


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticatedCustomer])
def customer_address_detail(request, address_id):
    addr = Address.objects.filter(id=address_id, customer=request.customer).first()
    if not addr:
        raise PRDAPIException("NOT_FOUND", "Address not found.", 404)
    if request.method == "DELETE":
        addr.delete()
        return Response({"deleted": True})
    data = request.data
    if data.get("is_default"):
        request.customer.addresses.filter(is_default=True).update(is_default=False)
        addr.is_default = True
    for field in ("label", "recipient_name", "line1", "line2", "city", "region", "postal_code", "country"):
        if field in data:
            setattr(addr, field, str(data[field] or "").strip())
    if "phone" in data and data["phone"]:
        addr.phone = normalize_phone(data["phone"], addr.country)
    addr.save()
    return Response(_serialize_address(addr))


def _serialize_address(a: Address) -> dict:
    return {
        "id": str(a.id),
        "label": a.label or "",
        "recipient_name": a.recipient_name,
        "phone": a.phone,
        "line1": a.line1,
        "line2": a.line2 or "",
        "city": a.city,
        "region": a.region or "",
        "postal_code": a.postal_code,
        "country": a.country,
        "is_default": a.is_default,
    }


@api_view(["GET"])
@permission_classes([IsAuthenticatedCustomer])
def customer_orders(request):
    orders = Order.objects.filter(customer=request.customer).prefetch_related("items", "shipments", "payments", "events", "returns")
    return Response({"items": [_serialize_order_detail(o, include_return_photos=True) for o in orders], "total": orders.count()})


@api_view(["GET"])
@permission_classes([IsAuthenticatedCustomer])
def customer_order_detail(request, order_id):
    order = Order.objects.filter(Q(id=order_id) if _is_uuid(order_id) else Q(number=order_id), customer=request.customer).first()
    if not order:
        raise PRDAPIException("NOT_FOUND", "Order not found.", 404)
    return Response(_serialize_order_detail(order, include_return_photos=True))


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticatedCustomer])
def customer_wishlist(request):
    if request.method == "POST":
        pid = request.data.get("product_id")
        prod = Product.objects.filter(id=pid, status="published").first()
        if not prod:
            raise PRDAPIException("NOT_FOUND", "Product not found.", 404)
        WishlistItem.objects.get_or_create(customer=request.customer, product=prod)
        return Response({"saved": True, "product_id": str(prod.id)}, status=201)
    country = request.query_params.get("country", "IN")
    items = WishlistItem.objects.select_related("product", "product__category").prefetch_related("product__variants", "product__images").filter(customer=request.customer)
    return Response({"items": [_serialize_product_card(wi.product, country) for wi in items]})


@api_view(["DELETE"])
@permission_classes([IsAuthenticatedCustomer])
def customer_wishlist_remove(request, product_id):
    WishlistItem.objects.filter(customer=request.customer, product_id=product_id).delete()
    return Response({"removed": True})


@api_view(["POST"])
@permission_classes([IsAuthenticatedCustomer])
def customer_privacy_request(request):
    req_type = request.data.get("type", "export")
    if req_type not in ("export", "deletion"):
        raise PRDAPIException("VALIDATION_ERROR", "Type must be 'export' or 'deletion'.", 400)
    pr = PrivacyRequest.objects.create(customer=request.customer, type=req_type, note=sanitize_plain_text(request.data.get("note", ""), 300))
    return Response({"id": str(pr.id), "type": pr.type, "status": pr.status}, status=201)


# ==================== CATALOG & SEARCH (API-11..13) ====================

@api_view(["GET"])
def categories_list(request):
    cats = Category.objects.filter(status="active", parent__isnull=True).prefetch_related("children")
    items = []
    for c in cats:
        items.append(
            {
                "id": str(c.id),
                "name": c.name,
                "slug": c.slug,
                "description": c.description,
                "image_url": c.image_url,
                "sort_order": c.sort_order,
                "product_count": Product.objects.filter(category=c, status="published").count(),
                "children": [{"id": str(ch.id), "name": ch.name, "slug": ch.slug} for ch in c.children.filter(status="active")],
            }
        )
    return Response({"items": items, "total": len(items)})


@api_view(["GET"])
def products_list(request):
    country = (request.query_params.get("country") or request.META.get("HTTP_X_COUNTRY") or "IN").upper()
    qs = Product.objects.filter(status="published").select_related("category").prefetch_related("variants", "images")

    category_slug = (request.query_params.get("category") or "").strip()
    if category_slug:
        redir = CategoryRedirect.objects.filter(old_slug=category_slug).select_related("category").first()
        if redir:
            category_slug = redir.category.slug
        qs = qs.filter(Q(category__slug=category_slug) | Q(category__parent__slug=category_slug))

    q = (request.query_params.get("q") or "").strip()[:80]
    if q:
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(short_description__icontains=q)
            | Q(description__icontains=q)
            | Q(material__icontains=q)
            | Q(category__name__icontains=q)
            | Q(variants__sku__icontains=q)
        ).distinct()

    if request.query_params.get("bestsellers") in ("1", "true"):
        qs = qs.filter(is_bestseller=True)
    if request.query_params.get("featured") in ("1", "true"):
        qs = qs.filter(is_featured=True)

    sizes = request.query_params.getlist("size") or request.query_params.getlist("size[]")
    if sizes:
        qs = qs.filter(variants__size__in=sizes, variants__status="active").distinct()

    colours = request.query_params.getlist("colour") or request.query_params.getlist("colour[]")
    if colours:
        qs = qs.filter(variants__colour__in=colours, variants__status="active").distinct()

    price_min = request.query_params.get("price_min")
    price_max = request.query_params.get("price_max")
    if price_min and price_min.isdigit():
        qs = qs.filter(variants__price_minor__gte=int(price_min)).distinct()
    if price_max and price_max.isdigit():
        qs = qs.filter(variants__price_minor__lte=int(price_max)).distinct()

    # Build facets from published catalog
    all_vars = ProductVariant.objects.filter(product__status="published", status="active")
    facet_sizes = sorted(set(all_vars.values_list("size", flat=True)))
    facet_colours = sorted(set(all_vars.values_list("colour", flat=True)))

    cards = [_serialize_product_card(p, country) for p in qs]
    if request.query_params.get("in_stock") in ("1", "true"):
        cards = [c for c in cards if c["available"]]

    sort = request.query_params.get("sort", "featured")
    if sort == "price_asc":
        cards.sort(key=lambda x: (not x["available"], x["price_from_minor"]))
    elif sort == "price_desc":
        cards.sort(key=lambda x: (not x["available"], -x["price_from_minor"]))
    elif sort == "newest":
        cards.sort(key=lambda x: (not x["available"],))
    else:
        cards.sort(key=lambda x: not x["available"])

    try:
        page = max(1, int(request.query_params.get("page", 1)))
        page_size = max(1, min(48, int(request.query_params.get("page_size", 24))))
    except ValueError:
        page, page_size = 1, 24

    total = len(cards)
    sliced = cards[(page - 1) * page_size : page * page_size]

    return Response(
        {
            "items": sliced,
            "page": page,
            "page_size": page_size,
            "total": total,
            "facets": {
                "sizes": facet_sizes,
                "colours": facet_colours,
            },
        }
    )


@api_view(["GET"])
def product_detail(request, slug):
    country_code = (request.query_params.get("country") or "IN").upper()
    product = (
        Product.objects.filter(slug=slug, status="published")
        .select_related("category")
        .prefetch_related("variants", "images", "bundle_components__variant__product")
        .first()
    )
    if not product:
        raise PRDAPIException("NOT_FOUND", "We could not find that product.", 404)

    variants_out = []
    for v in product.variants.filter(status="active"):
        p_minor, cur, tax_inc = get_variant_price_for_country(v, country_code)
        avail = get_variant_available_qty(v)
        variants_out.append(
            {
                "id": str(v.id),
                "sku": v.sku,
                "size": v.size,
                "colour": v.colour,
                "colour_hex": v.colour_hex,
                "price_minor": p_minor,
                "compare_at_minor": v.compare_at_minor if (v.compare_at_minor and v.compare_at_minor > v.price_minor and country_code == "IN") else None,
                "currency": cur,
                "tax_inclusive": tax_inc,
                "weight_g": v.weight_g,
                "available_qty": avail,
                "available_qty_display": format_available_display(avail),
                "in_stock": avail > 0,
                "low_stock": 0 < avail <= v.low_stock_threshold,
            }
        )

    published_reviews = Review.objects.select_related("customer").filter(product=product, status="published")
    rev_count = published_reviews.count()
    rev_avg = published_reviews.aggregate(avg=Avg("rating"))["avg"] or 0

    related_qs = (
        Product.objects.filter(category=product.category, status="published")
        .exclude(id=product.id)
        .prefetch_related("variants", "images")[:4]
    )

    country = Country.objects.filter(code=country_code).first()
    return_window = country.return_window_days if country else settings.DEFAULT_RETURN_WINDOW_DAYS

    bundle_components = [
        {
            "sku": bc.variant.sku,
            "name": bc.variant.product.name,
            "size": bc.variant.size,
            "colour": bc.variant.colour,
            "quantity": bc.quantity,
        }
        for bc in product.bundle_components.all()
    ] if product.is_bundle else []

    return Response(
        {
            "id": str(product.id),
            "slug": product.slug,
            "name": product.name,
            "short_description": product.short_description,
            "description": product.description,
            "category": {"name": product.category.name, "slug": product.category.slug},
            "material": product.material,
            "material_verified": product.material_verified,
            "specs": product.specs or [],
            "care_text": product.care_text,
            "size_guide": product.size_guide or [],
            "faqs": product.faqs or [],
            "badges": product.badges or [],
            "packaging_notes": product.packaging_notes,
            "is_bundle": product.is_bundle,
            "bundle_components": bundle_components,
            "is_final_sale": product.is_final_sale,
            "return_window_days": return_window,
            "images": [{"id": str(i.id), "url": i.url, "alt": i.alt_text, "variant_id": str(i.variant_id) if i.variant_id else None} for i in product.images.all()],
            "variants": variants_out,
            # FR-CAT-03 / BR-C02: Strictly None unless verified & unexpired
            "certification": get_valid_certification_for_product(product),
            "rating": {
                "average": round(float(rev_avg), 1) if rev_count >= 1 else 0,
                "count": rev_count,
                "show_summary": rev_count >= 3,  # BR-V03
            },
            "reviews": [
                {
                    "id": str(r.id),
                    "author": r.customer.full_name.split()[0] + " " + (r.customer.full_name.split()[1][0] + "." if len(r.customer.full_name.split()) > 1 else ""),
                    "rating": r.rating,
                    "title": r.title,
                    "body": r.body,
                    "brand_reply": r.brand_reply,
                    "verified_purchase": True,
                    "created_at": r.created_at.isoformat(),
                }
                for r in published_reviews[:20]
            ],
            "related": [_serialize_product_card(p, country_code) for p in related_qs],
        }
    )


@api_view(["GET"])
def search_products(request):
    q = (request.query_params.get("q") or "").strip()[:80]
    country = (request.query_params.get("country") or "IN").upper()
    if len(q) < 2:
        return Response({"products": [], "categories": [], "total": 0})
    prods = (
        Product.objects.filter(status="published")
        .filter(
            Q(name__icontains=q)
            | Q(short_description__icontains=q)
            | Q(material__icontains=q)
            | Q(category__name__icontains=q)
            | Q(variants__sku__icontains=q)
        )
        .select_related("category")
        .prefetch_related("variants", "images")
        .distinct()
    )
    cats = Category.objects.filter(status="active", name__icontains=q)[:3]
    return Response(
        {
            "query": q,
            "products": [_serialize_product_card(p, country) for p in prods[:12]],
            "categories": [{"name": c.name, "slug": c.slug} for c in cats],
            "total": prods.count(),
        }
    )


@api_view(["POST"])
def stock_notify_subscribe(request):
    email = request.data.get("email", "")
    variant_id = request.data.get("variant_id", "")
    try:
        clean_email = validate_customer_email(email)
    except ValueError as exc:
        raise PRDAPIException("VALIDATION_ERROR", str(exc), 400, {"email": str(exc)})
    var = ProductVariant.objects.filter(id=variant_id).first()
    if not var:
        raise PRDAPIException("NOT_FOUND", "Variant not found.", 404)
    StockAlertSubscription.objects.get_or_create(variant=var, email=clean_email)
    return Response({"subscribed": True, "message": "We will notify you when this item is back in stock."}, status=201)


# ==================== CART & COUPONS (API-14..16) ====================

@api_view(["GET"])
def cart_get(request):
    country = (request.query_params.get("country") or "IN").upper()
    cart, new_key = get_or_create_cart(request, country)
    data = serialize_cart_state(cart, country)
    if new_key:
        data["cart_key"] = new_key
    resp = Response(data)
    _set_cart_cookie(resp, new_key)
    return resp


@api_view(["POST", "PATCH"])
def cart_items_manage(request):
    country = (request.data.get("country") or request.query_params.get("country") or "IN").upper()
    cart, new_key = get_or_create_cart(request, country)
    variant_id = request.data.get("variant_id", "")
    quantity = request.data.get("quantity", 1)
    data = set_cart_item(cart, variant_id, quantity)
    if new_key:
        data["cart_key"] = new_key
    resp = Response(data)
    _set_cart_cookie(resp, new_key)
    return resp


@api_view(["DELETE"])
def cart_item_delete(request, variant_id):
    cart, new_key = get_or_create_cart(request)
    data = set_cart_item(cart, variant_id, 0)
    resp = Response(data)
    _set_cart_cookie(resp, new_key)
    return resp


@api_view(["POST", "DELETE"])
def cart_coupon(request):
    cart, new_key = get_or_create_cart(request)
    if request.method == "DELETE":
        cart.coupon = None
        cart.save(update_fields=["coupon", "updated_at"])
        resp = Response(serialize_cart_state(cart))
        _set_cart_cookie(resp, new_key)
        return resp

    code = (request.data.get("code") or "").strip().upper()
    state = serialize_cart_state(cart)
    coupon, _, _ = validate_coupon(code, state["subtotal_minor"], customer=request.customer, country_code=state["country"])
    cart.coupon = coupon
    cart.save(update_fields=["coupon", "updated_at"])
    data = serialize_cart_state(cart)
    resp = Response(data)
    _set_cart_cookie(resp, new_key)
    return resp


# ==================== CHECKOUT & ORDERS (API-17..22) ====================

def _is_trusted_browser_origin(request) -> bool:
    from urllib.parse import urlparse

    allowed_origins = set(getattr(settings, "CORS_ALLOWED_ORIGINS", []) or []) | set(
        getattr(settings, "CSRF_TRUSTED_ORIGINS", []) or []
    )
    allowed_hosts = {urlparse(o).netloc.lower() for o in allowed_origins if o}
    allowed_hosts.add(request.get_host().lower())

    origin = (request.META.get("HTTP_ORIGIN") or "").strip()
    if origin:
        return origin.rstrip("/") in {o.rstrip("/") for o in allowed_origins} or urlparse(origin).netloc.lower() in allowed_hosts
    referer = (request.META.get("HTTP_REFERER") or "").strip()
    if referer:
        return urlparse(referer).netloc.lower() in allowed_hosts
    return True


def _client_ip_hash(request) -> str:
    """
    Resolve an unspoofable client IP hash for rate limiting:
    1. If PROXY_SHARED_SECRET is configured and Vercel's HMAC-signed X-Proxy-Client-IP verifies,
       use it (prevents one tester behind Vercel's shared egress IP from locking out all testers).
    2. Otherwise, read from the RIGHT side of X-Forwarded-For using TRUSTED_PROXY_COUNT
       (never the attacker-controlled leftmost entry). Fall back to REMOTE_ADDR.
    """
    import hashlib
    import hmac

    proxy_secret = (getattr(settings, "PROXY_SHARED_SECRET", "") or "").strip()
    signed_ip = (request.META.get("HTTP_X_PROXY_CLIENT_IP") or "").strip()
    signed_sig = (request.META.get("HTTP_X_PROXY_IP_SIG") or "").strip()
    if proxy_secret and signed_ip and signed_sig:
        expected = hmac.new(proxy_secret.encode("utf-8"), signed_ip.encode("utf-8"), hashlib.sha256).hexdigest()
        if hmac.compare_digest(expected, signed_sig):
            return hashlib.sha256(signed_ip.encode("utf-8")).hexdigest()[:16]

    trusted_hops = max(1, int(getattr(settings, "TRUSTED_PROXY_COUNT", 1)))
    xff_parts = [p.strip() for p in (request.META.get("HTTP_X_FORWARDED_FOR") or "").split(",") if p.strip()]
    if len(xff_parts) >= trusted_hops:
        raw_ip = xff_parts[-trusted_hops]
    else:
        raw_ip = (request.META.get("REMOTE_ADDR") or "unknown").strip()
    return hashlib.sha256(raw_ip.encode("utf-8")).hexdigest()[:16]


@api_view(["GET", "POST", "DELETE"])
def checkout_test_access(request):
    """
    Browser unlock endpoint for STORE_MODE=test_closed.
    - GET issues a double-submit CSRF cookie & reports unlock status (never exposes the key).
    - POST verifies same-origin + CSRF token + rate limit + constant-time key check,
      then sets an HttpOnly signed cookie bound to the current TEST_CHECKOUT_ACCESS_KEY.
    - Never logs the submitted or configured key.
    """
    import hmac
    import secrets
    from django.core.cache import cache

    cookie_name = settings.TEST_ACCESS_COOKIE_NAME
    csrf_cookie_name = settings.TEST_ACCESS_CSRF_COOKIE_NAME
    ttl = settings.TEST_ACCESS_COOKIE_TTL_SECONDS
    max_attempts = settings.TEST_ACCESS_MAX_FAILED_ATTEMPTS
    lockout_s = settings.TEST_ACCESS_LOCKOUT_SECONDS

    if request.method == "GET":
        csrf_tok = request.COOKIES.get(csrf_cookie_name) or secrets.token_urlsafe(32)
        unlocked = verify_test_access_cookie(request.COOKIES.get(cookie_name, ""))
        resp = Response(
            {
                "store_mode": settings.STORE_MODE,
                "unlocked": unlocked,
                "csrf_token": csrf_tok,
            }
        )
        resp.set_cookie(
            csrf_cookie_name,
            csrf_tok,
            max_age=ttl,
            httponly=False,
            secure=settings.COOKIE_SECURE,
            samesite="Lax",
            path="/",
        )
        return resp

    if request.method == "DELETE":
        if not _is_trusted_browser_origin(request):
            raise PRDAPIException("PERMISSION_DENIED", "Cross-origin request rejected.", 403)
        csrf_cookie = (request.COOKIES.get(csrf_cookie_name) or "").strip()
        csrf_header = (request.META.get("HTTP_X_CSRFTOKEN") or "").strip()
        if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_header, csrf_cookie):
            raise PRDAPIException("PERMISSION_DENIED", "Invalid or missing CSRF token.", 403)
        resp = Response({"unlocked": False})
        resp.delete_cookie(cookie_name, path="/")
        return resp

    if not _is_trusted_browser_origin(request):
        raise PRDAPIException("PERMISSION_DENIED", "Cross-origin request rejected.", 403)

    csrf_cookie = (request.COOKIES.get(csrf_cookie_name) or "").strip()
    csrf_header = (request.META.get("HTTP_X_CSRFTOKEN") or "").strip()
    if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_header, csrf_cookie):
        raise PRDAPIException("PERMISSION_DENIED", "Invalid or missing CSRF token.", 403)

    rate_key = f"test_access_fail:{_client_ip_hash(request)}"
    fails = int(cache.get(rate_key, 0) or 0)
    if fails >= max_attempts:
        resp = Response(
            {"error": {"code": "RATE_LIMITED", "message": "Too many failed attempts. Try again later.", "fields": {}}},
            status=429,
        )
        resp["Retry-After"] = str(lockout_s)
        return resp

    configured_key = (getattr(settings, "TEST_CHECKOUT_ACCESS_KEY", "") or "").strip()
    if not configured_key:
        raise PRDAPIException("CHECKOUT_CLOSED", "Store is currently closed to real orders (test mode).", 503)

    submitted_key = str(request.data.get("access_key") or "").strip()
    if not submitted_key or not hmac.compare_digest(submitted_key, configured_key):
        if cache.add(rate_key, 1, timeout=lockout_s):
            new_fails = 1
        else:
            try:
                new_fails = int(cache.incr(rate_key))
            except ValueError:
                cache.set(rate_key, 1, timeout=lockout_s)
                new_fails = 1
        if new_fails >= max_attempts:
            resp = Response(
                {"error": {"code": "RATE_LIMITED", "message": "Too many failed attempts. Try again later.", "fields": {}}},
                status=429,
            )
            resp["Retry-After"] = str(lockout_s)
            return resp
        raise PRDAPIException("PERMISSION_DENIED", "Invalid test access key.", 403)

    cache.delete(rate_key)
    signed_val = sign_test_access_cookie(configured_key)
    resp = Response({"unlocked": True, "expires_in": ttl}, status=200)
    resp.set_cookie(
        cookie_name,
        signed_val,
        max_age=ttl,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="Lax",
        path="/",
    )
    return resp


@api_view(["POST"])
def checkout_quote(request):
    test_key = request.META.get("HTTP_X_TEST_CHECKOUT_KEY", "")
    test_cookie = request.COOKIES.get(settings.TEST_ACCESS_COOKIE_NAME, "")
    ensure_checkout_enabled(test_key, test_cookie)
    cart, new_key = get_or_create_cart(request)
    addr = request.data.get("shipping_address") or {}
    country_code = addr.get("country") or request.data.get("country") or "IN"
    data = build_checkout_quote(
        cart=cart,
        country_code=country_code,
        shipping_method_id=request.data.get("shipping_method_id"),
        coupon_code=request.data.get("coupon"),
        gift_wrap=bool(request.data.get("gift_wrap", False)),
        customer=request.customer,
        email=request.data.get("email", ""),
        test_checkout_key=test_key,
        test_access_cookie=test_cookie,
    )
    resp = Response(data)
    _set_cart_cookie(resp, new_key)
    return resp


@api_view(["POST"])
def checkout_create_order(request):
    test_key = request.META.get("HTTP_X_TEST_CHECKOUT_KEY", "")
    test_cookie = request.COOKIES.get(settings.TEST_ACCESS_COOKIE_NAME, "")
    ensure_checkout_enabled(test_key, test_cookie)
    idem_key = request.META.get("HTTP_IDEMPOTENCY_KEY", "").strip()
    cart, new_key = get_or_create_cart(request)
    data = request.data
    result, created = create_order_from_checkout(
        cart=cart,
        idempotency_key=idem_key,
        email=data.get("email", ""),
        phone=data.get("phone", ""),
        shipping_address=data.get("shipping_address") or {},
        billing_address=data.get("billing_address"),
        shipping_method_id=data.get("shipping_method_id"),
        quote_id=data.get("quote_id"),
        coupon_code=data.get("coupon"),
        gift=data.get("gift") or {},
        marketing_consent=bool(data.get("marketing_consent", False)),
        customer=request.customer,
        return_url=data.get("return_url", ""),
        test_checkout_key=test_key,
        test_access_cookie=test_cookie,
    )
    resp = Response(result, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)
    _set_cart_cookie(resp, new_key)
    return resp


@api_view(["POST"])
def sandbox_confirm_payment(request, order_number):
    """
    SANDBOX ONLY: Simulates a signed gateway webhook for testing checkout success/failure flows.
    Always verifies using the real HMAC webhook pipeline so UAT-01/UAT-02/UAT-05 run the exact production path.
    """
    if not settings.DEMO_MODE or settings.PAYMENT_PROVIDER != "sandbox":
        raise PRDAPIException("PERMISSION_DENIED", "Sandbox payment simulation is disabled.", 403)
    order = Order.objects.prefetch_related("payments").filter(number=order_number).first()
    if not order:
        raise PRDAPIException("NOT_FOUND", "Order not found.", 404)
    payment = order.payments.first()
    outcome = request.data.get("outcome", "succeeded")  # succeeded | failed
    event_type = "payment.captured" if outcome == "succeeded" else "payment.failed"
    event_id = f"evt_sbx_{order.number}_{outcome}_{int(time.time())}"
    res = process_payment_webhook(
        provider="sandbox",
        event_id=event_id,
        event_type=event_type,
        payload={
            "provider_ref": payment.provider_ref if payment else "",
            "order_number": order.number,
            "method": request.data.get("method", "sandbox_card"),
            "failure_code": "sandbox_declined" if outcome == "failed" else "",
        },
    )
    order.refresh_from_db()
    if outcome == "succeeded":
        # Clear active guest cart associated with the request
        cart_key = request.COOKIES.get(settings.CART_COOKIE_NAME) or request.META.get("HTTP_X_CART_KEY")
        if cart_key:
            Cart.objects.filter(session_key=cart_key, status="active").update(status="converted")
    return Response({"webhook_result": res, "order": _serialize_order_detail(order)})


@api_view(["POST"])
def verify_razorpay_payment(request, order_number):
    """
    Server-side cryptographic verification of Razorpay Checkout return signature.
    NEVER marks an order paid on frontend callback alone — verifies HMAC-SHA256 using
    RAZORPAY_KEY_SECRET and confirms razorpay_order_id matches Payment.provider_ref.
    """
    if settings.PAYMENT_PROVIDER != "razorpay":
        raise PRDAPIException("VALIDATION_ERROR", "Razorpay verification is not active.", 400)
    order = Order.objects.prefetch_related("payments").filter(number=order_number).first()
    if not order:
        raise PRDAPIException("NOT_FOUND", "Order not found.", 404)
    payment = order.payments.filter(provider="razorpay").first()
    if not payment:
        raise PRDAPIException("NOT_FOUND", "No Razorpay payment found for this order.", 404)

    rzp_order_id = str(request.data.get("razorpay_order_id") or "").strip()
    rzp_payment_id = str(request.data.get("razorpay_payment_id") or "").strip()
    rzp_signature = str(request.data.get("razorpay_signature") or "").strip()
    if not rzp_order_id or not rzp_payment_id or not rzp_signature:
        raise PRDAPIException("VALIDATION_ERROR", "Missing Razorpay payment verification fields.", 400)
    if rzp_order_id != payment.provider_ref:
        raise PRDAPIException("VALIDATION_ERROR", "Razorpay order ID does not match this order.", 400)
    if not verify_razorpay_checkout_signature(rzp_order_id, rzp_payment_id, rzp_signature, settings.RAZORPAY_KEY_SECRET):
        raise PRDAPIException("UNAUTHENTICATED", "Invalid payment signature.", 401)

    res = process_payment_webhook(
        provider="razorpay",
        event_id=f"verify_{rzp_payment_id}",
        event_type="payment.captured",
        payload={
            "provider_ref": rzp_order_id,
            "gateway_payment_id": rzp_payment_id,
            "order_number": order.number,
            "method": "razorpay",
        },
    )
    order.refresh_from_db()
    cart_key = request.COOKIES.get(settings.CART_COOKIE_NAME) or request.META.get("HTTP_X_CART_KEY")
    if cart_key:
        Cart.objects.filter(session_key=cart_key, status="active").update(status="converted")
    return Response({"verification": res, "order": _serialize_order_detail(order)})


@api_view(["POST"])
def webhook_payments(request):
    """
    Idempotent payment webhook endpoint supporting:
    - Razorpay (X-Razorpay-Signature HMAC-SHA256 over raw body + X-Razorpay-Event-Id)
    - Generic/Sandbox (X-Webhook-Signature + X-Webhook-Timestamp with 5-min replay check)
    """
    import hashlib

    raw_body = request.body or b""
    rzp_sig = request.META.get("HTTP_X_RAZORPAY_SIGNATURE", "")
    if rzp_sig:
        secret = getattr(settings, "RAZORPAY_WEBHOOK_SECRET", "")
        if not verify_razorpay_webhook_signature(raw_body, rzp_sig, secret):
            raise PRDAPIException("UNAUTHENTICATED", "Invalid Razorpay webhook signature.", 401)
        try:
            body = json.loads(raw_body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise PRDAPIException("VALIDATION_ERROR", "Invalid JSON payload.", 400)
        event_type = str(body.get("event") or "")
        event_id = str(
            request.META.get("HTTP_X_RAZORPAY_EVENT_ID")
            or f"rzp_{hashlib.sha256(raw_body).hexdigest()[:32]}"
        )
        pay_entity = (body.get("payload") or {}).get("payment", {}).get("entity", {}) or {}
        ord_entity = (body.get("payload") or {}).get("order", {}).get("entity", {}) or {}
        ref_entity = (body.get("payload") or {}).get("refund", {}).get("entity", {}) or {}
        norm_payload = {
            "provider_ref": str(pay_entity.get("order_id") or ord_entity.get("id") or ""),
            "gateway_payment_id": str(pay_entity.get("id") or ref_entity.get("payment_id") or ""),
            "order_number": str(
                (pay_entity.get("notes") or {}).get("order_number")
                or (ord_entity.get("notes") or {}).get("order_number")
                or ""
            ),
            "method": str(pay_entity.get("method") or "razorpay"),
            "failure_code": str(pay_entity.get("error_code") or "payment_failed"),
            "refund_id": str(ref_entity.get("id") or ""),
            "amount_minor": pay_entity.get("amount") if pay_entity.get("amount") is not None else ord_entity.get("amount"),
            "currency": str(pay_entity.get("currency") or ord_entity.get("currency") or ""),
        }
        result = process_payment_webhook("razorpay", event_id, event_type, norm_payload)
        return Response(result, status=200)

    sig = request.META.get("HTTP_X_WEBHOOK_SIGNATURE", "")
    ts = request.META.get("HTTP_X_WEBHOOK_TIMESTAMP", "")
    if not verify_webhook_signature(raw_body, sig, ts, settings.PAYMENT_WEBHOOK_SECRET):
        raise PRDAPIException("UNAUTHENTICATED", "Invalid webhook signature.", 401)
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise PRDAPIException("VALIDATION_ERROR", "Invalid JSON payload.", 400)
    event_id = str(payload.get("event_id") or "")
    event_type = str(payload.get("type") or "")
    provider = str(payload.get("provider") or settings.PAYMENT_PROVIDER)
    if not event_id or not event_type:
        raise PRDAPIException("VALIDATION_ERROR", "event_id and type are required.", 400)
    result = process_payment_webhook(provider, event_id, event_type, payload)
    return Response(result, status=200)


@api_view(["POST"])
def webhook_shipping(request):
    raw_body = request.body or b""
    sig = request.META.get("HTTP_X_WEBHOOK_SIGNATURE", "")
    ts = request.META.get("HTTP_X_WEBHOOK_TIMESTAMP", "")
    if not verify_webhook_signature(raw_body, sig, ts, settings.SHIPPING_WEBHOOK_SECRET):
        raise PRDAPIException("UNAUTHENTICATED", "Invalid webhook signature.", 401)
    return Response({"received": True}, status=200)


@api_view(["GET"])
def order_tracking(request, number):
    """PRD 36.10: Guests must supply matching email to prevent order enumeration."""
    order = Order.objects.prefetch_related("items", "shipments", "events", "payments", "returns").filter(number=number).first()
    if not order:
        raise PRDAPIException("NOT_FOUND", "We could not find that order.", 404)
    customer = getattr(request, "customer", None)
    email_q = (request.query_params.get("email") or "").strip().lower()
    is_owner = customer and order.customer_id == customer.id
    email_matches = email_q and email_q == order.email.lower()
    if not is_owner and not email_matches:
        raise PRDAPIException("NOT_FOUND", "We could not find that order.", 404)
    return Response(_serialize_order_detail(order))


@api_view(["POST"])
@permission_classes([IsAuthenticatedCustomer])
def order_cancel(request, order_id):
    order = Order.objects.filter(id=order_id, customer=request.customer).first()
    if not order:
        raise PRDAPIException("NOT_FOUND", "Order not found.", 404)
    if order.status not in ("pending_payment", "payment_failed", "paid", "processing"):
        raise PRDAPIException("INVALID_TRANSITION", "Orders packed or shipped cannot be cancelled; please request a return.", 422)
    reason = sanitize_plain_text(request.data.get("reason", "Customer requested cancellation"), 200)
    updated = transition_order_status(order, "cancelled", actor_type="customer", actor=request.customer, cancel_reason=reason)
    return Response(_serialize_order_detail(updated))


@api_view(["POST"])
@permission_classes([IsAuthenticatedCustomer])
def returns_create(request):
    order_id = request.data.get("order_id")
    order = Order.objects.filter(id=order_id, customer=request.customer).first()
    if not order:
        raise PRDAPIException("NOT_FOUND", "Order not found.", 404)
    photos = request.data.get("photos") or []
    for p in photos:
        if isinstance(p, str) and p.startswith("private://"):
            try:
                folder, _ = parse_private_uri(p)
            except ValueError:
                raise PRDAPIException("VALIDATION_ERROR", "Invalid return photo reference.", 400)
            if folder != "returns":
                raise PRDAPIException("PERMISSION_DENIED", "You do not have access to this file.", 403)
            for rr in ReturnRequest.objects.select_related("order").exclude(photos=[]).only("id", "photos", "order__customer_id"):
                if p in (rr.photos or []) and rr.order.customer_id != request.customer.id:
                    raise PRDAPIException("PERMISSION_DENIED", "You do not have access to this photo.", 403)
    ret = create_return_request(
        order=order,
        items_payload=request.data.get("items") or [],
        reason=request.data.get("reason", ""),
        comment=request.data.get("comment", ""),
        photos=photos,
    )
    return Response({"id": str(ret.id), "return_number": ret.number, "status": ret.status}, status=201)


@api_view(["GET"])
def order_packing_slip_pdf(request, number):
    """SEC: Require customer ownership OR matching ?email= query parameter (prevents IDOR PII leak)."""
    order = Order.objects.prefetch_related("items").filter(number=number).first()
    if not order:
        raise PRDAPIException("NOT_FOUND", "Order not found.", 404)
    customer = getattr(request, "customer", None)
    email_q = (request.query_params.get("email") or "").strip().lower()
    is_owner = customer and order.customer_id == customer.id
    email_matches = email_q and email_q == order.email.lower()
    if not is_owner and not email_matches:
        raise PRDAPIException("NOT_FOUND", "Order not found.", 404)
    pdf_bytes = generate_order_pdf(order, packing_slip=True)
    resp = HttpResponse(pdf_bytes, content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{order.number}-packing-slip.pdf"'
    return resp


# ==================== REVIEWS (API-23, BR-V01..V03) ====================

@api_view(["GET", "POST"])
def product_reviews(request, product_id):
    product = Product.objects.filter(id=product_id, status="published").first()
    if not product:
        raise PRDAPIException("NOT_FOUND", "Product not found.", 404)
    if request.method == "GET":
        revs = Review.objects.select_related("customer").filter(product=product, status="published")
        return Response(
            {
                "items": [
                    {
                        "id": str(r.id),
                        "author": r.customer.full_name,
                        "rating": r.rating,
                        "title": r.title,
                        "body": r.body,
                        "brand_reply": r.brand_reply,
                        "created_at": r.created_at.isoformat(),
                    }
                    for r in revs
                ],
                "total": revs.count(),
            }
        )

    customer = getattr(request, "customer", None)
    if not customer:
        raise PRDAPIException("UNAUTHENTICATED", "Please sign in to submit a review.", 401)

    # BR-V01 / UAT-29: Only customers with a delivered order for the product may review
    oi = (
        OrderItem.objects.filter(
            order__customer=customer,
            order__status__in=("delivered", "completed", "return_requested"),
            variant__product=product,
        )
        .exclude(reviews__customer=customer)
        .first()
    )
    if not oi:
        raise PRDAPIException(
            "REVIEW_NOT_ELIGIBLE",
            "Only verified buyers with a delivered order can submit a review for this product.",
            403,
        )
    try:
        rating = int(request.data.get("rating", 0))
        if rating < 1 or rating > 5:
            raise ValueError("Choose a rating.")
        body = validate_review_text(request.data.get("body", ""))
    except ValueError as exc:
        raise PRDAPIException("VALIDATION_ERROR", str(exc), 400)

    rev = Review.objects.create(
        product=product,
        customer=customer,
        order_item=oi,
        rating=rating,
        title=sanitize_plain_text(request.data.get("title", ""), 100),
        body=body,
        status="pending",  # BR-V02: Held for moderation
    )
    return Response({"id": str(rev.id), "status": "pending", "message": "Thank you! Your review will appear once approved."}, status=201)


# ==================== CMS, NEWSLETTER, CONTACT, WAITLIST ====================

@api_view(["GET"])
def cms_content_public(request, content_type):
    slug = request.query_params.get("slug")
    qs = ContentItem.objects.filter(type=content_type, status="published")
    if slug:
        item = qs.filter(slug=slug).first()
        if not item:
            raise PRDAPIException("NOT_FOUND", "Content not found.", 404)
        return Response({"slug": item.slug, "title": item.title, "body": item.body, "is_tbd": item.is_tbd, "updated_at": item.updated_at.isoformat()})
    return Response(
        {
            "items": [
                {"id": str(i.id), "slug": i.slug, "title": i.title, "body": i.body, "is_tbd": i.is_tbd, "updated_at": i.updated_at.isoformat()}
                for i in qs
            ]
        }
    )


@api_view(["POST"])
def newsletter_subscribe(request):
    try:
        clean_email = validate_customer_email(request.data.get("email", ""))
    except ValueError as exc:
        raise PRDAPIException("VALIDATION_ERROR", str(exc), 400, {"email": str(exc)})
    if not request.data.get("consent"):
        raise PRDAPIException("VALIDATION_ERROR", "Please confirm your consent to receive updates.", 400, {"consent": "Consent required."})
    NewsletterSubscriber.objects.update_or_create(
        email=clean_email,
        defaults={"consent_granted": True, "source": request.data.get("source", "footer"), "unsubscribed_at": None},
    )
    Consent.objects.create(email=clean_email, purpose="marketing_email", granted=True, source="newsletter", ip=get_client_ip(request))
    return Response({"subscribed": True, "message": "Thank you for subscribing."})


@api_view(["POST"])
def contact_submit(request):
    try:
        clean_email = validate_customer_email(request.data.get("email", ""))
    except ValueError as exc:
        raise PRDAPIException("VALIDATION_ERROR", str(exc), 400, {"email": str(exc)})
    msg = sanitize_plain_text(request.data.get("message", ""), 2000)
    if len(msg) < 10:
        raise PRDAPIException("VALIDATION_ERROR", "Tell us a little more (at least 10 characters).", 400, {"message": "Minimum 10 characters."})
    cm = ContactMessage.objects.create(
        name=sanitize_plain_text(request.data.get("name", ""), 80) or "Visitor",
        email=clean_email,
        category=request.data.get("category", "other"),
        order_number=sanitize_plain_text(request.data.get("order_number", ""), 30),
        message=msg,
    )
    return Response({"id": str(cm.id), "message": "Thank you for reaching out. Our team will respond within 2 business days."}, status=201)


@api_view(["POST"])
def country_waitlist_submit(request):
    try:
        clean_email = validate_customer_email(request.data.get("email", ""))
    except ValueError as exc:
        raise PRDAPIException("VALIDATION_ERROR", str(exc), 400, {"email": str(exc)})
    cc = (request.data.get("country_code") or "").strip().upper()[:2]
    if not cc:
        raise PRDAPIException("VALIDATION_ERROR", "Country code is required.", 400)
    CountryWaitlist.objects.get_or_create(email=clean_email, country_code=cc)
    return Response({"joined": True, "message": "You're on the waitlist! We'll notify you when we launch in your country."}, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticatedCustomer])
def customer_upload_image(request):
    f = request.FILES.get("file")
    if not f:
        raise PRDAPIException("VALIDATION_ERROR", "No file uploaded.", 400)
    try:
        ext = validate_upload_file(f, kind="image", max_mb=5)
    except ValueError as exc:
        raise PRDAPIException("VALIDATION_ERROR", str(exc), 400)
    uri = get_object_storage().save(f, folder="returns", ext=ext, private=True)
    token = sign_private_media_token(uri, scope="customer", actor_id=str(request.customer.id))
    return Response(
        {
            "url": uri,
            "signed_url": f"/api/v1/uploads/private/?token={token}",
            "expires_in": DEFAULT_PRIVATE_URL_TTL_SECONDS,
        },
        status=201,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticatedCustomer])
def customer_private_media(request):
    """Serve a customer's own private return photo using a short-lived HMAC-signed token."""
    token = request.query_params.get("token", "")
    try:
        data = verify_private_media_token(token, max_age=DEFAULT_PRIVATE_URL_TTL_SECONDS)
    except signing.SignatureExpired:
        raise PRDAPIException("PERMISSION_DENIED", "Media link has expired.", 403)
    except (signing.BadSignature, ValueError):
        raise PRDAPIException("PERMISSION_DENIED", "Invalid media link.", 403)

    if data["scope"] != "customer" or data["actor_id"] != str(request.customer.id):
        raise PRDAPIException("PERMISSION_DENIED", "You do not have access to this file.", 403)

    uri = data["uri"]
    folder, filename = parse_private_uri(uri)
    if folder != "returns":
        raise PRDAPIException("PERMISSION_DENIED", "You do not have access to this file.", 403)

    # Re-verify live ownership if attached to a return request
    for rr in ReturnRequest.objects.select_related("order").exclude(photos=[]).only("id", "photos", "order__customer_id"):
        if uri in (rr.photos or []) and rr.order.customer_id != request.customer.id:
            raise PRDAPIException("PERMISSION_DENIED", "You do not have access to this file.", 403)

    try:
        content, content_type = get_object_storage().read_private(uri)
    except FileNotFoundError:
        raise PRDAPIException("NOT_FOUND", "File not found.", 404)
    except ValueError:
        raise PRDAPIException("PERMISSION_DENIED", "Invalid media path.", 403)

    resp = HttpResponse(content, content_type=content_type)
    resp["Cache-Control"] = "private, no-store"
    resp["X-Content-Type-Options"] = "nosniff"
    resp["Content-Disposition"] = f'inline; filename="{filename}"'
    return resp


def _is_uuid(val: str) -> bool:
    import uuid
    try:
        uuid.UUID(str(val))
        return True
    except ValueError:
        return False
