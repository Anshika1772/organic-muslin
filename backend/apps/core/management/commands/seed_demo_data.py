"""
Idempotent demo seed command strictly following PRD v1.0 Draft rules:
- All demo/placeholder records are clearly labelled.
- Never invents real GOTS certificate numbers or supplier licences.
- Populates realistic orders, inventory, reviews, CMS pages & RBAC roles so both
  storefront and custom admin dashboard work end-to-end immediately.
"""
from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Address, AdminUser, Customer, Role
from apps.accounts.services import generate_recovery_codes
from apps.catalog.models import (
    BundleItem,
    Category,
    CertificationRecord,
    Collection,
    Product,
    ProductCertification,
    ProductImage,
    ProductVariant,
    Review,
    Supplier,
    VariantPrice,
)
from apps.cms.models import ContentItem, Setting
from apps.commerce.models import (
    Country,
    Coupon,
    Order,
    OrderEvent,
    OrderItem,
    OrderSequence,
    Payment,
    ReturnItem,
    ReturnRequest,
    Shipment,
    ShipmentItem,
    ShippingRate,
)
from apps.core.crypto import encrypt_secret
from apps.core.permissions import ROLE_PERMISSIONS_MATRIX
from apps.inventory.models import Batch, Inventory, InventoryMovement


