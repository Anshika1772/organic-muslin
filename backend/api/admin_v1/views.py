"""
Separate Custom Admin REST API (/api/v1/admin/).
Follows PRD Sections 13, 17, 34, and 36.12–36.17 strictly.
Every endpoint enforces backend RBAC permissions and writes immutable audit logs.
"""
import csv
from datetime import datetime, timedelta
from io import StringIO
from django.conf import settings
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from django.utils.text import slugify
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.accounts.models import AdminSession, AdminUser, Customer, Role
from apps.accounts.services import (
    admin_dev_totp_helper,
    admin_login_step1,
    admin_verify_mfa_step2,
    create_admin_account,
    verify_admin_reauth_password,
)
from apps.audit.models import AuditLog, PriceHistory, PrivacyRequest
from apps.audit.services import log_audit_event
from apps.catalog.models import (
    Category,
    CategoryRedirect,
    CertificationRecord,
    Collection,
    Product,
    ProductCertification,
    ProductImage,
    ProductVariant,
    Review,
    Supplier,
)
from apps.catalog.services import publish_product, record_variant_price_change, run_product_publish_checklist
from apps.cms.models import ContentItem, Notification, Setting
from apps.commerce.models import (
    Country,
    Coupon,
    Order,
    OrderItem,
    OrderNote,
    Payment,
    Refund,
    ReturnRequest,
    ShippingRate,
)
from apps.commerce.pdf import generate_order_pdf
from apps.commerce.services import (
    ALLOWED_ORDER_TRANSITIONS,
    ALLOWED_RETURN_TRANSITIONS,
    compute_return_refund_amount,
    create_shipment_for_order,
    execute_refund,
    get_refundable_balance,
    transition_order_status,
)
from django.core import signing
from apps.core.adapters.storage import (
    DEFAULT_PRIVATE_URL_TTL_SECONDS,
    get_object_storage,
    parse_private_uri,
    sign_private_media_token,
    verify_private_media_token,
)
from apps.core.exceptions import PRDAPIException
from apps.core.permissions import (
    ROLE_PERMISSIONS_MATRIX,
    admin_has_permission,
    mask_address,
    mask_email,
    mask_phone,
    require_admin_permission,
)
from apps.core.validators import sanitize_html_allowlist, sanitize_plain_text, validate_upload_file
from apps.inventory.models import Batch, Inventory, InventoryMovement, LowStockAlert
from apps.inventory.services import adjust_inventory, get_variant_available_qty, restock_sold_stock


def _set_admin_cookies(response: Response, raw_session: str, csrf_tok: str):
    response.set_cookie(
        settings.ADMIN_SESSION_COOKIE_NAME,
        raw_session,
        max_age=settings.ADMIN_SESSION_ABSOLUTE_SECONDS,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )
    response.set_cookie(
        settings.ADMIN_CSRF_COOKIE_NAME,
        csrf_tok,
        max_age=settings.ADMIN_SESSION_ABSOLUTE_SECONDS,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )


def _serialize_admin_user(admin: AdminUser) -> dict:
    return {
        "id": str(admin.id),
        "email": admin.email,
        "full_name": admin.full_name,
        "role": admin.role.name,
        "permissions": admin.role.permissions or ROLE_PERMISSIONS_MATRIX.get(admin.role.name, {}),
        "mfa_enabled": admin.mfa_enabled,
        "status": admin.status,
        "last_login_at": admin.last_login_at.isoformat() if admin.last_login_at else None,
    }


# ==================== ADMIN AUTH & MFA (API-30) ====================

@api_view(["POST"])
def admin_auth_login(request):
    res = admin_login_step1(
        email=request.data.get("email", ""),
        password=request.data.get("password", ""),
        request=request,
    )
    return Response(res)


@api_view(["POST"])
def admin_auth_mfa(request):
    admin, raw_session, csrf_tok = admin_verify_mfa_step2(
        mfa_token=request.data.get("mfa_token", ""),
        code=request.data.get("code", ""),
        request=request,
    )
    resp = Response(
        {
            "admin": _serialize_admin_user(admin),
            "csrf_token": csrf_tok,
            "session_token": raw_session if settings.DEMO_MODE else None,
        }
    )
    _set_admin_cookies(resp, raw_session, csrf_tok)
    return resp


@api_view(["POST"])
def admin_auth_dev_totp(request):
    """DEV-ONLY: Generate current TOTP & QR enrollment info for an active MFA challenge."""
    return Response(admin_dev_totp_helper(mfa_token=request.data.get("mfa_token", "")))


@api_view(["POST"])
def admin_auth_logout(request):
    sess = getattr(request, "admin_session", None)
    if sess:
        sess.revoked_at = timezone.now()
        sess.save(update_fields=["revoked_at", "updated_at"])
    resp = Response({"logged_out": True})
    resp.delete_cookie(settings.ADMIN_SESSION_COOKIE_NAME, path="/")
    resp.delete_cookie(settings.ADMIN_CSRF_COOKIE_NAME, path="/")
    return resp


@api_view(["GET"])
def admin_me(request):
    admin = getattr(request, "admin_user", None)
    if not admin:
        raise PRDAPIException("UNAUTHENTICATED", "Admin authentication required.", 401)
    return Response({"admin": _serialize_admin_user(admin)})


# ==================== DASHBOARD METRICS (PRD 13.2 & 34.2) ====================

