"""
Catalog services enforcing:
- PRD FR-CAT-03 / BR-C02: Certification Claim Gate (only verified & unexpired certs display)
- PRD FR-ADM-02 / 34.3 / UAT-34: Mandatory product publish checklist
- PRD UAT-35: Price change history & audit log
"""
from django.utils import timezone
from apps.audit.models import PriceHistory
from apps.audit.services import log_audit_event
from apps.catalog.models import CertificationRecord, Product, ProductCertification, ProductVariant
from apps.core.exceptions import PRDAPIException


def get_valid_certification_for_product(product: Product) -> dict | None:
    """
    Returns certification data ONLY if a linked record is status='verified' AND expires_at >= today.
    Otherwise strictly returns None (hidden on storefront).
    """
    today = timezone.now().date()
    link = (
        ProductCertification.objects.select_related("certification", "certification__supplier")
        .filter(
            product=product,
            certification__status="verified",
            certification__expires_at__gte=today,
        )
        .order_by("-certification__expires_at")
        .first()
    )
    if not link:
        return None
    cert = link.certification
    return {
        "id": str(cert.id),
        "type": cert.type,
        "number": cert.number,
        "scope": cert.scope,
        "issued_at": cert.issued_at.isoformat(),
        "valid_until": cert.expires_at.isoformat(),
        "supplier_name": cert.supplier.name,
        "check_url": cert.check_url or "https://global-standard.org/",
        "is_demo": cert.is_demo,
    }


def run_product_publish_checklist(product: Product) -> list[str]:
    """PRD 7.1, 34.3, 36.13, UAT-34: Return list of failing checks blocking publish."""
    failures = []
    if not product.name or len(product.name.strip()) < 3:
        failures.append("Product name must be at least 3 characters.")
    if not product.category_id or product.category.status != "active":
        failures.append("An active category is required.")
    if not product.description or len(product.description.strip()) < 50:
        failures.append("Add a product description (at least 50 characters).")
    if not product.care_text or not product.care_text.strip():
        failures.append("Care instructions are required before publishing.")

    variants = list(product.variants.all())
    if not variants:
        failures.append("At least one product variant (SKU) is required.")
    else:
        for v in variants:
            if v.price_minor <= 0:
                failures.append(f"Variant {v.sku} must have a price greater than 0.")
            if v.compare_at_minor is not None and v.compare_at_minor <= v.price_minor:
                failures.append(f"Variant {v.sku} compare-at price must be higher than selling price.")

    images = list(product.images.all())
    if not images:
        failures.append("At least one product image is required.")
    else:
        for idx, img in enumerate(images, 1):
            if not img.alt_text or not img.alt_text.strip():
                failures.append(f"Image #{idx} is missing required alt text.")

    # Specs flagged TBD cannot be published (PRD 34.3)
    if isinstance(product.specs, list):
        for spec in product.specs:
            val = str(spec.get("value", "")).strip().upper()
            if val == "TBD" and not spec.get("allow_tbd_in_demo", False):
                failures.append(f"Specification '{spec.get('label', 'Spec')}' is still TBD and must be confirmed or removed.")

    return failures


def publish_product(product: Product, actor, request=None) -> Product:
    failures = run_product_publish_checklist(product)
    if failures:
        raise PRDAPIException(
            code="PUBLISH_BLOCKED",
            message="Product cannot be published until all required fields pass validation.",
            status_code=422,
            fields={"checks": failures},
        )
    before_status = product.status
    product.status = "published"
    if not product.published_at:
        product.published_at = timezone.now()
    product.save(update_fields=["status", "published_at", "updated_at"])
    log_audit_event(
        actor_type="admin",
        actor_id=actor.id,
        action="product_published",
        entity="products",
        entity_id=product.id,
        before={"status": before_status},
        after={"status": "published", "name": product.name},
        request=request,
    )
    return product


def record_variant_price_change(variant: ProductVariant, new_price_minor: int, actor, request=None):
    old_price = variant.price_minor
    if old_price == new_price_minor:
        return
    PriceHistory.objects.create(
        variant=variant,
        old_price_minor=old_price,
        new_price_minor=new_price_minor,
        currency=variant.currency,
        changed_by=actor,
    )
    log_audit_event(
        actor_type="admin",
        actor_id=actor.id if actor else None,
        action="variant_price_changed",
        entity="product_variants",
        entity_id=variant.id,
        before={"sku": variant.sku, "price_minor": old_price},
        after={"sku": variant.sku, "price_minor": new_price_minor},
        request=request,
    )