class Command(BaseCommand):
    help = "Seed idempotent DEMO data for Organic Muslin D2C Platform (clearly labelled)."

    def handle(self, *args, **options):
        if getattr(settings, "IS_PRODUCTION", False) or not getattr(settings, "DEMO_MODE", False):
            raise CommandError(
                "Refusing to run seed_demo_data in production! Demo accounts and sample records are forbidden in production."
            )
        with transaction.atomic():
            now = timezone.now()
            today = now.date()

            # 1. Roles (exact PRD 13.1 matrix)
            roles = {}
            for role_name, perms in ROLE_PERMISSIONS_MATRIX.items():
                role, _ = Role.objects.update_or_create(name=role_name, defaults={"permissions": perms})
                roles[role_name] = role

            # 2. Admin accounts (fixed dev MFA secret for reproducible testing — DEV ONLY)
            dev_totp_secret = "JBSWY3DPEHPK3PXP"
            admin_specs = [
                ("owner@omd.local", "Aarav Sharma (Owner)", "OwnerPass123!", "owner"),
                ("ops@omd.local", "Meera Nair (Ops)", "OpsPass1234!", "operations"),
                ("support@omd.local", "Riya Kapoor (Support)", "SupportPass123!", "support"),
                ("finance@omd.local", "Vikram Rao (Finance)", "FinancePass123!", "finance"),
            ]
            admins = {}
            for email, name, pw, role_name in admin_specs:
                adm = AdminUser.objects.filter(email=email).first()
                if not adm:
                    _, hashed_codes = generate_recovery_codes(8)
                    adm = AdminUser.objects.create(
                        email=email,
                        full_name=name,
                        password_hash=make_password(pw),
                        role=roles[role_name],
                        mfa_secret_enc=encrypt_secret(dev_totp_secret),
                        mfa_enabled=True,
                        recovery_codes_hash=hashed_codes,
                        status="active",
                    )
                admins[role_name] = adm

            # 3. Demo Customer
            customer, created_cust = Customer.objects.get_or_create(
                email="parent@example.com",
                defaults={
                    "full_name": "Ananya Verma",
                    "phone": "+919876543210",
                    "password_hash": make_password("ParentPass123!"),
                    "email_verified_at": now,
                    "marketing_consent": True,
                    "marketing_consent_at": now,
                    "whatsapp_consent": True,
                    "whatsapp_consent_at": now,
                    "tags": ["returning", "gift-buyer"],
                },
            )
            if created_cust or not customer.addresses.exists():
                Address.objects.get_or_create(
                    customer=customer,
                    label="Home",
                    defaults={
                        "recipient_name": "Ananya Verma",
                        "phone": "+919876543210",
                        "line1": "12 Park Road, Hazratganj",
                        "line2": "Apt 4B",
                        "city": "Lucknow",
                        "region": "Uttar Pradesh",
                        "postal_code": "226001",
                        "country": "IN",
                        "is_default": True,
                    },
                )

            # 4. Countries (PRD Section 18: India proposed launch market; configurable)
            country_defs = [
                ("IN", "India", "INR", True, "inclusive", 500, "ddp", "Prices include applicable GST (tax rate TBD pending advisor confirmation). No import duties within India.", 199900, 15, True, 500000),
                ("US", "United States", "USD", True, "exclusive", 0, "dap", "Duties and import taxes may be payable on delivery (DAP). Sales tax calculated where applicable.", 7500, 15, False, 0),
                ("GB", "United Kingdom", "GBP", True, "inclusive", 2000, "ddp", "Estimated VAT included. Duties prepaid (DDP) — final policy pending tax review.", 6000, 15, False, 0),
                ("DE", "Germany", "EUR", False, "inclusive", 1900, "ddp", "Not active yet — join waitlist for European launch.", 8000, 15, False, 0),
                ("AE", "United Arab Emirates", "AED", False, "inclusive", 500, "dap", "Not active yet — join waitlist for UAE launch.", 30000, 15, False, 0),
            ]
            countries = {}
            for code, name, cur, active, tax_mode, tax_bps, duty_mode, duty_note, free_thr, ret_days, cod, cod_max in country_defs:
                c, _ = Country.objects.update_or_create(
                    code=code,
                    defaults={
                        "name": name,
                        "currency": cur,
                        "active": active,
                        "tax_mode": tax_mode,
                        "tax_rate_bps": tax_bps,
                        "duty_mode": duty_mode,
                        "duty_note": duty_note,
                        "free_shipping_threshold_minor": free_thr,
                        "return_window_days": ret_days,
                        "cod_enabled": cod,
                        "cod_max_order_minor": cod_max,
                        "is_proposed": True,
                    },
                )
                countries[code] = c

            # 5. Shipping Rates (weight bands without overlap)
            rate_specs = [
                ("IN", "standard", "Standard Delivery", 0, 500, 7900, 3, 5),
                ("IN", "standard", "Standard Delivery", 501, 1500, 11900, 3, 5),
                ("IN", "standard", "Standard Delivery", 1501, 20000, 16900, 4, 6),
                ("IN", "express", "Express Air", 0, 20000, 19900, 1, 2),
                ("US", "standard", "International Standard", 0, 1000, 1499, 7, 12),
                ("US", "standard", "International Standard", 1001, 20000, 2499, 7, 12),
                ("US", "express", "International Express", 0, 20000, 3499, 3, 5),
                ("GB", "standard", "UK Standard Tracked", 0, 1000, 1199, 6, 10),
                ("GB", "standard", "UK Standard Tracked", 1001, 20000, 1899, 6, 10),
            ]
            for cc, method, label, min_w, max_w, price, tmin, tmax in rate_specs:
                ShippingRate.objects.get_or_create(
                    country=countries[cc],
                    method=method,
                    min_weight_g=min_w,
                    max_weight_g=max_w,
                    defaults={"label": label, "price_minor": price, "transit_days_min": tmin, "transit_days_max": tmax, "active": True},
                )

            # 6. Categories
            cat_specs = [
                ("Swaddles", "swaddles", "Airy, breathable organic muslin swaddles designed for calm newborn sleep and everyday comfort.", "/images/cat-swaddles.jpg", 1),
                ("Baby Apparel", "baby-apparel", "Gentle kimono rompers and footed sleepsuits crafted for delicate newborn skin.", "/images/cat-apparel.jpg", 2),
                ("Accessories", "accessories", "Thoughtful daily muslin essentials: burp cloths, dribble bibs, and hooded bath towels.", "/images/cat-accessories.jpg", 3),
                ("Gift Sets", "gift-sets", "Plastic-free, ribbon-tied newborn boxes and baby shower bundles ready to gift.", "/images/cat-gifts.jpg", 4),
            ]
            cats = {}
            for name, slug, desc, img, order in cat_specs:
                cat, _ = Category.objects.update_or_create(
                    slug=slug,
                    defaults={"name": name, "description": desc, "image_url": img, "sort_order": order, "status": "active"},
                )
                cats[slug] = cat

            # 7. Suppliers (Clearly labelled DEMO)
            sup_approved, _ = Supplier.objects.get_or_create(
                name="Demo Textile Mill A (Placeholder)",
                defaults={
                    "country": "IN",
                    "address": "Demo Industrial Estate, Tiruppur (Placeholder)",
                    "contact": {"name": "Supplier Contact TBD", "email": "supplier-demo@example.com", "phone": "+910000000000"},
                    "moq": 500,
                    "lead_time_days": 45,
                    "payment_terms": "TBD",
                    "status": "approved",
                    "notes": "DEMO record. Replace with verified supplier details before launch.",
                },
            )
            sup_candidate, _ = Supplier.objects.get_or_create(
                name="Demo Weave Partner B (Candidate)",
                defaults={
                    "country": "IN",
                    "contact": {"name": "Pending Outreach", "email": "candidate@example.com"},
                    "moq": 300,
                    "lead_time_days": 60,
                    "status": "candidate",
                    "notes": "Awaiting GOTS licence verification in public database.",
                },
            )

            # 8. Certification Records — STRICT PRD Integrity: clearly labelled DEMO/SAMPLE
            cert_demo_verified, _ = CertificationRecord.objects.get_or_create(
                supplier=sup_approved,
                number="DEMO-SAMPLE-001",
                defaults={
                    "type": "transaction_cert",
                    "scope": "DEMO TEST RECORD ONLY — Replace with verified GOTS Transaction Certificate number and PDF before launch.",
                    "issued_at": today - timedelta(days=30),
                    "expires_at": today + timedelta(days=180),
                    "file_url": "",
                    "status": "verified",
                    "verified_by": admins["owner"],
                    "verified_at": now,
                    "check_url": "https://global-standard.org/",
                    "is_demo": True,
                },
            )
            cert_pending, _ = CertificationRecord.objects.get_or_create(
                supplier=sup_candidate,
                number="DEMO-PENDING-002",
                defaults={
                    "type": "gots_licence",
                    "scope": "Awaiting verification — must NOT display on storefront (FR-CAT-03).",
                    "issued_at": today - timedelta(days=10),
                    "expires_at": today + timedelta(days=300),
                    "file_url": "",
                    "status": "pending",
                    "is_demo": True,
                },
            )
            cert_expired, _ = CertificationRecord.objects.get_or_create(
                supplier=sup_approved,
                number="DEMO-EXPIRED-003",
                defaults={
                    "type": "transaction_cert",
                    "scope": "Expired test certificate — linked product must HIDE certification block (UAT-17).",
                    "issued_at": today - timedelta(days=400),
                    "expires_at": today - timedelta(days=1),
                    "file_url": "",
                    "status": "verified",
                    "verified_by": admins["owner"],
                    "verified_at": now - timedelta(days=390),
                    "is_demo": True,
                },
            )
            cert_expiring_soon, _ = CertificationRecord.objects.get_or_create(
                supplier=sup_approved,
                number="DEMO-EXPIRING-20D",
                defaults={
                    "type": "gots_licence",
                    "scope": "Expires within 30 days — triggers admin expiry alert banner.",
                    "issued_at": today - timedelta(days=345),
                    "expires_at": today + timedelta(days=20),
                    "file_url": "",
                    "status": "verified",
                    "verified_by": admins["owner"],
                    "verified_at": now - timedelta(days=340),
                    "is_demo": True,
                },
            )

            batch_a, _ = Batch.objects.get_or_create(
                batch_code="B-2612-DEMO-01",
                defaults={
                    "supplier": sup_approved,
                    "received_at": today - timedelta(days=14),
                    "certification": cert_demo_verified,
                    "qc_status": "passed",
                },
            )

            # 9. Size Guide & Care defaults
            swaddle_size_guide = [
                {"size": "ONE (120×120 cm)", "age": "0–12 months", "weight": "2.5–10 kg", "length": "48–75 cm", "fit_note": "Generous square drape for swaddling, nursing cover, or stroller shade (dimensions proposed — supplier confirmation pending)."},
            ]
            apparel_size_guide = [
                {"size": "0-3M", "age": "0–3 months", "weight": "3.0–5.5 kg", "length": "50–60 cm", "fit_note": "Relaxed fit with room for cloth or disposable diapers."},
                {"size": "3-6M", "age": "3–6 months", "weight": "5.5–7.5 kg", "length": "60–67 cm", "fit_note": "Easy side-snap kimono opening for fuss-free changes."},
                {"size": "6-9M", "age": "6–9 months", "weight": "7.5–9.0 kg", "length": "67–72 cm", "fit_note": "Roomy gusset for early crawlers."},
                {"size": "9-12M", "age": "9–12 months", "weight": "9.0–10.5 kg", "length": "72–78 cm", "fit_note": "Breathable layer for active sleepers."},
            ]
            care_default = (
                "Machine wash cold (30°C) with gentle plant-based detergent. Wash with similar colours. "
                "Tumble dry low or line dry in shade. Muslin naturally softens with every wash. "
                "Avoid bleach, fabric softeners, and high-heat ironing."
            )
            default_faqs = [
                {"question": "Does muslin shrink after washing?", "answer": "Gentle pre-washed cotton muslin may experience minor natural relaxation after the first wash. Line drying in shade helps preserve drape and size."},
                {"question": "When will my order ship?", "answer": "Orders typically dispatch within 2 business days (handling days configurable in admin). Exact transit estimates appear at checkout after selecting your country."},
                {"question": "Are your organic claims verified?", "answer": "We enforce a strict Certification Claim Gate: certification details appear on a product page only when an active, verified, and unexpired certificate record is linked."},
            ]

            # 10. Products (8 curated products + bespoke photos)
            products_spec = [
                {
                    "name": "Sage Muslin Swaddle",
                    "slug": "sage-muslin-swaddle",
                    "cat": "swaddles",
                    "short": "Single breathable double-gauze cotton muslin swaddle in calm muted sage.",
                    "desc": "<p>Woven from soft, open-weave double-gauze cotton muslin, our everyday single swaddle helps keep newborns comfortably wrapped without overheating. Its airy texture softens further after every wash and doubles as a lightweight pram cover, nursing drape, or tummy-time blanket.</p><p>All final GSM and exact dimension specs will be locked upon supplier sample sign-off.</p>",
                    "material": "100% Double-Gauze Cotton Muslin (final supplier verification pending)",
                    "material_verified": False,
                    "specs": [
                        {"label": "Weave", "value": "Open Double-Gauze Muslin", "verified": True},
                        {"label": "Dimensions (Proposed)", "value": "120 × 120 cm", "verified": False},
                        {"label": "Fabric Weight (GSM)", "value": "Pending sample approval", "verified": False},
                        {"label": "Origin", "value": "India (Supplier TBD)", "verified": False},
                    ],
                    "size_guide": swaddle_size_guide,
                    "badges": ["Best Seller"],
                    "tags": ["swaddle", "sage", "neutral", "newborn"],
                    "featured": True,
                    "bestseller": True,
                    "cert": cert_demo_verified,
                    "images": [
                        ("/images/prod-swaddle-sage.jpg", "Folded muted sage green organic muslin swaddle on warm ivory linen"),
                        ("/images/story-weave.jpg", "Macro close-up showing breathable double-gauze muslin weave"),
                        ("/images/cat-swaddles.jpg", "Stacked neutral and sage organic muslin swaddles"),
                    ],
                    "variants": [
                        ("OMD-SWD-PLAIN-SAGE-ONE", "ONE", "Sage", "#547568", 69900, 84900, 180, 28, {"US": 1200, "GB": 950}),
                        ("OMD-SWD-PLAIN-IVORY-ONE", "ONE", "Warm Ivory", "#EDE4D8", 69900, 84900, 180, 18, {"US": 1200, "GB": 950}),
                        ("OMD-SWD-PLAIN-OAT-ONE", "ONE", "Oat", "#D8CBB8", 69900, None, 180, 4, {"US": 1200, "GB": 950}),  # low stock demo
                    ],
                },
                {
                    "name": "Essential Swaddle 3-Pack",
                    "slug": "essential-swaddle-3-pack",
                    "cat": "swaddles",
                    "short": "A calm trio of breathable muslin swaddles in Warm Ivory, Sage, and Oat.",
                    "desc": "<p>Designed for busy newborn days, our 3-pack pairs three versatile earth-toned swaddles so a clean, airy wrap is always within reach. Each piece is finished with neat rolled hems for durability through frequent washes.</p><p>Pricing matches the worked example in the platform PRD (₹1,299 tax-inclusive INR).</p>",
                    "material": "100% Double-Gauze Cotton Muslin (supplier verification pending)",
                    "specs": [
                        {"label": "Pack Contents", "value": "3 × Swaddles (Ivory, Sage, Oat)", "verified": True},
                        {"label": "Weave", "value": "Breathable Double-Gauze", "verified": True},
                        {"label": "Finish", "value": "Low-shrinkage rolled hem", "verified": True},
                    ],
                    "size_guide": swaddle_size_guide,
                    "badges": ["Best Seller", "Value Pack"],
                    "tags": ["swaddle", "pack", "neutral", "bundle", "starter"],
                    "featured": True,
                    "bestseller": True,
                    "cert": cert_demo_verified,
                    "images": [
                        ("/images/cat-swaddles.jpg", "Stack of four folded organic cotton muslin swaddles in ivory, sage, and oat"),
                        ("/images/prod-swaddle-sage.jpg", "Detail view of sage muslin swaddle"),
                        ("/images/story-weave.jpg", "Close-up of airy muslin weave"),
                    ],
                    "variants": [
                        ("OMD-SWD-PACK3-NEUT-ONE", "3-Pack", "Neutral Trio", "#E8EEE7", 129900, 159900, 520, 35, {"US": 2400, "GB": 1900}),
                    ],
                },
                {
                    "name": "Eucalyptus Leaf Swaddle",
                    "slug": "eucalyptus-leaf-swaddle",
                    "cat": "swaddles",
                    "short": "Hand-illustrated botanical eucalyptus print on airy warm cream muslin.",
                    "desc": "<p>Printed with a restrained sage botanical motif on warm ivory muslin, this keepsake swaddle brings quiet calm to nursery routines and baby shower gifts alike. Crafted without harsh finishes for delicate newborn skin.</p>",
                    "material": "100% Cotton Muslin (pending final GOTS dye verification)",
                    "specs": [
                        {"label": "Print", "value": "Minimal Eucalyptus Botanical", "verified": True},
                        {"label": "Weave", "value": "Double-Gauze Muslin", "verified": True},
                    ],
                    "size_guide": swaddle_size_guide,
                    "badges": ["New Arrival"],
                    "tags": ["swaddle", "print", "botanical", "eucalyptus"],
                    "featured": True,
                    "bestseller": False,
                    "cert": cert_pending,  # PENDING -> MUST BE HIDDEN ON STOREFRONT!
                    "images": [
                        ("/images/prod-swaddle-eucalyptus.jpg", "Warm cream organic muslin swaddle with muted sage eucalyptus leaf print"),
                        ("/images/story-weave.jpg", "Macro muslin fabric texture"),
                    ],
                    "variants": [
                        ("OMD-SWD-EUC-CREAM-ONE", "ONE", "Cream / Sage", "#E8EEE7", 79900, None, 190, 22, {"US": 1400, "GB": 1100}),
                        ("OMD-SWD-EUC-CREAM-2PK", "2-Pack", "Cream / Sage", "#E8EEE7", 139900, 159800, 370, 0, {"US": 2600, "GB": 2000}),  # Sold out demo!
                    ],
                },
                {
                    "name": "Oat Kimono Muslin Romper",
                    "slug": "oat-kimono-muslin-romper",
                    "cat": "baby-apparel",
                    "short": "Soft wrap-style kimono bodysuit with natural wooden buttons and easy snaps.",
                    "desc": "<p>Thoughtfully designed for gentle dressing without pulling fabric over a newborn's head. Our wrap-front kimono romper uses smooth coconut-wood inspired buttons and breathable muslin cotton to keep babies comfortable across warm and transitional seasons.</p>",
                    "material": "100% Double-Gauze Cotton Muslin",
                    "specs": [
                        {"label": "Closure", "value": "Wrap-front tie & bottom snaps", "verified": True},
                        {"label": "Fit", "value": "Relaxed newborn silhouette", "verified": True},
                    ],
                    "size_guide": apparel_size_guide,
                    "badges": ["New Arrival"],
                    "tags": ["romper", "kimono", "apparel", "oat"],
                    "featured": True,
                    "bestseller": True,
                    "cert": cert_expired,  # EXPIRED -> MUST BE HIDDEN ON STOREFRONT (UAT-17)!
                    "images": [
                        ("/images/prod-kimono-romper.jpg", "Oat beige organic muslin short-sleeve kimono baby romper flat lay"),
                        ("/images/cat-apparel.jpg", "Ivory romper and sage footed sleepsuit on cream linen"),
                    ],
                    "variants": [
                        ("OMD-APP-KIM-OAT-03M", "0-3M", "Oat", "#EDE4D8", 89900, 104900, 120, 16, {"US": 1600, "GB": 1300}),
                        ("OMD-APP-KIM-OAT-36M", "3-6M", "Oat", "#EDE4D8", 89900, 104900, 130, 12, {"US": 1600, "GB": 1300}),
                        ("OMD-APP-KIM-OAT-69M", "6-9M", "Oat", "#EDE4D8", 94900, None, 140, 8, {"US": 1700, "GB": 1350}),
                        ("OMD-APP-KIM-OAT-912", "9-12M", "Oat", "#EDE4D8", 94900, None, 150, 0, {"US": 1700, "GB": 1350}),
                    ],
                },
                {
                    "name": "Sage Footed Sleepsuit",
                    "slug": "sage-footed-sleepsuit",
                    "cat": "baby-apparel",
                    "short": "Breathable full-length muslin sleepsuit with soft enclosed feet.",
                    "desc": "<p>An airy everyday sleepsuit built for restful nights and gentle daytime naps. Flat interior seams and front button closures make nighttime changes effortless while keeping delicate skin calm.</p>",
                    "material": "100% Double-Gauze Cotton Muslin",
                    "specs": [
                        {"label": "Style", "value": "Full-length footed sleepsuit", "verified": True},
                        {"label": "Seams", "value": "Soft enclosed flat seams", "verified": True},
                    ],
                    "size_guide": apparel_size_guide,
                    "badges": ["Best Seller"],
                    "tags": ["sleepsuit", "apparel", "sage"],
                    "featured": True,
                    "bestseller": True,
                    "cert": None,  # NO CERT -> HIDDEN!
                    "images": [
                        ("/images/cat-apparel.jpg", "Ivory and muted sage green organic muslin baby sleepsuit flat lay"),
                        ("/images/prod-kimono-romper.jpg", "Detail of wooden buttons and oat muslin weave"),
                    ],
                    "variants": [
                        ("OMD-APP-SLP-SAGE-03M", "0-3M", "Sage", "#547568", 119900, 139900, 180, 14, {"US": 2200, "GB": 1700}),
                        ("OMD-APP-SLP-SAGE-36M", "3-6M", "Sage", "#547568", 119900, 139900, 195, 10, {"US": 2200, "GB": 1700}),
                        ("OMD-APP-SLP-IVR-03M", "0-3M", "Ivory", "#FAF8F3", 119900, None, 180, 9, {"US": 2200, "GB": 1700}),
                    ],
                },
                {
                    "name": "Muslin Burp Cloth Set",
                    "slug": "muslin-burp-cloth-set",
                    "cat": "accessories",
                    "short": "Set of 3 absorbent rolled muslin burp cloths tied with natural cotton twine.",
                    "desc": "<p>Gentle against cheeks and remarkably absorbent for everyday feeding moments. Three earthy shades — Warm Ivory, Soft Sage, and Oat Clay — thoughtfully bundled with plastic-free cotton twine.</p>",
                    "material": "Multi-Layer Organic Cotton Muslin (supplier verification pending)",
                    "specs": [
                        {"label": "Pack Contents", "value": "3 × Burp Cloths", "verified": True},
                        {"label": "Packaging", "value": "Cotton twine, plastic-free", "verified": True},
                    ],
                    "size_guide": [{"size": "ONE", "age": "0–24 months", "weight": "All", "length": "Standard shoulder contour", "fit_note": "Sized generously for shoulder coverage."}],
                    "badges": ["Best Seller"],
                    "tags": ["burp", "cloths", "accessories", "feeding"],
                    "featured": True,
                    "bestseller": True,
                    "cert": None,
                    "images": [
                        ("/images/prod-burp-cloths.jpg", "Three rolled muslin burp cloths tied with cotton twine"),
                        ("/images/cat-accessories.jpg", "Muslin bibs and burp cloths with eucalyptus sprig"),
                    ],
                    "variants": [
                        ("OMD-ACC-BRP-NEUT-3PK", "3-Pack", "Earth Trio", "#EDE4D8", 54900, 64900, 210, 40, {"US": 1100, "GB": 850}),
                    ],
                },
                {
                    "name": "Essential Muslin Bib Set",
                    "slug": "essential-muslin-bib-set",
                    "cat": "accessories",
                    "short": "Ultra-soft absorbent dribble bibs with adjustable nickel-free snaps.",
                    "desc": "<p>Designed for teething and gentle feeding days. Layered cotton muslin absorbs moisture quickly while staying airy and soft around your baby's neck. Priced at ₹499 to match our PRD worked checkout example.</p>",
                    "material": "100% Layered Cotton Muslin",
                    "specs": [
                        {"label": "Pack Contents", "value": "2 × Everyday Muslin Bibs", "verified": True},
                        {"label": "Closure", "value": "Adjustable dual snap", "verified": True},
                    ],
                    "size_guide": [{"size": "ONE", "age": "0–18 months", "weight": "All", "length": "Adjustable neck", "fit_note": "Two snap positions grow with your baby."}],
                    "badges": ["Everyday Essential"],
                    "tags": ["bib", "bibs", "accessories", "feeding"],
                    "featured": False,
                    "bestseller": False,
                    "cert": None,
                    "images": [
                        ("/images/cat-accessories.jpg", "Folded muslin baby bibs and burp cloths on cream linen"),
                        ("/images/prod-burp-cloths.jpg", "Rolled matching muslin cloths"),
                    ],
                    "variants": [
                        ("OMD-ACC-BIB-NEUT-2PK", "2-Pack", "Ivory / Sage", "#E8EEE7", 49900, None, 130, 50, {"US": 1000, "GB": 800}),
                    ],
                },
                {
                    "name": "Hooded Muslin Bath Towel",
                    "slug": "hooded-muslin-bath-towel",
                    "cat": "accessories",
                    "short": "Lightweight absorbent hooded bath towel paired with a soft washcloth.",
                    "desc": "<p>Wrap your little one straight from the bath in airy, breathable softness. Our muslin hooded towel dries quickly between uses and stays gentle on newborn skin with every cuddle.</p>",
                    "material": "Multi-Layer Cotton Muslin",
                    "specs": [
                        {"label": "Includes", "value": "1 × Hooded Towel + 1 × Washcloth", "verified": True},
                        {"label": "Care", "value": "Quick-drying breathable weave", "verified": True},
                    ],
                    "size_guide": [{"size": "ONE", "age": "0–24 months", "weight": "All", "length": "Generous newborn-to-toddler wrap", "fit_note": "Hood corner keeps little heads warm."}],
                    "badges": ["New Arrival"],
                    "tags": ["towel", "bath", "hooded", "accessories"],
                    "featured": True,
                    "bestseller": False,
                    "cert": None,
                    "images": [
                        ("/images/prod-hooded-towel.jpg", "Warm ivory hooded muslin baby bath towel and matching washcloth"),
                        ("/images/story-nursery.jpg", "Calm sunlit nursery corner with muslin textiles"),
                    ],
                    "variants": [
                        ("OMD-ACC-TWL-IVR-ONE", "ONE", "Warm Ivory", "#FAF8F3", 99900, 119900, 340, 20, {"US": 1900, "GB": 1500}),
                    ],
                },
                {
                    "name": "The Newborn Welcome Box",
                    "slug": "newborn-welcome-box",
                    "cat": "gift-sets",
                    "short": "Curated plastic-free gift box with a Sage Swaddle, Bib Set, and Burp Cloth Trio.",
                    "desc": "<p>Thoughtfully assembled for welcoming a new arrival. Packaged in a minimalist unbleached kraft box tied with muted sage linen ribbon, complete with optional handwritten-style gift card (prices are always hidden on gift packing slips).</p><p><strong>Bundle Inventory Rule (BR-S06):</strong> Purchasing this box automatically checks and deducts stock for every included component SKU.</p>",
                    "material": "Curated Cotton Muslin Essentials + Plastic-Free Kraft Gift Box",
                    "specs": [
                        {"label": "Includes", "value": "1× Sage Swaddle, 1× Bib Set, 1× Burp Cloth Trio", "verified": True},
                        {"label": "Packaging", "value": "Unbleached kraft box & sage linen ribbon", "verified": True},
                        {"label": "Gift Receipt", "value": "Prices automatically hidden on packing slip", "verified": True},
                    ],
                    "size_guide": swaddle_size_guide,
                    "badges": ["Gift Ready", "Save 12%"],
                    "tags": ["gift", "box", "bundle", "newborn", "shower"],
                    "featured": True,
                    "bestseller": True,
                    "is_bundle": True,
                    "cert": cert_demo_verified,
                    "images": [
                        ("/images/cat-gifts.jpg", "Open unbleached kraft newborn gift box tied with sage linen ribbon"),
                        ("/images/cat-swaddles.jpg", "Included organic muslin swaddles"),
                        ("/images/prod-burp-cloths.jpg", "Included rolled burp cloth trio"),
                    ],
                    "variants": [
                        ("OMD-GFT-BOX-NEUT-ONE", "Gift Box", "Calm Neutral", "#EDE4D8", 154900, 174700, 620, 15, {"US": 3200, "GB": 2500}),
                    ],
                },
            ]

            variant_map = {}
            product_map = {}
            for spec in products_spec:
                prod, _ = Product.objects.update_or_create(
                    slug=spec["slug"],
                    defaults={
                        "category": cats[spec["cat"]],
                        "supplier": sup_approved,
                        "name": spec["name"],
                        "short_description": spec["short"],
                        "description": spec["desc"],
                        "material": spec["material"],
                        "material_verified": spec.get("material_verified", False),
                        "specs": spec["specs"],
                        "care_text": care_default,
                        "size_guide": spec["size_guide"],
                        "faqs": default_faqs,
                        "badges": spec["badges"],
                        "tags": spec["tags"],
                        "packaging_notes": "Plastic-free unbleached paper sleeve (supplier dependent).",
                        "status": "published",
                        "is_bundle": spec.get("is_bundle", False),
                        "is_featured": spec.get("featured", False),
                        "is_bestseller": spec.get("bestseller", False),
                        "seo_title": f"{spec['name']} | Organic Muslin D2C",
                        "seo_description": spec["short"][:155],
                        "published_at": now - timedelta(days=10),
                    },
                )
                product_map[spec["slug"]] = prod

                if spec.get("cert"):
                    ProductCertification.objects.get_or_create(product=prod, certification=spec["cert"])

                if not prod.images.exists():
                    for idx, (url, alt) in enumerate(spec["images"]):
                        ProductImage.objects.create(product=prod, url=url, alt_text=alt, sort_order=idx)

                for sku, size, colour, hex_c, price, compare, weight, stock, country_prices in spec["variants"]:
                    var, _ = ProductVariant.objects.update_or_create(
                        sku=sku,
                        defaults={
                            "product": prod,
                            "size": size,
                            "colour": colour,
                            "colour_hex": hex_c,
                            "price_minor": price,
                            "compare_at_minor": compare,
                            "currency": "INR",
                            "weight_g": weight,
                            "low_stock_threshold": 5,
                            "status": "active",
                        },
                    )
                    variant_map[sku] = var
                    for cc, local_price in country_prices.items():
                        cur = "USD" if cc == "US" else "GBP"
                        tax_inc = cc != "US"
                        VariantPrice.objects.update_or_create(
                            variant=var,
                            country=cc,
                            defaults={"currency": cur, "price_minor": local_price, "tax_inclusive": tax_inc},
                        )
                    inv, inv_created = Inventory.objects.get_or_create(
                        variant=var,
                        location="main",
                        batch=batch_a,
                        defaults={"on_hand": stock, "reserved": 0, "damaged": 0},
                    )
                    if inv_created and stock > 0:
                        InventoryMovement.objects.create(
                            variant=var,
                            batch=batch_a,
                            delta=stock,
                            reason="receive",
                            ref_type="seed",
                            actor=admins["operations"],
                            note="Initial demo stock receipt",
                        )

            # Link fixed bundle components (BR-S06 / UAT-28)
            box_prod = product_map["newborn-welcome-box"]
            for comp_sku in ("OMD-SWD-PLAIN-SAGE-ONE", "OMD-ACC-BIB-NEUT-2PK", "OMD-ACC-BRP-NEUT-3PK"):
                BundleItem.objects.get_or_create(bundle_product=box_prod, variant=variant_map[comp_sku], defaults={"quantity": 1})

            # Collections
            col_gifts, _ = Collection.objects.get_or_create(
                slug="newborn-gifting",
                defaults={"name": "Newborn Gifting", "description": "Ready-to-gift plastic-free sets for baby showers and welcoming little ones.", "image_url": "/images/cat-gifts.jpg", "type": "manual"},
            )
            col_gifts.products.set([product_map["newborn-welcome-box"], product_map["essential-swaddle-3-pack"], product_map["hooded-muslin-bath-towel"]])

            # 11. Coupons (matches PRD 33.1 + UAT-07..09)
            coupon_specs = [
                ("WELCOME10", "Welcome 10% Off", "percent", 10, 50000, now - timedelta(days=5), now + timedelta(days=180), 500, 1, "active"),
                ("FREESHIP", "Free Shipping Over ₹999", "free_shipping", 0, 99900, now - timedelta(days=5), now + timedelta(days=180), 500, 2, "active"),
                ("ONCEONLY", "Single-Use ₹200 Off", "fixed", 20000, 100000, now - timedelta(days=5), now + timedelta(days=90), 100, 1, "active"),
                ("EXPIRED20", "Expired Test Code", "percent", 20, 0, now - timedelta(days=60), now - timedelta(days=2), 100, 1, "active"),
            ]
            for code, name, ctype, val, min_cart, start, end, max_u, per_c, status in coupon_specs:
                Coupon.objects.update_or_create(
                    code=code,
                    defaults={
                        "name": name,
                        "type": ctype,
                        "value": val,
                        "min_cart_minor": min_cart,
                        "starts_at": start,
                        "ends_at": end,
                        "max_uses": max_u,
                        "per_customer_limit": per_c,
                        "status": status,
                    },
                )

            # 12. Sample Orders across lifecycle (real DB data for Admin Dashboard & Analytics)
            if not Order.objects.exists():
                sample_orders = [
                    ("OMD-2612-000001", "delivered", "IN", "INR", [variant_map["OMD-SWD-PACK3-NEUT-ONE"], variant_map["OMD-ACC-BIB-NEUT-2PK"]], 17980, 7900, False, 12),
                    ("OMD-2612-000002", "shipped", "IN", "INR", [variant_map["OMD-GFT-BOX-NEUT-ONE"]], 0, 11900, True, 6),
                    ("OMD-2612-000003", "packed", "IN", "INR", [variant_map["OMD-APP-SLP-SAGE-03M"]], 0, 7900, False, 3),
                    ("OMD-2612-000004", "processing", "US", "USD", [variant_map["OMD-SWD-PLAIN-SAGE-ONE"]], 0, 1499, False, 2),
                    ("OMD-2612-000005", "paid", "GB", "GBP", [variant_map["OMD-APP-KIM-OAT-03M"]], 0, 1199, False, 1),
                    ("OMD-2612-000006", "delivered", "IN", "INR", [variant_map["OMD-SWD-PLAIN-SAGE-ONE"], variant_map["OMD-ACC-TWL-IVR-ONE"]], 0, 0, False, 9),
                    ("OMD-2612-000007", "cancelled", "IN", "INR", [variant_map["OMD-ACC-BRP-NEUT-3PK"]], 0, 7900, False, 4),
                    ("OMD-2612-000008", "pending_payment", "IN", "INR", [variant_map["OMD-SWD-EUC-CREAM-ONE"]], 0, 7900, False, 0),
                ]
                delivered_order_items = []
                for idx, (num, st, cc, cur, vars_list, disc, ship, is_g, days_ago) in enumerate(sample_orders, 1):
                    placed = now - timedelta(days=days_ago)
                    subtotal = 0
                    for v in vars_list:
                        if cc == "US":
                            subtotal += 1600
                        elif cc == "GB":
                            subtotal += 1300
                        else:
                            subtotal += v.price_minor
                    total = max(0, subtotal - disc) + ship
                    order = Order.objects.create(
                        number=num,
                        customer=customer,
                        email=customer.email,
                        phone=customer.phone or "+919876543210",
                        status=st,
                        currency=cur,
                        subtotal_minor=subtotal,
                        discount_minor=disc,
                        shipping_minor=ship,
                        tax_minor=int(subtotal * 0.05) if cur == "INR" else 0,
                        total_minor=total,
                        shipping_address={
                            "recipient_name": "Ananya Verma",
                            "phone": "+919876543210",
                            "line1": "12 Park Road, Hazratganj",
                            "city": "Lucknow" if cc == "IN" else ("Seattle" if cc == "US" else "London"),
                            "region": "UP" if cc == "IN" else ("WA" if cc == "US" else "Greater London"),
                            "postal_code": "226001" if cc == "IN" else ("98101" if cc == "US" else "SW1A 1AA"),
                            "country": cc,
                        },
                        is_gift=is_g,
                        gift_wrap=is_g,
                        gift_message="Welcome, little one! Wishing you peaceful sleep." if is_g else "",
                        idempotency_key=f"seed-idem-{idx}",
                        stock_committed=st not in ("pending_payment", "cancelled"),
                        stock_released=st == "cancelled",
                        placed_at=placed,
                        delivered_at=(placed + timedelta(days=3)) if st == "delivered" else None,
                    )
                    for v in vars_list:
                        p_minor = 1600 if cc == "US" else (1300 if cc == "GB" else v.price_minor)
                        img = v.product.images.first()
                        oi = OrderItem.objects.create(
                            order=order,
                            variant=v,
                            batch=batch_a,
                            name_snapshot=v.product.name,
                            sku_snapshot=v.sku,
                            size_snapshot=v.size,
                            colour_snapshot=v.colour,
                            image_snapshot=img.url if img else "",
                            unit_price_minor=p_minor,
                            discount_alloc_minor=disc // len(vars_list) if disc else 0,
                            quantity=1,
                        )
                        if st == "delivered":
                            delivered_order_items.append(oi)
                    OrderEvent.objects.create(
                        order=order, from_status=None, to_status=st, actor_type="system", note="Seeded demo order."
                    )
                    pay_status = "captured" if st in ("paid", "processing", "packed", "shipped", "delivered") else ("cancelled" if st == "cancelled" else "created")
                    Payment.objects.create(
                        order=order,
                        provider="sandbox",
                        provider_ref=f"pay_seed_{num}",
                        method="sandbox_card",
                        amount_minor=total,
                        currency=cur,
                        status=pay_status,
                        captured_at=placed if pay_status == "captured" else None,
                    )
                    if st in ("shipped", "delivered"):
                        sh = Shipment.objects.create(
                            order=order,
                            carrier="Sandbox Express",
                            service="Standard (Demo)",
                            tracking_no=f"OMDTRK{idx:06d}",
                            status="delivered" if st == "delivered" else "in_transit",
                            shipped_at=placed + timedelta(days=1),
                            delivered_at=(placed + timedelta(days=3)) if st == "delivered" else None,
                            events=[
                                {"time": (placed + timedelta(days=1)).isoformat(), "status": "Dispatched", "location": "Origin Warehouse"},
                                {"time": (placed + timedelta(days=2)).isoformat(), "status": "In Transit", "location": "Regional Hub"},
                            ],
                        )
                        for oi in order.items.all():
                            ShipmentItem.objects.create(shipment=sh, order_item=oi, quantity=oi.quantity)

                OrderSequence.objects.update_or_create(yymm=now.strftime("%y%m"), defaults={"last_number": 8})

                # Sample return request
                del_order = Order.objects.filter(number="OMD-2612-000006").first()
                if del_order:
                    oi_first = del_order.items.first()
                    ret = ReturnRequest.objects.create(
                        number="RET-2612-DEMO01",
                        order=del_order,
                        status="requested",
                        reason="size_exchange",
                        comment="Would love a slightly larger size for upcoming months.",
                    )
                    ReturnItem.objects.create(return_request=ret, order_item=oi_first, quantity=1)

                # Verified-purchase Reviews (3 published on Essential Swaddle 3-Pack / Sage Swaddle + 1 pending)
                review_texts = [
                    (5, "Incredibly soft and breathable", "We washed these three times before bringing baby home and they genuinely get softer each wash. The neutral sage and ivory shades match our whole nursery calmly."),
                    (5, "Our go-to baby shower gift", "Ordered the pack for my sister's baby shower. The weave feels airy yet substantial and packaging was completely plastic-free. Shipping arrived earlier than expected."),
                    (4, "Gentle on sensitive skin", "Very gentle fabric with no harsh smells out of the box. Would love to see even more soft earthy prints added over time!"),
                ]
                for idx, oi in enumerate(delivered_order_items[:3]):
                    rating, title, body = review_texts[idx]
                    Review.objects.get_or_create(
                        customer=customer,
                        order_item=oi,
                        defaults={
                            "product": oi.variant.product,
                            "rating": rating,
                            "title": title,
                            "body": body,
                            "status": "published",
                            "moderated_by": admins["owner"],
                        },
                    )
                if len(delivered_order_items) >= 4:
                    Review.objects.get_or_create(
                        customer=customer,
                        order_item=delivered_order_items[3],
                        defaults={
                            "product": delivered_order_items[3].variant.product,
                            "rating": 5,
                            "title": "Awaiting moderation example",
                            "body": "Beautiful quality muslin towel, dries quickly and feels gentle after evening baths. Happy to see transparent care instructions.",
                            "status": "pending",
                        },
                    )

            # 13. CMS Content Pages, Announcement, Hero, FAQs
            cms_items = [
                ("banner", "announcement-bar", "Announcement Bar", {"text": "Free standard shipping on orders over ₹1,999 (India, PROPOSED) · Sandbox checkout mode active", "link": "/shop", "active": True}, False),
                ("section", "hero", "Homepage Hero", {
                    "eyebrow": "Calm, Honest Baby Essentials",
                    "headline": "Breathable softness crafted with complete transparency.",
                    "subheadline": "Airy organic muslin swaddles, gentle newborn apparel, and plastic-free gift sets — built around verifiable material honesty.",
                    "cta_label": "Shop Collection",
                    "cta_link": "/shop",
                    "secondary_cta_label": "Explore Our Materials",
                    "secondary_cta_link": "/materials",
                    "image_url": "/images/hero-banner.jpg",
                }, False),
                ("page", "about", "About Us", {
                    "heading": "Calm essentials for your baby's earliest days.",
                    "sections": [
                        {"title": "Our Mission", "text": "Give parents verifiable proof of what touches their baby's skin — without vague buzzwords or greenwashing."},
                        {"title": "Thoughtful Simplicity", "text": "We focus on a small, enduring wardrobe of airy double-gauze muslin swaddles, easy kimono layers, and plastic-free gift boxes."},
                    ],
                }, True),
                ("page", "materials", "Our Materials", {
                    "heading": "Why breathable double-gauze muslin?",
                    "sections": [
                        {"title": "Open-Weave Breathability", "text": "Muslin's delicate, loosely woven double-gauze construction encourages gentle airflow to help keep newborns comfortable while sleeping or lounging."},
                        {"title": "Softens With Every Wash", "text": "Natural cotton fibres relax over time, creating an heirloom-soft drape without synthetic softeners."},
                        {"title": "Verification Policy", "text": "Final GSM weights, dye certifications, and country-of-origin labels are marked pending until supplier samples and transaction certificates are verified."},
                    ],
                }, True),
                ("page", "care-guide", "Care Guide", {
                    "heading": "Caring for organic muslin",
                    "sections": [
                        {"title": "Washing", "text": "Machine wash cold (30°C) on a gentle cycle with mild, plant-based detergent."},
                        {"title": "Drying", "text": "Line dry in natural shade or tumble dry low. Avoid harsh direct midday sun on dyed tones."},
                        {"title": "What to Avoid", "text": "Skip chlorine bleach, optical brighteners, and fabric softeners which coat natural cotton fibres."},
                    ],
                }, False),
                ("page", "shipping-policy", "Shipping Policy", {
                    "heading": "Shipping & Delivery Policy (Draft — Pending Approval)",
                    "sections": [
                        {"title": "Processing Time", "text": "Orders dispatch within 2 business days (PROPOSED). Shipping rates are calculated by country and weight band at checkout."},
                        {"title": "International Duties", "text": "Checkout clearly discloses whether duties are prepaid (DDP) or payable on delivery (DAP) before you pay."},
                    ],
                }, True),
                ("page", "returns-policy", "Return & Refund Policy", {
                    "heading": "Return & Refund Policy (Draft — Pending Legal Approval)",
                    "sections": [
                        {"title": "Return Window", "text": "Unused, unwashed items with original tags may be returned within 15 days of delivery (PROPOSED — configurable per country)."},
                        {"title": "Refund Timeline", "text": "Once inspected, refunds issue to the original payment method within 3 business days (PROPOSED). Banks typically settle within 5–10 business days."},
                    ],
                }, True),
                ("page", "privacy-policy", "Privacy Policy", {
                    "heading": "Privacy Policy (Draft — Legal Review Required)",
                    "sections": [
                        {"title": "Data Protection", "text": "We collect only the information needed to fulfil orders and provide customer support. Review required for India DPDP Act, GDPR, UK GDPR, and applicable US laws before launch."},
                        {"title": "Your Rights", "text": "Signed-in customers can request a data export or account deletion directly from their Account Dashboard."},
                    ],
                }, True),
                ("page", "terms", "Terms & Conditions", {
                    "heading": "Terms & Conditions (Draft — Legal Review Required)",
                    "sections": [
                        {"title": "Store Status", "text": "This platform runs in configurable sandbox/test mode until legal entity, tax registrations, and live payment gateways are finalized."},
                    ],
                }, True),
                ("page", "cookies", "Cookie Notice", {
                    "heading": "Cookie Notice (Draft)",
                    "sections": [
                        {"title": "Essential Cookies", "text": "Used solely for session security, CSRF protection, and keeping items in your shopping cart. Analytics cookies require explicit consent."},
                    ],
                }, True),
                ("faq", "faq-gots", "Do you claim GOTS certification on every product?", {"category": "Certifications", "answer": "No. We enforce an automated Claim Gate: a GOTS or organic certification block appears ONLY when a supplier licence or transaction certificate is verified and unexpired in our Certification Records system."}, False),
                ("faq", "faq-shipping", "Which countries do you ship to?", {"category": "Shipping", "answer": "Shipping is enabled country-by-country from the admin panel. Currently India, US, and UK are enabled for demonstration; unsupported countries see a waitlist form at checkout."}, False),
                ("faq", "faq-gift", "Are prices hidden on gift orders?", {"category": "Gifting", "answer": "Yes. Marking an order as a gift lets you add a plain-text note (up to 250 characters), optional gift wrapping, and automatically hides all prices on the generated packing slip."}, False),
                ("faq", "faq-returns", "How do returns and exchanges work?", {"category": "Returns", "answer": "Delivered orders within the configured return window (proposed 15 days) can start a return directly from the customer account portal. Defect claims require 1–3 photos."}, False),
                ("faq", "faq-wash", "Will muslin soften after washing?", {"category": "Care & Fabric", "answer": "Yes — double-gauze cotton muslin is prized for becoming softer and loftier with every cold, gentle wash."}, False),
                ("faq", "faq-payment", "Are card details stored on your servers?", {"category": "Payments", "answer": "Never. Payment processing uses hosted/tokenised provider adapters. In development, a clearly labelled sandbox payment mode is active."}, False),
            ]
            for ctype, slug, title, body, is_tbd in cms_items:
                ContentItem.objects.update_or_create(
                    type=ctype,
                    slug=slug,
                    defaults={
                        "title": title,
                        "body": body,
                        "status": "published",
                        "is_tbd": is_tbd,
                        "requires_owner_approval": ctype == "page",
                        "published_by": admins["owner"],
                        "published_at": now,
                    },
                )

            # 14. Settings (All PROPOSED values configurable without code changes)
            settings_specs = [
                ("store_name", {"value": "Organic Muslin"}, "Working brand name (PRD Section 27 TBD)"),
                ("base_currency", {"value": "INR"}, "Base reporting currency"),
                ("business_timezone", {"value": "Asia/Kolkata"}, "Business timezone for daily KPI calculations"),
                ("reservation_minutes", {"value": 15}, "PROPOSED stock reservation hold during payment (BR-S02)"),
                ("low_stock_threshold", {"value": 5}, "PROPOSED default low-stock threshold (BR-S07)"),
                ("return_window_days", {"value": 15}, "PROPOSED default return window days (BR-R01)"),
                ("gift_wrap_price_minor", {"value": 14900}, "PROPOSED gift wrap add-on price in INR paise"),
                ("refund_approval_threshold_minor", {"value": 250000}, "PROPOSED refund threshold requiring Owner/Finance"),
                ("payment_provider", {"value": "sandbox", "live_selected": False}, "Provider TBD (PRD Section 23)"),
                ("shipping_provider", {"value": "sandbox", "live_selected": False}, "Provider TBD (PRD Section 23)"),
            ]
            for key, val, desc in settings_specs:
                Setting.objects.get_or_create(key=key, defaults={"value": val, "description": desc, "updated_by": admins["owner"]})

        self.stdout.write(self.style.SUCCESS("Seed completed successfully!"))
        self.stdout.write("Demo Admin Accounts (DEV MFA TOTP Secret: JBSWY3DPEHPK3PXP):")
        self.stdout.write("  Owner:      owner@omd.local / OwnerPass123!")
        self.stdout.write("  Operations: ops@omd.local / OpsPass1234!")
        self.stdout.write("  Support:    support@omd.local / SupportPass123!")
        self.stdout.write("  Finance:    finance@omd.local / FinancePass123!")
        self.stdout.write("Demo Customer Account:")
        self.stdout.write("  Customer:   parent@example.com / ParentPass123!")