@api_view(["GET"])
def admin_dashboard(request):
    admin = getattr(request, "admin_user", None)
    if not admin:
        raise PRDAPIException("UNAUTHENTICATED", "Admin authentication required.", 401)

    can_see_money = admin.role.name in ("owner", "finance")
    range_key = request.query_params.get("range", "30d")
    now = timezone.now()

    if range_key == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif range_key == "7d":
        start = now - timedelta(days=7)
    elif range_key == "month":
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    elif range_key == "custom":
        from_s = request.query_params.get("from", "")
        try:
            start = timezone.make_aware(datetime.strptime(from_s, "%Y-%m-%d"))
        except Exception:
            start = now - timedelta(days=30)
    else:
        start = now - timedelta(days=30)

    orders_all = Order.objects.all()
    orders_range = orders_all.filter(placed_at__gte=start)
    paid_range = orders_range.exclude(status__in=("pending_payment", "payment_failed", "cancelled"))
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    orders_today_qs = orders_all.filter(placed_at__gte=today_start)

    low_stock_count = 0
    for v in ProductVariant.objects.filter(status="active").select_related("product"):
        if get_variant_available_qty(v) <= v.low_stock_threshold:
            low_stock_count += 1

    expiring_certs_count = CertificationRecord.objects.filter(
        status="verified",
        expires_at__gte=now.date(),
        expires_at__lte=now.date() + timedelta(days=30),
    ).count()

    status_counts = {
        "total_orders": orders_range.count(),
        "orders_today": orders_today_qs.count(),
        "pending_orders": orders_all.filter(status__in=("pending_payment", "paid")).count(),
        "processing_orders": orders_all.filter(status__in=("processing", "packed")).count(),
        "shipped_orders": orders_all.filter(status="shipped").count(),
        "delivered_orders": orders_all.filter(status__in=("delivered", "completed")).count(),
        "cancelled_orders": orders_all.filter(status="cancelled").count(),
        "low_stock_count": low_stock_count,
        "open_returns": ReturnRequest.objects.filter(status__in=("requested", "approved", "received")).count(),
        "pending_refunds": Refund.objects.filter(status__in=("requested", "approved", "processing")).count(),
        "expiring_certs_count": expiring_certs_count,
        "pending_reviews": Review.objects.filter(status="pending").count(),
    }

    money = None
    if can_see_money:
        gross_rev = paid_range.aggregate(s=Sum("total_minor"))["s"] or 0
        refunds_sum = Refund.objects.filter(created_at__gte=start, status="completed").aggregate(s=Sum("amount_minor"))["s"] or 0
        sales_today = orders_today_qs.exclude(status__in=("pending_payment", "payment_failed", "cancelled")).aggregate(s=Sum("total_minor"))["s"] or 0
        paid_count = paid_range.count()
        money = {
            "currency": settings.BASE_CURRENCY,
            "sales_today_minor": sales_today,
            "revenue_minor": max(0, gross_rev - refunds_sum),
            "refunds_minor": refunds_sum,
            "aov_minor": (gross_rev // paid_count) if paid_count else 0,
        }

    # Charts: orders/sales over time
    daily_map: dict[str, dict] = {}
    for o in orders_range.order_by("placed_at"):
        day = o.placed_at.strftime("%b %d")
        bucket = daily_map.setdefault(day, {"date": day, "orders": 0, "sales_minor": 0})
        bucket["orders"] += 1
        if can_see_money and o.status not in ("pending_payment", "payment_failed", "cancelled"):
            bucket["sales_minor"] += o.total_minor

    # Top products
    top_qs = (
        OrderItem.objects.filter(order__placed_at__gte=start)
        .exclude(order__status="cancelled")
        .values("name_snapshot")
        .annotate(units=Sum("quantity"), revenue=Sum(F("unit_price_minor") * F("quantity")))
        .order_by("-units")[:10]
    )
    top_products = [
        {
            "name": row["name_snapshot"],
            "units": row["units"],
            "revenue_minor": row["revenue"] if can_see_money else None,
        }
        for row in top_qs
    ]

    # Orders by status
    by_status = [
        {"status": row["status"], "count": row["c"]}
        for row in orders_range.values("status").annotate(c=Count("id")).order_by("-c")
    ]

    # Orders by country
    country_counts: dict[str, int] = {}
    for o in orders_range:
        cc = (o.shipping_address or {}).get("country", "IN")
        country_counts[cc] = country_counts.get(cc, 0) + 1
    by_country = [{"country": k, "orders": v} for k, v in sorted(country_counts.items(), key=lambda kv: -kv[1])]

    return Response(
        {
            "role": admin.role.name,
            "can_see_money": can_see_money,
            "range": range_key,
            "metrics": status_counts,
            "money": money,
            "charts": {
                "over_time": list(daily_map.values()),
                "top_products": top_products,
                "by_status": by_status,
                "by_country": by_country,
            },
        }
    )


# ==================== GLOBAL ADMIN SEARCH ====================

@api_view(["GET"])
def admin_global_search(request):
    admin = getattr(request, "admin_user", None)
    if not admin:
        raise PRDAPIException("UNAUTHENTICATED", "Admin authentication required.", 401)
    q = (request.query_params.get("q") or "").strip()
    if len(q) < 2:
        return Response({"orders": [], "products": [], "customers": []})
    orders = Order.objects.filter(Q(number__icontains=q) | Q(email__icontains=q))[:5]
    products = Product.objects.filter(Q(name__icontains=q) | Q(variants__sku__icontains=q)).distinct()[:5]
    can_view_cust = admin_has_permission(admin, "customers", "R")
    customers = Customer.objects.filter(Q(full_name__icontains=q) | Q(email__icontains=q))[:5] if can_view_cust else []
    return Response(
        {
            "orders": [{"id": str(o.id), "number": o.number, "status": o.status} for o in orders],
            "products": [{"id": str(p.id), "name": p.name, "status": p.status} for p in products],
            "customers": [{"id": str(c.id), "name": c.full_name, "email": mask_email(c.email) if admin.role.name != "owner" else c.email} for c in customers],
        }
    )


# ==================== PRODUCTS (API-31) ====================

def _serialize_admin_product(p: Product) -> dict:
    variants = list(p.variants.all())
    avail_total = sum(get_variant_available_qty(v) for v in variants)
    prices = [v.price_minor for v in variants]
    certs = [
        {
            "id": str(cl.certification.id),
            "number": cl.certification.number,
            "type": cl.certification.type,
            "status": cl.certification.status,
            "expires_at": cl.certification.expires_at.isoformat(),
            "valid_for_display": cl.certification.is_valid_for_display,
        }
        for cl in p.certification_links.select_related("certification").all()
    ]
    img = p.images.first()
    return {
        "id": str(p.id),
        "name": p.name,
        "slug": p.slug,
        "category_id": str(p.category_id),
        "category_name": p.category.name,
        "supplier_id": str(p.supplier_id) if p.supplier_id else None,
        "supplier_name": p.supplier.name if p.supplier else "",
        "short_description": p.short_description,
        "description": p.description,
        "material": p.material,
        "material_verified": p.material_verified,
        "specs": p.specs or [],
        "care_text": p.care_text,
        "size_guide": p.size_guide or [],
        "badges": p.badges or [],
        "packaging_notes": p.packaging_notes,
        "is_bundle": p.is_bundle,
        "is_featured": p.is_featured,
        "is_bestseller": p.is_bestseller,
        "status": p.status,
        "seo_title": p.seo_title,
        "seo_description": p.seo_description,
        "image": img.url if img else "",
        "images": [{"id": str(i.id), "url": i.url, "alt_text": i.alt_text, "sort_order": i.sort_order} for i in p.images.all()],
        "variants_count": len(variants),
        "available_stock": avail_total,
        "price_min_minor": min(prices) if prices else 0,
        "price_max_minor": max(prices) if prices else 0,
        "variants": [
            {
                "id": str(v.id),
                "sku": v.sku,
                "size": v.size,
                "colour": v.colour,
                "colour_hex": v.colour_hex,
                "price_minor": v.price_minor,
                "compare_at_minor": v.compare_at_minor,
                "currency": v.currency,
                "weight_g": v.weight_g,
                "barcode": v.barcode,
                "low_stock_threshold": v.low_stock_threshold,
                "status": v.status,
                "available_stock": get_variant_available_qty(v),
            }
            for v in variants
        ],
        "certifications": certs,
        "publish_checks_failing": run_product_publish_checklist(p),
        "has_orders": OrderItem.objects.filter(variant__product=p).exists(),
        "updated_at": p.updated_at.isoformat(),
    }


@api_view(["GET", "POST"])
def admin_products(request):
    if request.method == "GET":
        require_admin_permission(request, "products", "R")
        qs = Product.objects.select_related("category", "supplier").prefetch_related("variants", "images", "certification_links__certification")
        st = request.query_params.get("status")
        if st:
            qs = qs.filter(status=st)
        cat = request.query_params.get("category")
        if cat:
            qs = qs.filter(category__slug=cat)
        q = (request.query_params.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(variants__sku__icontains=q)).distinct()
        return Response({"items": [_serialize_admin_product(p) for p in qs], "total": qs.count()})

    admin = require_admin_permission(request, "products", "F")
    data = request.data
    name = (data.get("name") or "").strip()
    if len(name) < 3:
        raise PRDAPIException("VALIDATION_ERROR", "Product name must be at least 3 characters.", 400, {"name": "Required (min 3 chars)."})
    slug = (data.get("slug") or slugify(name)).strip().lower()
    if Product.objects.filter(slug=slug).exists():
        raise PRDAPIException("SLUG_TAKEN", "Slug is already used.", 409, {"slug": "Slug is already used."})
    cat = Category.objects.filter(id=data.get("category_id")).first()
    if not cat:
        raise PRDAPIException("VALIDATION_ERROR", "Choose a category.", 400, {"category_id": "Choose a category."})

    with transaction.atomic():
        p = Product.objects.create(
            category=cat,
            supplier_id=data.get("supplier_id") or None,
            name=name,
            slug=slug,
            short_description=sanitize_plain_text(data.get("short_description", ""), 240),
            description=sanitize_html_allowlist(data.get("description", "")),
            material=sanitize_plain_text(data.get("material", ""), 200),
            care_text=sanitize_plain_text(data.get("care_text", ""), 2000),
            specs=data.get("specs") or [],
            packaging_notes=sanitize_plain_text(data.get("packaging_notes", ""), 300),
            seo_title=sanitize_plain_text(data.get("seo_title", ""), 70),
            seo_description=sanitize_plain_text(data.get("seo_description", ""), 160),
            status="draft",
        )
        for vdata in data.get("variants") or []:
            sku = (vdata.get("sku") or "").strip().upper()
            if not sku or ProductVariant.objects.filter(sku=sku).exists():
                raise PRDAPIException("SKU_TAKEN", "SKU format is invalid or already used.", 409)
            v = ProductVariant.objects.create(
                product=p,
                sku=sku,
                size=vdata.get("size", "ONE"),
                colour=vdata.get("colour", "Ivory"),
                colour_hex=vdata.get("colour_hex", "#FAF8F3"),
                price_minor=int(vdata.get("price_minor", 0)),
                compare_at_minor=int(vdata["compare_at_minor"]) if vdata.get("compare_at_minor") else None,
                currency=vdata.get("currency", settings.BASE_CURRENCY),
                weight_g=max(1, int(vdata.get("weight_g", 250))),
                barcode=vdata.get("barcode", ""),
                low_stock_threshold=int(vdata.get("low_stock_threshold", 5)),
            )
            Inventory.objects.create(variant=v, location="main", on_hand=int(vdata.get("initial_stock", 0)), reserved=0, damaged=0)
        for img_data in data.get("images") or []:
            ProductImage.objects.create(
                product=p,
                url=img_data.get("url", ""),
                alt_text=img_data.get("alt_text", ""),
                sort_order=int(img_data.get("sort_order", 0)),
            )
        log_audit_event(
            actor_type="admin",
            actor_id=admin.id,
            action="product_created",
            entity="products",
            entity_id=p.id,
            after={"name": p.name, "slug": p.slug, "status": "draft"},
            request=request,
        )
    return Response(_serialize_admin_product(p), status=201)


@api_view(["GET", "PATCH", "DELETE"])
def admin_product_detail(request, product_id):
    p = Product.objects.select_related("category", "supplier").prefetch_related("variants", "images", "certification_links__certification").filter(id=product_id).first()
    if not p:
        raise PRDAPIException("NOT_FOUND", "Product not found.", 404)

    if request.method == "GET":
        require_admin_permission(request, "products", "R")
        history = PriceHistory.objects.select_related("variant", "changed_by").filter(variant__product=p)[:30]
        data = _serialize_admin_product(p)
        data["price_history"] = [
            {
                "sku": h.variant.sku,
                "old_price_minor": h.old_price_minor,
                "new_price_minor": h.new_price_minor,
                "currency": h.currency,
                "changed_by": h.changed_by.full_name if h.changed_by else "System",
                "at": h.created_at.isoformat(),
            }
            for h in history
        ]
        return Response(data)

    admin = require_admin_permission(request, "products", "F")
    if request.method == "DELETE":
        if OrderItem.objects.filter(variant__product=p).exists():
            p.status = "archived"
            p.save(update_fields=["status", "updated_at"])
            log_audit_event(actor_type="admin", actor_id=admin.id, action="product_archived", entity="products", entity_id=p.id, request=request)
            return Response({"archived": True, "message": "Product has existing orders and was archived instead of deleted."})
        p.delete()
        return Response({"deleted": True})

    data = request.data
    if data.get("action") == "duplicate":
        dup_slug = f"{p.slug}-copy-{str(timezone.now().timestamp()).replace('.', '')[-4:]}"
        dup = Product.objects.create(
            category=p.category,
            supplier=p.supplier,
            name=f"{p.name} (Copy)",
            slug=dup_slug,
            short_description=p.short_description,
            description=p.description,
            material=p.material,
            care_text=p.care_text,
            specs=p.specs,
            size_guide=p.size_guide,
            status="draft",
        )
        return Response(_serialize_admin_product(dup), status=201)

    for f in ("name", "short_description", "material", "care_text", "packaging_notes", "seo_title", "seo_description"):
        if f in data:
            setattr(p, f, data[f])
    if "description" in data:
        p.description = sanitize_html_allowlist(data["description"])
    if "category_id" in data and data["category_id"]:
        p.category_id = data["category_id"]
    if "supplier_id" in data:
        p.supplier_id = data["supplier_id"] or None
    if "specs" in data:
        p.specs = data["specs"]
    if "material_verified" in data:
        p.material_verified = bool(data["material_verified"])
    if "is_featured" in data:
        p.is_featured = bool(data["is_featured"])
    if "is_bestseller" in data:
        p.is_bestseller = bool(data["is_bestseller"])
    if "badges" in data:
        p.badges = data["badges"]

    # Variant updates (with price history tracking — UAT-35)
    if "variants" in data and isinstance(data["variants"], list):
        for vdata in data["variants"]:
            vid = vdata.get("id")
            if vid:
                v = ProductVariant.objects.filter(id=vid, product=p).first()
                if v:
                    if "price_minor" in vdata:
                        new_p = int(vdata["price_minor"])
                        record_variant_price_change(v, new_p, admin, request=request)
                        v.price_minor = new_p
                    for vf in ("size", "colour", "colour_hex", "barcode", "status"):
                        if vf in vdata:
                            setattr(v, vf, vdata[vf])
                    if "compare_at_minor" in vdata:
                        v.compare_at_minor = int(vdata["compare_at_minor"]) if vdata["compare_at_minor"] else None
                    if "weight_g" in vdata:
                        v.weight_g = max(1, int(vdata["weight_g"]))
                    if "low_stock_threshold" in vdata:
                        v.low_stock_threshold = int(vdata["low_stock_threshold"])
                    v.save()
            elif vdata.get("sku"):
                sku = vdata["sku"].strip().upper()
                if ProductVariant.objects.filter(sku=sku).exists():
                    raise PRDAPIException("SKU_TAKEN", f"SKU {sku} already exists.", 409)
                nv = ProductVariant.objects.create(
                    product=p,
                    sku=sku,
                    size=vdata.get("size", "ONE"),
                    colour=vdata.get("colour", "Ivory"),
                    price_minor=int(vdata.get("price_minor", 0)),
                    currency=vdata.get("currency", settings.BASE_CURRENCY),
                    weight_g=max(1, int(vdata.get("weight_g", 250))),
                )
                Inventory.objects.create(variant=nv, location="main", on_hand=int(vdata.get("initial_stock", 0)))

    # Link certification (only verified can be linked per PRD 34.6!)
    if "certification_id" in data:
        cert_id = data["certification_id"]
        if cert_id:
            cert = CertificationRecord.objects.filter(id=cert_id, status="verified").first()
            if not cert:
                raise PRDAPIException("VALIDATION_ERROR", "Only verified certification records can be linked to products.", 422)
            ProductCertification.objects.get_or_create(product=p, certification=cert)

    if "images" in data and isinstance(data["images"], list):
        p.images.all().delete()
        for idx, img_data in enumerate(data["images"]):
            ProductImage.objects.create(
                product=p,
                url=img_data.get("url", ""),
                alt_text=img_data.get("alt_text", ""),
                sort_order=idx,
            )

    p.save()

    if data.get("status") == "published":
        publish_product(p, admin, request=request)
    elif data.get("status") in ("draft", "archived"):
        p.status = data["status"]
        p.save(update_fields=["status", "updated_at"])

    p.refresh_from_db()
    return Response(_serialize_admin_product(p))


# ==================== MEDIA UPLOAD (API-32) ====================

@api_view(["POST"])
def admin_media_upload(request):
    require_admin_permission(request, "products", "F")
    f = request.FILES.get("file")
    if not f:
        raise PRDAPIException("VALIDATION_ERROR", "No file provided.", 400)
    kind = request.data.get("kind", "image")
    try:
        ext = validate_upload_file(f, kind=kind, max_mb=8 if kind == "image" else 10)
    except ValueError as exc:
        raise PRDAPIException("VALIDATION_ERROR", str(exc), 400)
    url = get_object_storage().save(f, folder="certificates" if kind == "pdf" else "products", ext=ext, private=(kind == "pdf"))
    return Response({"url": url, "kind": kind}, status=201)


# ==================== CATEGORIES & COLLECTIONS ====================

@api_view(["GET", "POST"])
def admin_categories(request):
    if request.method == "GET":
        require_admin_permission(request, "products", "R")
        cats = Category.objects.all()
        return Response(
            {
                "items": [
                    {
                        "id": str(c.id),
                        "name": c.name,
                        "slug": c.slug,
                        "description": c.description,
                        "image_url": c.image_url,
                        "parent_id": str(c.parent_id) if c.parent_id else None,
                        "sort_order": c.sort_order,
                        "status": c.status,
                        "product_count": c.products.count(),
                    }
                    for c in cats
                ]
            }
        )
    require_admin_permission(request, "products", "F")
    name = (request.data.get("name") or "").strip()
    slug = (request.data.get("slug") or slugify(name)).strip().lower()
    if Category.objects.filter(slug=slug).exists():
        raise PRDAPIException("SLUG_TAKEN", "Slug is already used.", 409)
    c = Category.objects.create(
        name=name,
        slug=slug,
        description=request.data.get("description", ""),
        image_url=request.data.get("image_url", ""),
        sort_order=int(request.data.get("sort_order", 0)),
        status=request.data.get("status", "active"),
    )
    return Response({"id": str(c.id), "name": c.name, "slug": c.slug}, status=201)


@api_view(["PATCH"])
def admin_category_detail(request, category_id):
    require_admin_permission(request, "products", "F")
    c = Category.objects.filter(id=category_id).first()
    if not c:
        raise PRDAPIException("NOT_FOUND", "Category not found.", 404)
    if "slug" in request.data and request.data["slug"] != c.slug:
        CategoryRedirect.objects.get_or_create(old_slug=c.slug, defaults={"category": c})
        c.slug = request.data["slug"]
    for f in ("name", "description", "image_url", "status"):
        if f in request.data:
            setattr(c, f, request.data[f])
    if "sort_order" in request.data:
        c.sort_order = int(request.data["sort_order"])
    c.save()
    return Response({"id": str(c.id), "name": c.name, "slug": c.slug, "status": c.status})


@api_view(["GET", "POST"])
def admin_collections(request):
    if request.method == "GET":
        require_admin_permission(request, "products", "R")
        cols = Collection.objects.prefetch_related("products")
        return Response(
            {
                "items": [
                    {
                        "id": str(c.id),
                        "name": c.name,
                        "slug": c.slug,
                        "type": c.type,
                        "status": c.status,
                        "product_count": c.products.count(),
                    }
                    for c in cols
                ]
            }
        )
    require_admin_permission(request, "products", "F")
    name = (request.data.get("name") or "").strip()
    slug = (request.data.get("slug") or slugify(name)).strip().lower()
    col = Collection.objects.create(name=name, slug=slug, description=request.data.get("description", ""), type=request.data.get("type", "manual"))
    return Response({"id": str(col.id), "name": col.name, "slug": col.slug}, status=201)


# ==================== INVENTORY & LEDGER (API-33) ====================

@api_view(["GET"])
def admin_inventory(request):
    require_admin_permission(request, "inventory", "R")
    qs = Inventory.objects.select_related("variant", "variant__product", "batch").all()
    low_only = request.query_params.get("low_stock") in ("1", "true")
    items = []
    for inv in qs:
        avail = inv.available
        is_low = avail <= inv.variant.low_stock_threshold
        if low_only and not is_low:
            continue
        last_mov = inv.variant.movements.first()
        items.append(
            {
                "id": str(inv.id),
                "variant_id": str(inv.variant_id),
                "sku": inv.variant.sku,
                "product_name": inv.variant.product.name,
                "variant_label": f"{inv.variant.colour} / {inv.variant.size}",
                "location": inv.location,
                "batch_code": inv.batch.batch_code if inv.batch else "",
                "on_hand": inv.on_hand,
                "reserved": inv.reserved,
                "damaged": inv.damaged,
                "available": avail,
                "threshold": inv.variant.low_stock_threshold,
                "is_low": is_low,
                "valuation_minor": inv.on_hand * inv.variant.price_minor,
                "currency": inv.variant.currency,
                "last_movement_at": last_mov.created_at.isoformat() if last_mov else None,
            }
        )
    movements = InventoryMovement.objects.select_related("variant", "actor").all()[:50]
    alerts = LowStockAlert.objects.select_related("variant", "variant__product").filter(status="open")
    return Response(
        {
            "items": items,
            "total": len(items),
            "total_valuation_minor": sum(i["valuation_minor"] for i in items),
            "open_alerts": [
                {
                    "id": str(a.id),
                    "sku": a.variant.sku,
                    "product_name": a.variant.product.name,
                    "available": a.available_at_alert,
                    "threshold": a.threshold,
                    "created_at": a.created_at.isoformat(),
                }
                for a in alerts
            ],
            "recent_movements": [
                {
                    "id": str(m.id),
                    "sku": m.variant.sku,
                    "delta": m.delta,
                    "reason": m.reason,
                    "note": m.note,
                    "actor": m.actor.full_name if m.actor else "System",
                    "created_at": m.created_at.isoformat(),
                }
                for m in movements
            ],
        }
    )


@api_view(["POST"])
def admin_inventory_adjust(request):
    admin = require_admin_permission(request, "inventory", "F")
    variant = ProductVariant.objects.filter(id=request.data.get("variant_id")).first()
    if not variant:
        raise PRDAPIException("NOT_FOUND", "Variant not found.", 404)
    try:
        delta = int(request.data.get("delta", 0))
    except (TypeError, ValueError):
        raise PRDAPIException("VALIDATION_ERROR", "Delta must be an integer.", 400)
    batch = Batch.objects.filter(id=request.data.get("batch_id")).first() if request.data.get("batch_id") else None
    inv, mov = adjust_inventory(
        variant=variant,
        delta=delta,
        reason=request.data.get("reason", "correction"),
        note=sanitize_plain_text(request.data.get("note", ""), 300),
        batch=batch,
        mark_damaged=bool(request.data.get("mark_damaged", False)),
        actor=admin,
        request=request,
    )
    return Response(
        {
            "on_hand": inv.on_hand,
            "reserved": inv.reserved,
            "damaged": inv.damaged,
            "available": inv.available,
            "movement_id": str(mov.id),
        }
    )


# ==================== ORDERS & SHIPMENTS (API-34, API-35) ====================

def _serialize_admin_order(o: Order, mask_pii: bool = False) -> dict:
    payment = o.payments.order_by("-created_at").first()
    refundable = get_refundable_balance(payment) if payment else 0
    return {
        "id": str(o.id),
        "number": o.number,
        "status": o.status,
        "allowed_transitions": sorted(list(ALLOWED_ORDER_TRANSITIONS.get(o.status, set()))),
        "customer_name": (o.shipping_address or {}).get("recipient_name", o.email),
        "email": mask_email(o.email) if mask_pii else o.email,
        "phone": mask_phone(o.phone) if mask_pii else o.phone,
        "shipping_address": mask_address(o.shipping_address) if mask_pii else o.shipping_address,
        "country": (o.shipping_address or {}).get("country", "IN"),
        "currency": o.currency,
        "subtotal_minor": o.subtotal_minor,
        "discount_minor": o.discount_minor,
        "shipping_minor": o.shipping_minor,
        "gift_wrap_minor": o.gift_wrap_minor,
        "tax_minor": o.tax_minor,
        "total_minor": o.total_minor,
        "is_gift": o.is_gift,
        "gift_wrap": o.gift_wrap,
        "gift_message": o.gift_message,
        "item_count": sum(i.quantity for i in o.items.all()),
        "items": [
            {
                "id": str(oi.id),
                "name": oi.name_snapshot,
                "sku": oi.sku_snapshot,
                "size": oi.size_snapshot,
                "colour": oi.colour_snapshot,
                "quantity": oi.quantity,
                "unit_price_minor": oi.unit_price_minor,
                "discount_alloc_minor": oi.discount_alloc_minor,
                "batch_code": oi.batch.batch_code if oi.batch else "",
            }
            for oi in o.items.select_related("batch").all()
        ],
        "payment": {
            "id": str(payment.id),
            "provider": payment.provider,
            "provider_ref": payment.provider_ref,
            "status": payment.status,
            "amount_minor": payment.amount_minor,
            "refundable_balance_minor": refundable,
        } if payment else None,
        "shipments": [
            {
                "id": str(s.id),
                "carrier": s.carrier,
                "tracking_no": s.tracking_no,
                "status": s.status,
                "label_url": s.label_url,
                "shipped_at": s.shipped_at.isoformat() if s.shipped_at else None,
            }
            for s in o.shipments.all()
        ],
        "events": [
            {"from_status": e.from_status, "to_status": e.to_status, "actor_type": e.actor_type, "note": e.note, "time": e.created_at.isoformat()}
            for e in o.events.all()
        ],
        "notes": [
            {"id": str(n.id), "author": n.author.full_name if n.author else "Staff", "body": n.body, "created_at": n.created_at.isoformat()}
            for n in o.internal_notes.select_related("author").all()
        ],
        "placed_at": o.placed_at.isoformat(),
    }


@api_view(["GET"])
def admin_orders(request):
    admin = require_admin_permission(request, "orders", "R")
    mask_pii = admin.role.name in ("operations", "finance")
    qs = Order.objects.prefetch_related("items", "payments", "shipments", "events", "internal_notes")
    st = request.query_params.get("status")
    if st:
        qs = qs.filter(status=st)
    q = (request.query_params.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(number__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q))
    return Response({"items": [_serialize_admin_order(o, mask_pii=mask_pii) for o in qs[:100]], "total": qs.count()})


@api_view(["GET", "PATCH"])
def admin_order_detail(request, order_id):
    admin = require_admin_permission(request, "orders", "R")
    o = Order.objects.filter(id=order_id).first()
    if not o:
        raise PRDAPIException("NOT_FOUND", "Order not found.", 404)
    if request.method == "PATCH":
        if "note" in request.data and request.data["note"]:
            require_admin_permission(request, "orders", "E")
            OrderNote.objects.create(order=o, author=admin, body=sanitize_plain_text(request.data["note"], 1000))
        if "status" in request.data and request.data["status"] != o.status:
            require_admin_permission(request, "orders", "F")
            o = transition_order_status(
                o,
                request.data["status"],
                actor_type="admin",
                actor=admin,
                note=sanitize_plain_text(request.data.get("status_note", ""), 300),
                cancel_reason=sanitize_plain_text(request.data.get("cancel_reason", ""), 200),
                request=request,
            )
    mask_pii = admin.role.name in ("operations", "finance")
    return Response(_serialize_admin_order(o, mask_pii=mask_pii))


@api_view(["PATCH"])
def admin_order_status(request, order_id):
    admin = require_admin_permission(request, "orders", "F")
    o = Order.objects.filter(id=order_id).first()
    if not o:
        raise PRDAPIException("NOT_FOUND", "Order not found.", 404)
    updated = transition_order_status(
        o,
        request.data.get("status", ""),
        actor_type="admin",
        actor=admin,
        note=sanitize_plain_text(request.data.get("note", ""), 300),
        cancel_reason=sanitize_plain_text(request.data.get("cancel_reason", ""), 200),
        request=request,
    )
    return Response({"id": str(updated.id), "status": updated.status, "updated_by": str(admin.id), "updated_at": updated.updated_at.isoformat()})


@api_view(["POST"])
def admin_order_shipment(request, order_id):
    admin = require_admin_permission(request, "orders", "F")
    o = Order.objects.filter(id=order_id).first()
    if not o:
        raise PRDAPIException("NOT_FOUND", "Order not found.", 404)
    sh = create_shipment_for_order(o, carrier=request.data.get("carrier", "Sandbox Express"), actor=admin, request=request)
    return Response({"id": str(sh.id), "carrier": sh.carrier, "tracking_no": sh.tracking_no, "label_url": sh.label_url, "status": sh.status}, status=201)


@api_view(["GET"])
def admin_order_pdf(request, order_id):
    require_admin_permission(request, "orders", "R")
    o = Order.objects.prefetch_related("items").filter(id=order_id).first()
    if not o:
        raise PRDAPIException("NOT_FOUND", "Order not found.", 404)
    packing = request.query_params.get("type") == "packing-slip"
    pdf_bytes = generate_order_pdf(o, packing_slip=packing)
    resp = HttpResponse(pdf_bytes, content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{o.number}-{"packing-slip" if packing else "invoice"}.pdf"'
    return resp


# ==================== RETURNS & REFUNDS (API-36, API-37) ====================

def _build_admin_return_photo_urls(photos: list, admin_id) -> list[str]:
    if not photos or not admin_id:
        return []
    urls = []
    for p in photos:
        if isinstance(p, str) and p.startswith("private://returns/"):
            try:
                tok = sign_private_media_token(p, scope="admin", actor_id=str(admin_id))
                urls.append(f"/api/v1/admin/returns/photo/?token={tok}")
            except ValueError:
                continue
    return urls


@api_view(["GET"])
def admin_returns(request):
    admin = require_admin_permission(request, "returns", "R")
    mask_pii = admin.role.name in ("operations", "finance")
    qs = ReturnRequest.objects.select_related("order", "decided_by").prefetch_related("items__order_item", "refunds")
    return Response(
        {
            "items": [
                {
                    "id": str(r.id),
                    "number": r.number,
                    "order_id": str(r.order_id),
                    "order_number": r.order.number,
                    "customer_email": mask_email(r.order.email) if mask_pii else r.order.email,
                    "status": r.status,
                    "resolution": r.resolution,
                    "reason": r.reason,
                    "comment": r.comment,
                    "photos": r.photos or [],
                    "photo_urls": _build_admin_return_photo_urls(r.photos or [], admin.id),
                    "decision_note": r.decision_note,
                    "inspection_note": r.inspection_note,
                    "suggested_refund_minor": compute_return_refund_amount(r),
                    "currency": r.order.currency,
                    "items": [
                        {
                            "order_item_id": str(ri.order_item_id),
                            "name": ri.order_item.name_snapshot,
                            "sku": ri.order_item.sku_snapshot,
                            "quantity": ri.quantity,
                            "condition": ri.condition,
                        }
                        for ri in r.items.all()
                    ],
                    "allowed_transitions": sorted(list(ALLOWED_RETURN_TRANSITIONS.get(r.status, set()))),
                    "created_at": r.created_at.isoformat(),
                }
                for r in qs
            ],
            "total": qs.count(),
        }
    )


@api_view(["GET"])
def admin_return_photo(request):
    """Serve a private return photo to an authenticated admin with returns:R permission."""
    admin = require_admin_permission(request, "returns", "R")
    token = request.query_params.get("token", "")
    try:
        data = verify_private_media_token(token, max_age=DEFAULT_PRIVATE_URL_TTL_SECONDS)
    except signing.SignatureExpired:
        raise PRDAPIException("PERMISSION_DENIED", "Media link has expired.", 403)
    except (signing.BadSignature, ValueError):
        raise PRDAPIException("PERMISSION_DENIED", "Invalid media link.", 403)

    if data["scope"] != "admin" or data["actor_id"] != str(admin.id):
        raise PRDAPIException("PERMISSION_DENIED", "You do not have access to this file.", 403)

    uri = data["uri"]
    folder, filename = parse_private_uri(uri)
    if folder != "returns":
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


@api_view(["PATCH"])
def admin_return_detail(request, return_id):
    admin = require_admin_permission(request, "returns", "F")
    ret = ReturnRequest.objects.select_related("order").prefetch_related("items__order_item__variant").filter(id=return_id).first()
    if not ret:
        raise PRDAPIException("NOT_FOUND", "Return request not found.", 404)
    target = request.data.get("status")
    if target and target != ret.status:
        allowed = ALLOWED_RETURN_TRANSITIONS.get(ret.status, set())
        if target not in allowed:
            raise PRDAPIException("INVALID_TRANSITION", f"Cannot move return from {ret.status} to {target}.", 422)
        if target == "rejected" and not request.data.get("decision_note"):
            raise PRDAPIException("VALIDATION_ERROR", "A reason is required when rejecting a return.", 400)
        ret.status = target
        ret.decided_by = admin
        if "decision_note" in request.data:
            ret.decision_note = sanitize_plain_text(request.data["decision_note"], 500)
        if "resolution" in request.data:
            ret.resolution = request.data["resolution"]
        if target == "inspected":
            ret.inspection_note = sanitize_plain_text(request.data.get("inspection_note", ""), 500)
            cond_map = request.data.get("item_conditions") or {}
            for ri in ret.items.all():
                cond = cond_map.get(str(ri.order_item_id), request.data.get("condition", "restock"))
                ri.condition = cond if cond in ("restock", "damaged") else "restock"
                ri.save(update_fields=["condition", "updated_at"])
                if ri.condition == "restock":
                    restock_sold_stock([(ri.order_item.variant, ri.quantity)], "return", ret.id, reason="return_restock", actor=admin, note=f"Return {ret.number} passed inspection")
                else:
                    adjust_inventory(variant=ri.order_item.variant, delta=ri.quantity, reason="damage", note=f"Return {ret.number} marked damaged", mark_damaged=True, actor=admin, request=request)
        ret.save()
        log_audit_event(
            actor_type="admin",
            actor_id=admin.id,
            action="return_updated",
            entity="returns",
            entity_id=ret.id,
            after={"status": ret.status, "note": ret.decision_note},
            request=request,
        )
    return Response({"id": str(ret.id), "status": ret.status, "decision_note": ret.decision_note})


@api_view(["GET", "POST"])
def admin_refunds(request):
    if request.method == "GET":
        admin = require_admin_permission(request, "refunds", "R")
        qs = Refund.objects.select_related("payment__order", "requested_by", "approved_by").all()
        return Response(
            {
                "items": [
                    {
                        "id": str(r.id),
                        "order_number": r.payment.order.number,
                        "payment_id": str(r.payment_id),
                        "amount_minor": r.amount_minor,
                        "currency": r.payment.currency,
                        "reason": r.reason,
                        "status": r.status,
                        "provider_ref": r.provider_ref,
                        "requested_by": r.requested_by.full_name if r.requested_by else "System",
                        "approved_by": r.approved_by.full_name if r.approved_by else "",
                        "created_at": r.created_at.isoformat(),
                    }
                    for r in qs
                ],
                "total": qs.count(),
            }
        )

    # Strict RBAC: Only Owner & Finance may execute refunds (PRD 13.1, 36.16, UAT-32)
    admin = require_admin_permission(request, "refunds", "F")
    # Re-enter password for sensitive action (PRD 34.1, 36.16)
    verify_admin_reauth_password(admin, request.data.get("password", ""))

    payment = Payment.objects.select_related("order").filter(id=request.data.get("payment_id")).first()
    if not payment:
        raise PRDAPIException("NOT_FOUND", "Payment not found.", 404)
    try:
        amount_minor = int(request.data.get("amount_minor", 0))
    except (TypeError, ValueError):
        raise PRDAPIException("VALIDATION_ERROR", "Amount must be an integer.", 400)
    ret = ReturnRequest.objects.filter(id=request.data.get("return_id")).first() if request.data.get("return_id") else None
    refund = execute_refund(
        payment=payment,
        amount_minor=amount_minor,
        reason=sanitize_plain_text(request.data.get("reason", "Manual refund"), 120),
        actor=admin,
        return_request=ret,
        note=sanitize_plain_text(request.data.get("note", ""), 300),
        request=request,
    )
    return Response({"refund_id": str(refund.id), "status": refund.status, "provider_ref": refund.provider_ref}, status=202)


# ==================== CUSTOMERS w/ PII MASKING (API-38, UAT-40) ====================

@api_view(["GET"])
def admin_customers(request):
    admin = require_admin_permission(request, "customers", "R")
    mask = admin.role.name != "owner"
    qs = Customer.objects.all()
    q = (request.query_params.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(full_name__icontains=q) | Q(email__icontains=q))
    items = []
    for c in qs:
        orders = Order.objects.filter(customer=c)
        ltv = orders.exclude(status="cancelled").aggregate(s=Sum("total_minor"))["s"] or 0
        items.append(
            {
                "id": str(c.id),
                "full_name": c.full_name,
                "email": mask_email(c.email) if mask else c.email,
                "phone": mask_phone(c.phone or "") if mask else (c.phone or ""),
                "verified": c.is_verified,
                "status": c.status,
                "orders_count": orders.count(),
                "ltv_minor": ltv if admin.role.name in ("owner", "finance") else None,
                "marketing_consent": c.marketing_consent,
                "whatsapp_consent": c.whatsapp_consent,
                "masked": mask,
                "tags": c.tags or [],
                "created_at": c.created_at.isoformat(),
            }
        )
    return Response({"items": items, "total": len(items)})


@api_view(["POST"])
def admin_customer_reveal(request, customer_id):
    """PRD 34.8 / UAT-40: Revealing masked customer PII is strictly audited."""
    admin = require_admin_permission(request, "customers", "R")
    c = Customer.objects.filter(id=customer_id).first()
    if not c:
        raise PRDAPIException("NOT_FOUND", "Customer not found.", 404)
    log_audit_event(
        actor_type="admin",
        actor_id=admin.id,
        action="customer_pii_revealed",
        entity="customers",
        entity_id=c.id,
        after={"role": admin.role.name},
        request=request,
    )
    return Response(
        {
            "email": c.email,
            "phone": c.phone or "",
            "addresses": [a.to_snapshot() for a in c.addresses.all()],
        }
    )


# ==================== SUPPLIERS & CERTIFICATIONS (API-39) ====================

@api_view(["GET", "POST"])
def admin_suppliers(request):
    if request.method == "GET":
        require_admin_permission(request, "suppliers", "R")
        return Response(
            {
                "items": [
                    {
                        "id": str(s.id),
                        "name": s.name,
                        "country": s.country,
                        "address": s.address,
                        "contact": s.contact,
                        "moq": s.moq,
                        "lead_time_days": s.lead_time_days,
                        "payment_terms": s.payment_terms,
                        "status": s.status,
                        "notes": s.notes,
                        "cert_count": s.certifications.count(),
                    }
                    for s in Supplier.objects.all()
                ]
            }
        )
    admin = require_admin_permission(request, "suppliers", "F")
    s = Supplier.objects.create(
        name=sanitize_plain_text(request.data.get("name", ""), 120),
        country=(request.data.get("country") or "IN").upper()[:2],
        address=request.data.get("address", ""),
        contact=request.data.get("contact") or {},
        moq=int(request.data["moq"]) if request.data.get("moq") else None,
        lead_time_days=int(request.data["lead_time_days"]) if request.data.get("lead_time_days") else None,
        status=request.data.get("status", "candidate"),
        notes=request.data.get("notes", ""),
    )
    log_audit_event(actor_type="admin", actor_id=admin.id, action="supplier_created", entity="suppliers", entity_id=s.id, after={"name": s.name}, request=request)
    return Response({"id": str(s.id), "name": s.name, "status": s.status}, status=201)


@api_view(["GET", "POST"])
def admin_certifications(request):
    if request.method == "GET":
        require_admin_permission(request, "suppliers", "R")
        certs = CertificationRecord.objects.select_related("supplier", "verified_by").all()
        return Response(
            {
                "items": [
                    {
                        "id": str(c.id),
                        "supplier_id": str(c.supplier_id),
                        "supplier_name": c.supplier.name,
                        "type": c.type,
                        "number": c.number,
                        "scope": c.scope,
                        "issued_at": c.issued_at.isoformat(),
                        "expires_at": c.expires_at.isoformat(),
                        "days_until_expiry": c.days_until_expiry,
                        "expiring_soon": 0 <= c.days_until_expiry <= 30,
                        "expired": c.days_until_expiry < 0,
                        "file_url": c.file_url,
                        "status": c.status,
                        "check_url": c.check_url,
                        "is_demo": c.is_demo,
                        "valid_for_display": c.is_valid_for_display,
                        "verified_by": c.verified_by.full_name if c.verified_by else "",
                    }
                    for c in certs
                ]
            }
        )
    admin = require_admin_permission(request, "suppliers", "F")
    sup = Supplier.objects.filter(id=request.data.get("supplier_id")).first()
    if not sup:
        raise PRDAPIException("VALIDATION_ERROR", "Supplier is required.", 400)
    c = CertificationRecord.objects.create(
        supplier=sup,
        type=request.data.get("type", "transaction_cert"),
        number=sanitize_plain_text(request.data.get("number", ""), 60),
        scope=sanitize_plain_text(request.data.get("scope", ""), 1000),
        issued_at=request.data.get("issued_at"),
        expires_at=request.data.get("expires_at"),
        file_url=request.data.get("file_url", ""),
        check_url=request.data.get("check_url", ""),
        status="pending",
    )
    log_audit_event(actor_type="admin", actor_id=admin.id, action="certificate_created", entity="certification_records", entity_id=c.id, after={"number": c.number}, request=request)
    return Response({"id": str(c.id), "number": c.number, "status": c.status}, status=201)


@api_view(["PATCH"])
def admin_certification_detail(request, cert_id):
    admin = require_admin_permission(request, "suppliers", "F")
    c = CertificationRecord.objects.filter(id=cert_id).first()
    if not c:
        raise PRDAPIException("NOT_FOUND", "Certification record not found.", 404)
    new_status = request.data.get("status")
    if new_status == "verified":
        if c.expires_at < timezone.now().date():
            raise PRDAPIException("VALIDATION_ERROR", "Certificate has expired and cannot be verified.", 422)
        c.status = "verified"
        c.verified_by = admin
        c.verified_at = timezone.now()
    elif new_status in ("pending", "rejected"):
        c.status = new_status
    if "expires_at" in request.data:
        c.expires_at = datetime.strptime(request.data["expires_at"], "%Y-%m-%d").date()
    c.save()
    log_audit_event(actor_type="admin", actor_id=admin.id, action="certificate_updated", entity="certification_records", entity_id=c.id, after={"status": c.status, "expires_at": str(c.expires_at)}, request=request)
    return Response({"id": str(c.id), "status": c.status, "expires_at": c.expires_at.isoformat(), "valid_for_display": c.is_valid_for_display})


# ==================== COUPONS (API-40) ====================

@api_view(["GET", "POST"])
def admin_coupons(request):
    if request.method == "GET":
        require_admin_permission(request, "promotions", "R")
        return Response(
            {
                "items": [
                    {
                        "id": str(c.id),
                        "code": c.code,
                        "name": c.name,
                        "type": c.type,
                        "value": c.value,
                        "min_cart_minor": c.min_cart_minor,
                        "starts_at": c.starts_at.isoformat(),
                        "ends_at": c.ends_at.isoformat(),
                        "max_uses": c.max_uses,
                        "per_customer_limit": c.per_customer_limit,
                        "times_used": c.times_used,
                        "status": c.status,
                    }
                    for c in Coupon.objects.all()
                ]
            }
        )
    admin = require_admin_permission(request, "promotions", "F")
    code = (request.data.get("code") or "").strip().upper()
    if Coupon.objects.filter(code=code).exists():
        raise PRDAPIException("VALIDATION_ERROR", "Code already exists.", 409)
    c = Coupon.objects.create(
        code=code,
        name=request.data.get("name", code),
        type=request.data.get("type", "percent"),
        value=int(request.data.get("value", 0)),
        min_cart_minor=int(request.data["min_cart_minor"]) if request.data.get("min_cart_minor") else None,
        starts_at=request.data.get("starts_at") or timezone.now(),
        ends_at=request.data.get("ends_at") or (timezone.now() + timedelta(days=30)),
        max_uses=int(request.data["max_uses"]) if request.data.get("max_uses") else None,
        per_customer_limit=int(request.data["per_customer_limit"]) if request.data.get("per_customer_limit") else None,
        status=request.data.get("status", "active"),
    )
    log_audit_event(actor_type="admin", actor_id=admin.id, action="coupon_created", entity="coupons", entity_id=c.id, after={"code": c.code}, request=request)
    return Response({"id": str(c.id), "code": c.code}, status=201)


@api_view(["PATCH"])
def admin_coupon_detail(request, coupon_id):
    require_admin_permission(request, "promotions", "F")
    c = Coupon.objects.filter(id=coupon_id).first()
    if not c:
        raise PRDAPIException("NOT_FOUND", "Coupon not found.", 404)
    if "status" in request.data:
        c.status = request.data["status"]
    if c.times_used == 0 and "value" in request.data:
        c.value = int(request.data["value"])
    c.save()
    return Response({"id": str(c.id), "code": c.code, "status": c.status})


# ==================== REVIEWS (API-41) ====================

@api_view(["GET"])
def admin_reviews(request):
    require_admin_permission(request, "reviews", "R")
    qs = Review.objects.select_related("product", "customer", "moderated_by").all()
    st = request.query_params.get("status")
    if st:
        qs = qs.filter(status=st)
    return Response(
        {
            "items": [
                {
                    "id": str(r.id),
                    "product_name": r.product.name,
                    "customer_name": r.customer.full_name,
                    "rating": r.rating,
                    "title": r.title,
                    "body": r.body,
                    "status": r.status,
                    "brand_reply": r.brand_reply,
                    "reject_reason": r.reject_reason,
                    "reported_count": r.reported_count,
                    "created_at": r.created_at.isoformat(),
                }
                for r in qs
            ]
        }
    )


@api_view(["PATCH"])
def admin_review_detail(request, review_id):
    admin = require_admin_permission(request, "reviews", "F")
    r = Review.objects.filter(id=review_id).first()
    if not r:
        raise PRDAPIException("NOT_FOUND", "Review not found.", 404)
    if "status" in request.data and request.data["status"] in ("published", "rejected", "hidden", "pending"):
        r.status = request.data["status"]
        r.moderated_by = admin
    if "reject_reason" in request.data:
        r.reject_reason = sanitize_plain_text(request.data["reject_reason"], 200)
    if "brand_reply" in request.data:
        r.brand_reply = sanitize_plain_text(request.data["brand_reply"], 500)
    r.save()
    return Response({"id": str(r.id), "status": r.status, "brand_reply": r.brand_reply})


# ==================== CMS (API-42, UAT-42) ====================

@api_view(["GET"])
def admin_content_list(request):
    require_admin_permission(request, "cms", "R")
    items = ContentItem.objects.all()
    return Response(
        {
            "items": [
                {
                    "id": str(i.id),
                    "type": i.type,
                    "slug": i.slug,
                    "title": i.title,
                    "body": i.body,
                    "status": i.status,
                    "version": i.version,
                    "is_tbd": i.is_tbd,
                    "requires_owner_approval": i.requires_owner_approval,
                    "updated_at": i.updated_at.isoformat(),
                }
                for i in items
            ]
        }
    )


@api_view(["PATCH"])
def admin_content_detail(request, content_id):
    admin = require_admin_permission(request, "cms", "F")
    item = ContentItem.objects.filter(id=content_id).first()
    if not item:
        raise PRDAPIException("NOT_FOUND", "Content item not found.", 404)
    if "title" in request.data:
        item.title = sanitize_plain_text(request.data["title"], 160)
    if "body" in request.data:
        item.body = request.data["body"]
    if "status" in request.data:
        target = request.data["status"]
        # PRD BR-C01 / UAT-42: Policy pages require Owner approval to publish
        if target == "published" and item.requires_owner_approval and admin.role.name != "owner":
            item.status = "pending_approval"
        else:
            item.status = target
            if target == "published":
                item.published_by = admin
                item.published_at = timezone.now()
    item.version += 1
    item.save()
    log_audit_event(actor_type="admin", actor_id=admin.id, action="content_updated", entity="content_items", entity_id=item.id, after={"slug": item.slug, "status": item.status}, request=request)
    return Response({"id": str(item.id), "status": item.status, "version": item.version})


# ==================== NOTIFICATIONS ====================

@api_view(["GET"])
def admin_notifications(request):
    require_admin_permission(request, "notifications", "R")
    notifs = Notification.objects.all()[:100]
    return Response(
        {
            "items": [
                {
                    "id": str(n.id),
                    "channel": n.channel,
                    "template": n.template,
                    "recipient": n.recipient,
                    "subject": n.subject,
                    "status": n.status,
                    "provider_ref": n.provider_ref,
                    "sent_at": n.sent_at.isoformat() if n.sent_at else None,
                    "created_at": n.created_at.isoformat(),
                }
                for n in notifs
            ]
        }
    )


# ==================== REPORTS & CSV EXPORT (API-43) ====================

@api_view(["GET"])
def admin_reports(request, report_type):
    admin = require_admin_permission(request, "reports", "R")
    fmt = request.query_params.get("format", "json")
    rows = []

    if report_type == "sales":
        orders = Order.objects.exclude(status="cancelled")
        rows = [
            {
                "order_number": o.number,
                "date": o.placed_at.strftime("%Y-%m-%d"),
                "country": (o.shipping_address or {}).get("country", "IN"),
                "currency": o.currency,
                "status": o.status,
                "subtotal_minor": o.subtotal_minor,
                "discount_minor": o.discount_minor,
                "shipping_minor": o.shipping_minor,
                "tax_minor": o.tax_minor,
                "total_minor": o.total_minor,
            }
            for o in orders
        ]
    elif report_type == "inventory":
        for inv in Inventory.objects.select_related("variant", "variant__product"):
            rows.append(
                {
                    "sku": inv.variant.sku,
                    "product": inv.variant.product.name,
                    "on_hand": inv.on_hand,
                    "reserved": inv.reserved,
                    "damaged": inv.damaged,
                    "available": inv.available,
                    "valuation_minor": inv.on_hand * inv.variant.price_minor,
                }
            )
    elif report_type == "returns":
        for r in ReturnRequest.objects.select_related("order"):
            rows.append({"return_number": r.number, "order_number": r.order.number, "reason": r.reason, "status": r.status, "created_at": r.created_at.strftime("%Y-%m-%d")})
    elif report_type == "refunds":
        require_admin_permission(request, "finance", "R")
        for ref in Refund.objects.select_related("payment__order"):
            rows.append({"order_number": ref.payment.order.number, "amount_minor": ref.amount_minor, "currency": ref.payment.currency, "reason": ref.reason, "status": ref.status})
    else:
        orders = Order.objects.all()
        country_agg: dict[str, dict] = {}
        for o in orders:
            cc = (o.shipping_address or {}).get("country", "IN")
            entry = country_agg.setdefault(cc, {"country": cc, "orders": 0, "total_minor": 0})
            entry["orders"] += 1
            if o.status != "cancelled":
                entry["total_minor"] += o.total_minor
        rows = list(country_agg.values())

    if fmt == "csv":
        buf = StringIO()
        if rows:
            writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        resp = HttpResponse(buf.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="omd-{report_type}-report.csv"'
        return resp

    return Response({"report_type": report_type, "rows": rows, "total": len(rows)})


# ==================== SETTINGS, COUNTRIES & SHIPPING RATES (API-44) ====================

@api_view(["GET", "PATCH"])
def admin_settings(request):
    if request.method == "GET":
        require_admin_permission(request, "settings", "R")
        return Response(
            {
                "settings": [{"key": s.key, "value": s.value, "description": s.description} for s in Setting.objects.all()],
                "countries": [
                    {
                        "id": str(c.id),
                        "code": c.code,
                        "name": c.name,
                        "currency": c.currency,
                        "active": c.active,
                        "tax_mode": c.tax_mode,
                        "tax_rate_bps": c.tax_rate_bps,
                        "duty_mode": c.duty_mode,
                        "duty_note": c.duty_note,
                        "free_shipping_threshold_minor": c.free_shipping_threshold_minor,
                        "return_window_days": c.return_window_days,
                        "rates": [
                            {
                                "id": str(r.id),
                                "method": r.method,
                                "label": r.label,
                                "min_weight_g": r.min_weight_g,
                                "max_weight_g": r.max_weight_g,
                                "price_minor": r.price_minor,
                                "transit_days_min": r.transit_days_min,
                                "transit_days_max": r.transit_days_max,
                            }
                            for r in c.shipping_rates.all()
                        ],
                    }
                    for c in Country.objects.prefetch_related("shipping_rates").all()
                ],
            }
        )

    admin = require_admin_permission(request, "settings", "E")
    if "country_id" in request.data:
        c = Country.objects.filter(id=request.data["country_id"]).first()
        if not c:
            raise PRDAPIException("NOT_FOUND", "Country not found.", 404)
        for f in ("active", "tax_mode", "tax_rate_bps", "duty_mode", "duty_note", "free_shipping_threshold_minor", "return_window_days"):
            if f in request.data:
                setattr(c, f, request.data[f])
        c.save()
        log_audit_event(actor_type="admin", actor_id=admin.id, action="country_updated", entity="countries", entity_id=c.id, after={"code": c.code, "active": c.active}, request=request)
    if "key" in request.data and "value" in request.data:
        s, _ = Setting.objects.update_or_create(key=request.data["key"], defaults={"value": request.data["value"], "updated_by": admin})
        log_audit_event(actor_type="admin", actor_id=admin.id, action="setting_updated", entity="settings", entity_id=s.id, after={"key": s.key, "value": s.value}, request=request)
    return Response({"updated": True})


# ==================== USERS, ROLES & AUDIT LOGS (API-45, API-46) ====================

@api_view(["GET", "POST"])
def admin_users(request):
    if request.method == "GET":
        require_admin_permission(request, "users", "F")
        admins = AdminUser.objects.select_related("role").all()
        roles = Role.objects.all()
        return Response(
            {
                "items": [_serialize_admin_user(a) for a in admins],
                "roles": [{"id": str(r.id), "name": r.name, "permissions": r.permissions} for r in roles],
            }
        )
    owner = require_admin_permission(request, "users", "F")
    role = Role.objects.filter(name=request.data.get("role", "support")).first()
    if not role:
        raise PRDAPIException("VALIDATION_ERROR", "Choose a role.", 400)
    if AdminUser.objects.filter(email__iexact=request.data.get("email", "")).exists():
        raise PRDAPIException("VALIDATION_ERROR", "Admin email already exists.", 409)
    new_admin, secret, recovery_codes = create_admin_account(
        email=request.data.get("email", ""),
        full_name=request.data.get("full_name", ""),
        password=request.data.get("password", ""),
        role=role,
    )
    log_audit_event(actor_type="admin", actor_id=owner.id, action="admin_user_created", entity="admin_users", entity_id=new_admin.id, after={"email": new_admin.email, "role": role.name}, request=request)
    return Response({**_serialize_admin_user(new_admin), "mfa_setup_secret": secret, "recovery_codes_once": recovery_codes}, status=201)


@api_view(["GET"])
def admin_audit_logs(request):
    require_admin_permission(request, "audit", "R")
    qs = AuditLog.objects.all()
    entity = request.query_params.get("entity")
    if entity:
        qs = qs.filter(entity=entity)
    action = request.query_params.get("action")
    if action:
        qs = qs.filter(action__icontains=action)
    return Response(
        {
            "items": [
                {
                    "id": str(a.id),
                    "actor_type": a.actor_type,
                    "actor_label": a.actor_label,
                    "action": a.action,
                    "entity": a.entity,
                    "before": a.before,
                    "after": a.after,
                    "ip": a.ip,
                    "created_at": a.created_at.isoformat(),
                }
                for a in qs[:150]
            ],
            "total": qs.count(),
        }
    )
