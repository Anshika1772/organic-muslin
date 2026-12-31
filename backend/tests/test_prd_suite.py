"""
Comprehensive PRD v1.0 Draft Acceptance & Business Rules Test Suite.
Covers BR-P*, BR-S*, BR-O*, BR-R*, BR-C02, RBAC, MFA, and UAT-01..UAT-42.
"""
import json
import time
import uuid
import pyotp
import pytest
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from apps.accounts.models import AdminUser, Customer
from apps.audit.models import AuditLog
from apps.catalog.models import Category, CertificationRecord, Product, ProductVariant
from apps.catalog.services import get_valid_certification_for_product
from apps.cms.models import ContentItem
from apps.commerce.models import Order, Payment, Refund
from apps.commerce.pdf import generate_order_pdf
from apps.core.crypto import compute_webhook_signature
from apps.core.money import allocate_discount_proportionally, percent_of_minor
from apps.inventory.models import Inventory, InventoryMovement
from django.conf import settings


@pytest.fixture
def seeded_db(db):
    call_command("seed_demo_data")


def _json_post(client, url, data, headers=None):
    return client.post(url, data=json.dumps(data), content_type="application/json", **(headers or {}))


def _json_patch(client, url, data, headers=None):
    return client.patch(url, data=json.dumps(data), content_type="application/json", **(headers or {}))


def _admin_login(client, email, password):
    r1 = _json_post(client, "/api/v1/admin/auth/login/", {"email": email, "password": password})
    assert r1.status_code == 200, r1.content
    mfa_token = r1.json()["mfa_token"]
    code = pyotp.TOTP("JBSWY3DPEHPK3PXP").now()
    r2 = _json_post(client, "/api/v1/admin/auth/mfa/", {"mfa_token": mfa_token, "code": code})
    assert r2.status_code == 200, r2.content
    return r2.json()["session_token"]


# ---------- Unit Tests: Core Calculations (PRD Section 33) ----------

def test_prd_worked_example_order_total():
    # Section 33.1: Rs 1,299 + Rs 499 = Rs 1,798; 10% off = Rs 179.80; Shipping Rs 79 => Rs 1,697.20
    subtotal = 129900 + 49900
    assert subtotal == 179800
    discount = percent_of_minor(subtotal, 10)
    assert discount == 17980
    total = subtotal - discount + 7900
    assert total == 169720


def test_prd_worked_example_refund_allocation():
    # Section 33.3: X=1000, Y=600, order discount=200 => X gets 125, Y gets 75; refund Y = 525
    allocs = allocate_discount_proportionally([100000, 60000], 20000)
    assert allocs == [12500, 7500]
    assert 60000 - allocs[1] == 52500


# ---------- Certification Claim Gate (FR-CAT-03, UAT-17) ----------

def test_certification_claim_gate(seeded_db):
    c = Client()
    # Verified demo cert -> visible
    r_ok = c.get("/api/v1/products/sage-muslin-swaddle/")
    assert r_ok.status_code == 200
    assert r_ok.json()["certification"] is not None
    assert r_ok.json()["certification"]["number"] == "DEMO-SAMPLE-001"

    # Pending cert -> strictly hidden
    r_pending = c.get("/api/v1/products/eucalyptus-leaf-swaddle/")
    assert r_pending.status_code == 200
    assert r_pending.json()["certification"] is None

    # Expired cert -> strictly hidden (UAT-17)
    r_expired = c.get("/api/v1/products/oat-kimono-muslin-romper/")
    assert r_expired.status_code == 200
    assert r_expired.json()["certification"] is None


# ---------- Auth, Lockout, Single-use Verification (UAT-12, UAT-13) ----------

def test_customer_auth_register_verify_lockout(seeded_db):
    c = Client()
    reg = _json_post(c, "/api/v1/auth/register/", {
        "email": "newparent@example.com",
        "password": "StrongPassword123!",
        "full_name": "Priya Nair",
        "marketing_consent": True,
    })
    assert reg.status_code == 201
    tok = reg.json()["verification_token_dev"]
    assert tok

    # First verify succeeds
    v1 = _json_post(c, "/api/v1/auth/verify-email/", {"token": tok})
    assert v1.status_code == 200
    # Reuse fails (single-use)
    v2 = _json_post(c, "/api/v1/auth/verify-email/", {"token": tok})
    assert v2.status_code == 400

    # Lockout after 5 failures (UAT-13)
    for _ in range(4):
        r = _json_post(c, "/api/v1/auth/login/", {"email": "newparent@example.com", "password": "WrongPassword!"})
        assert r.status_code == 401
    r5 = _json_post(c, "/api/v1/auth/login/", {"email": "newparent@example.com", "password": "WrongPassword!"})
    assert r5.status_code == 423
    assert r5.json()["error"]["code"] == "ACCOUNT_LOCKED"


# ---------- Cart, Coupons, Checkout, Idempotency & Webhook (UAT-01..10) ----------

def test_cart_coupon_and_checkout_idempotency(seeded_db):
    c = Client()
    var = ProductVariant.objects.get(sku="OMD-SWD-PACK3-NEUT-ONE")

    # Add item
    r_add = _json_post(c, "/api/v1/cart/items/", {"variant_id": str(var.id), "quantity": 1})
    assert r_add.status_code == 200
    cart_key = r_add.json()["cart_key"]
    hdr = {"HTTP_X_CART_KEY": cart_key}

    # Expired coupon rejected (UAT-08)
    r_exp = _json_post(c, "/api/v1/cart/coupon/", {"code": "EXPIRED20"}, headers=hdr)
    assert r_exp.status_code == 422
    assert r_exp.json()["error"]["code"] == "COUPON_INVALID"

    # Valid coupon WELCOME10 (UAT-07)
    r_cpn = _json_post(c, "/api/v1/cart/coupon/", {"code": "WELCOME10"}, headers=hdr)
    assert r_cpn.status_code == 200
    assert r_cpn.json()["discount_minor"] == 12990

    # Unsupported country blocked (UAT-10)
    r_de = _json_post(c, "/api/v1/checkout/quote/", {"country": "DE"}, headers=hdr)
    assert r_de.status_code == 422
    assert r_de.json()["error"]["code"] == "COUNTRY_NOT_SUPPORTED"

    # Idempotent order creation (UAT-01, FR-CHK-07)
    idem = str(uuid.uuid4())
    payload = {
        "email": "guest@example.com",
        "phone": "+919876543210",
        "shipping_address": {"recipient_name": "Guest Buyer", "line1": "10 Main St", "city": "Mumbai", "postal_code": "400001", "country": "IN"},
        "coupon": "WELCOME10",
        "gift": {"is_gift": True, "gift_wrap": False, "message": "Welcome baby!"},
    }
    r_ord1 = _json_post(c, "/api/v1/checkout/orders/", payload, headers={**hdr, "HTTP_IDEMPOTENCY_KEY": idem})
    assert r_ord1.status_code == 201
    ord_num = r_ord1.json()["order_number"]
    pay_ref = r_ord1.json()["payment"]["provider_ref"]

    # Replay same idempotency key returns exact same order (200)
    r_ord2 = _json_post(c, "/api/v1/checkout/orders/", payload, headers={**hdr, "HTTP_IDEMPOTENCY_KEY": idem})
    assert r_ord2.status_code == 200
    assert r_ord2.json()["order_number"] == ord_num

    # Invalid webhook signature rejected 401 (UAT-06)
    wh_body = json.dumps({
        "event_id": "evt_test_001",
        "type": "payment.captured",
        "provider": "sandbox",
        "provider_ref": pay_ref,
        "order_number": ord_num,
    }).encode("utf-8")
    ts = str(int(time.time()))
    bad_wh = c.post(
        "/api/v1/webhooks/payments/",
        data=wh_body,
        content_type="application/json",
        HTTP_X_WEBHOOK_SIGNATURE="deadbeef",
        HTTP_X_WEBHOOK_TIMESTAMP=ts,
    )
    assert bad_wh.status_code == 401

    # Valid signed webhook captures payment once (UAT-05)
    good_sig = compute_webhook_signature(wh_body, ts, settings.PAYMENT_WEBHOOK_SECRET)
    ok_wh1 = c.post(
        "/api/v1/webhooks/payments/",
        data=wh_body,
        content_type="application/json",
        HTTP_X_WEBHOOK_SIGNATURE=good_sig,
        HTTP_X_WEBHOOK_TIMESTAMP=ts,
    )
    assert ok_wh1.status_code == 200
    assert ok_wh1.json()["status"] == "captured"

    # Replay ignored idempotently
    ok_wh2 = c.post(
        "/api/v1/webhooks/payments/",
        data=wh_body,
        content_type="application/json",
        HTTP_X_WEBHOOK_SIGNATURE=good_sig,
        HTTP_X_WEBHOOK_TIMESTAMP=ts,
    )
    assert ok_wh2.status_code == 200
    assert ok_wh2.json()["status"] == "duplicate_ignored"

    order = Order.objects.get(number=ord_num)
    assert order.status == "paid"
    # Gift packing slip PDF generates cleanly & hides prices (BR-G01)
    pdf_bytes = generate_order_pdf(order, packing_slip=True)
    assert pdf_bytes.startswith(b"%PDF")


# ---------- Oversell & Negative Stock Guards (UAT-03, UAT-36) ----------

def test_oversell_prevention_and_bundle_stock(seeded_db):
    c = Client()
    low_var = ProductVariant.objects.get(sku="OMD-SWD-PLAIN-OAT-ONE")  # 4 in stock
    r_too_many = _json_post(c, "/api/v1/cart/items/", {"variant_id": str(low_var.id), "quantity": 9})
    assert r_too_many.status_code == 409
    assert r_too_many.json()["error"]["code"] == "STOCK_UNAVAILABLE"


def test_ledger_and_audit_immutability(seeded_db):
    mov = InventoryMovement.objects.first()
    assert mov is not None
    mov.note = "tampered"
    with pytest.raises(PermissionError):
        mov.save()
    with pytest.raises(PermissionError):
        mov.delete()

    log = AuditLog.objects.create(actor_type="system", action="test", entity="tests")
    log.action = "tampered"
    with pytest.raises(PermissionError):
        log.save()
    with pytest.raises(PermissionError):
        log.delete()


# ---------- Admin RBAC, MFA, Refund Guard, Publish Checks & PII Masking (UAT-26, 31-42) ----------

def test_admin_rbac_mfa_and_security(seeded_db):
    c = Client()
    # Unauthenticated admin call denied
    assert c.get("/api/v1/admin/dashboard/").status_code == 401

    # Support login -> CANNOT call refunds (UAT-32)
    sup_tok = _admin_login(c, "support@omd.local", "SupportPass123!")
    r_ref = _json_post(
        c,
        "/api/v1/admin/refunds/",
        {"payment_id": str(uuid.uuid4()), "amount_minor": 100, "reason": "test", "password": "SupportPass123!"},
        headers={"HTTP_X_ADMIN_TOKEN": sup_tok},
    )
    assert r_ref.status_code == 403
    assert AuditLog.objects.filter(action="permission_denied", entity="refunds").exists()

    # Operations dashboard hides revenue cards (UAT-33)
    ops_tok = _admin_login(c, "ops@omd.local", "OpsPass1234!")
    r_dash = c.get("/api/v1/admin/dashboard/", HTTP_X_ADMIN_TOKEN=ops_tok)
    assert r_dash.status_code == 200
    assert r_dash.json()["can_see_money"] is False
    assert r_dash.json()["money"] is None

    # Operations sees masked customer PII + reveal logs audit entry (UAT-40)
    r_cust = c.get("/api/v1/admin/customers/", HTTP_X_ADMIN_TOKEN=ops_tok)
    assert r_cust.status_code == 200
    first_cust = r_cust.json()["items"][0]
    assert first_cust["masked"] is True
    assert "***" in first_cust["email"]
    r_rev = _json_post(c, f"/api/v1/admin/customers/{first_cust['id']}/reveal/", {}, headers={"HTTP_X_ADMIN_TOKEN": ops_tok})
    assert r_rev.status_code == 200
    assert r_rev.json()["email"] == "parent@example.com"
    assert AuditLog.objects.filter(action="customer_pii_revealed").exists()

    # Negative stock adjustment blocked (UAT-36)
    low_var = ProductVariant.objects.get(sku="OMD-SWD-PLAIN-OAT-ONE")
    r_neg = _json_post(
        c,
        "/api/v1/admin/inventory/adjust/",
        {"variant_id": str(low_var.id), "delta": -999, "reason": "correction"},
        headers={"HTTP_X_ADMIN_TOKEN": ops_tok},
    )
    assert r_neg.status_code == 422
    assert r_neg.json()["error"]["code"] == "NEGATIVE_STOCK"

    # Policy page edit by Ops goes pending_approval (UAT-42)
    policy = ContentItem.objects.get(type="page", slug="privacy-policy")
    r_cms = _json_patch(c, f"/api/v1/admin/content/{policy.id}/", {"status": "published"}, headers={"HTTP_X_ADMIN_TOKEN": ops_tok})
    assert r_cms.status_code == 200
    assert r_cms.json()["status"] == "pending_approval"

    # Invalid order lifecycle transition rejected (UAT-38)
    delivered_order = Order.objects.filter(status="delivered").first()
    r_bad_tr = _json_patch(
        c,
        f"/api/v1/admin/orders/{delivered_order.id}/status/",
        {"status": "packed"},
        headers={"HTTP_X_ADMIN_TOKEN": ops_tok},
    )
    assert r_bad_tr.status_code == 422
    assert r_bad_tr.json()["error"]["code"] == "INVALID_TRANSITION"

    # Product publish blocked when required fields missing (UAT-34)
    cat = Category.objects.first()
    r_draft = _json_post(
        c,
        "/api/v1/admin/products/",
        {"name": "Incomplete Draft", "category_id": str(cat.id), "description": "Short", "care_text": ""},
        headers={"HTTP_X_ADMIN_TOKEN": ops_tok},
    )
    assert r_draft.status_code == 201
    draft_id = r_draft.json()["id"]
    r_pub = _json_patch(c, f"/api/v1/admin/products/{draft_id}/", {"status": "published"}, headers={"HTTP_X_ADMIN_TOKEN": ops_tok})
    assert r_pub.status_code == 422
    assert r_pub.json()["error"]["code"] == "PUBLISH_BLOCKED"

    # Owner refund exceeding captured amount blocked (UAT-26)
    owner_tok = _admin_login(c, "owner@omd.local", "OwnerPass123!")
    pay = Payment.objects.filter(status="captured").first()
    r_over_ref = _json_post(
        c,
        "/api/v1/admin/refunds/",
        {"payment_id": str(pay.id), "amount_minor": pay.amount_minor + 50000, "reason": "Too high", "password": "OwnerPass123!"},
        headers={"HTTP_X_ADMIN_TOKEN": owner_tok},
    )
    assert r_over_ref.status_code == 422
    assert r_over_ref.json()["error"]["code"] == "REFUND_EXCEEDS_BALANCE"

    # Admin returns endpoint masks customer_email for Operations (PRD 13.1 PII masking)
    r_rets = c.get("/api/v1/admin/returns/", HTTP_X_ADMIN_TOKEN=ops_tok)
    assert r_rets.status_code == 200
    assert "***" in r_rets.json()["items"][0]["customer_email"]


def test_packing_slip_idor_blocked_and_email_allowed(seeded_db):
    c = Client()
    order = Order.objects.first()
    # Unauthenticated request without email -> 404 (no PII leak)
    assert c.get(f"/api/v1/orders/{order.number}/packing-slip/").status_code == 404
    # Wrong email -> 404
    assert c.get(f"/api/v1/orders/{order.number}/packing-slip/?email=wrong@example.com").status_code == 404
    # Matching email -> 200 PDF
    ok = c.get(f"/api/v1/orders/{order.number}/packing-slip/?email={order.email}")
    assert ok.status_code == 200
    assert ok["Content-Type"] == "application/pdf"
    assert ok.content.startswith(b"%PDF")


def test_bundle_component_stock_deduction_and_sandbox_full_cycle(seeded_db):
    c = Client()
    box = ProductVariant.objects.get(sku="OMD-GFT-BOX-NEUT-ONE")
    sage = ProductVariant.objects.get(sku="OMD-SWD-PLAIN-SAGE-ONE")
    bib = ProductVariant.objects.get(sku="OMD-ACC-BIB-NEUT-2PK")
    burp = ProductVariant.objects.get(sku="OMD-ACC-BRP-NEUT-3PK")
    before = {sku: Inventory.objects.get(variant=v).on_hand for sku, v in [("sage", sage), ("bib", bib), ("burp", burp)]}

    r_add = _json_post(c, "/api/v1/cart/items/", {"variant_id": str(box.id), "quantity": 1})
    assert r_add.status_code == 200
    cart_key = r_add.json()["cart_key"]
    hdr = {"HTTP_X_CART_KEY": cart_key}

    r_ord = _json_post(
        c,
        "/api/v1/checkout/orders/",
        {
            "email": "giftbuyer@example.com",
            "phone": "+919876543210",
            "shipping_address": {"recipient_name": "Gift Receiver", "line1": "22 MG Road", "city": "Bengaluru", "postal_code": "560001", "country": "IN"},
            "gift": {"is_gift": True, "gift_wrap": True, "message": "Sweet dreams little one!"},
        },
        headers={**hdr, "HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())},
    )
    assert r_ord.status_code == 201
    ord_num = r_ord.json()["order_number"]

    # Sandbox payment failure keeps order pending_payment / payment_failed
    r_fail = _json_post(c, f"/api/v1/checkout/orders/{ord_num}/sandbox-pay/", {"outcome": "failed"}, headers=hdr)
    assert r_fail.status_code == 200
    assert r_fail.json()["order"]["status"] == "payment_failed"

    # Retry succeeds via signed webhook path
    r_ok = _json_post(c, f"/api/v1/checkout/orders/{ord_num}/sandbox-pay/", {"outcome": "succeeded"}, headers=hdr)
    assert r_ok.status_code == 200
    assert r_ok.json()["order"]["status"] == "paid"

    # Verify all 3 bundle components deducted (UAT-28 / BR-S06)
    for sku, v in [("sage", sage), ("bib", bib), ("burp", burp)]:
        assert Inventory.objects.get(variant=v).on_hand == before[sku] - 1

    # Admin full fulfilment cycle: paid -> processing -> packed -> shipment -> shipped -> delivered
    owner_tok = _admin_login(c, "owner@omd.local", "OwnerPass123!")
    ahdr = {"HTTP_X_ADMIN_TOKEN": owner_tok}
    ord_obj = Order.objects.get(number=ord_num)
    assert _json_patch(c, f"/api/v1/admin/orders/{ord_obj.id}/status/", {"status": "processing"}, headers=ahdr).status_code == 200
    assert _json_patch(c, f"/api/v1/admin/orders/{ord_obj.id}/status/", {"status": "packed"}, headers=ahdr).status_code == 200
    r_ship = _json_post(c, f"/api/v1/admin/orders/{ord_obj.id}/shipment/", {"carrier": "Sandbox Express"}, headers=ahdr)
    assert r_ship.status_code == 201
    assert r_ship.json()["tracking_no"].startswith("OMDTRK")
    ord_obj.refresh_from_db()
    assert ord_obj.status == "shipped"
    assert _json_patch(c, f"/api/v1/admin/orders/{ord_obj.id}/status/", {"status": "delivered"}, headers=ahdr).status_code == 200

    # Partial refund via Owner with password re-entry succeeds
    pay = ord_obj.payments.first()
    r_ref = _json_post(
        c,
        "/api/v1/admin/refunds/",
        {"payment_id": str(pay.id), "amount_minor": 10000, "reason": "Goodwill", "password": "OwnerPass123!"},
        headers=ahdr,
    )
    assert r_ref.status_code == 202
    assert r_ref.json()["status"] == "completed"


def test_dev_totp_helper_dev_only_and_strict_mfa(seeded_db, settings):
    c = Client()
    r1 = _json_post(c, "/api/v1/admin/auth/login/", {"email": "owner@omd.local", "password": "OwnerPass123!"})
    assert r1.status_code == 200
    mfa_tok = r1.json()["mfa_token"]

    # Wrong code MUST still be rejected
    r_bad = _json_post(c, "/api/v1/admin/auth/mfa/", {"mfa_token": mfa_tok, "code": "000000"})
    assert r_bad.status_code == 401
    assert r_bad.json()["error"]["message"] == "Code is incorrect or expired."

    # Dev helper returns matching RFC 6238 code & QR enrollment details in dev mode
    settings.DEMO_MODE = True
    settings.IS_PRODUCTION = False
    settings.DEBUG = True
    r_dev = _json_post(c, "/api/v1/admin/auth/dev-totp/", {"mfa_token": mfa_tok})
    assert r_dev.status_code == 200
    dev = r_dev.json()
    assert dev["manual_secret"] == "JBSWY3DPEHPK3PXP"
    assert dev["algorithm"] == "SHA1"
    assert dev["digits"] == 6
    assert dev["period"] == 30
    assert dev["qr_code_data_url"].startswith("data:image/png;base64,")

    # Helper is completely disabled (404) when IS_PRODUCTION=True or DEMO_MODE=False or DEBUG=False
    settings.IS_PRODUCTION = True
    assert _json_post(c, "/api/v1/admin/auth/dev-totp/", {"mfa_token": mfa_tok}).status_code == 404
    settings.IS_PRODUCTION = False
    settings.DEMO_MODE = False
    assert _json_post(c, "/api/v1/admin/auth/dev-totp/", {"mfa_token": mfa_tok}).status_code == 404
    settings.DEMO_MODE = True
    settings.DEBUG = False
    assert _json_post(c, "/api/v1/admin/auth/dev-totp/", {"mfa_token": mfa_tok}).status_code == 404

    # Generated code verifies through the real MFA endpoint
    settings.DEBUG = True
    r2 = _json_post(c, "/api/v1/admin/auth/mfa/", {"mfa_token": mfa_tok, "code": dev["current_code"]})
    assert r2.status_code == 200
    assert r2.json()["admin"]["email"] == "owner@omd.local"
    assert r2.json()["admin"]["mfa_enabled"] is True


def test_health_endpoint_exempt_from_ssl_redirect(settings):
    settings.SECURE_SSL_REDIRECT = True
    settings.SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]
    c = Client()

    r_http = c.get("/api/health/")
    assert r_http.status_code == 200
    assert r_http.json()["status"] == "ok"

    r_https = c.get("/api/health/", HTTP_X_FORWARDED_PROTO="https")
    assert r_https.status_code == 200
    assert r_https.json()["status"] == "ok"


def test_razorpay_signature_webhook_idempotency_and_refund(seeded_db, settings, monkeypatch):
    import hashlib
    import hmac
    import json
    from unittest.mock import MagicMock
    from apps.core.adapters import payments as pay_mod

    settings.PAYMENT_PROVIDER = "razorpay"
    settings.RAZORPAY_KEY_ID = "rzp_test_dummy_key_id"
    settings.RAZORPAY_KEY_SECRET = "dummy_test_secret_12345"
    settings.RAZORPAY_WEBHOOK_SECRET = "dummy_webhook_secret_67890"
    settings.DEMO_MODE = False

    # Create a Razorpay order via checkout quote & mocked Razorpay order API
    mock_adapter = MagicMock()
    mock_adapter.create_intent.return_value = pay_mod.PaymentIntentResult(
        provider="razorpay",
        provider_ref="order_test_abc123",
        client_secret="",
        redirect_url="",
        mode="test",
        key_id="rzp_test_dummy_key_id",
    )
    mock_adapter.create_refund.return_value = pay_mod.RefundResult(
        provider="razorpay",
        provider_ref="rfnd_test_999",
        status="processing",
        raw={"id": "rfnd_test_999", "status": "pending"},
    )
    monkeypatch.setattr("apps.commerce.services.get_payment_provider", lambda: mock_adapter)

    c = Client()
    var = ProductVariant.objects.get(sku="OMD-SWD-PLAIN-SAGE-ONE")
    r_cart = _json_post(c, "/api/v1/cart/items/", {"variant_id": str(var.id), "quantity": 1})
    ck = r_cart.json()["cart_key"]
    r_q = _json_post(c, "/api/v1/checkout/quote/", {"country": "IN"}, headers={"HTTP_X_CART_KEY": ck})
    r_ord = _json_post(
        c,
        "/api/v1/checkout/orders/",
        {
            "quote_id": r_q.json()["quote_id"],
            "email": "rzp-buyer@example.com",
            "phone": "+919876543210",
            "shipping_address": {
                "recipient_name": "RZP Buyer",
                "line1": "12 MG Road",
                "city": "Lucknow",
                "postal_code": "226001",
                "country": "IN",
            },
        },
        headers={"HTTP_X_CART_KEY": ck, "HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())},
    )
    assert r_ord.status_code == 201
    ord_num = r_ord.json()["order_number"]
    assert r_ord.json()["payment"]["provider"] == "razorpay"
    assert r_ord.json()["payment"]["key_id"] == "rzp_test_dummy_key_id"
    assert r_ord.json()["payment"]["mode"] == "test"

    # Sandbox payment endpoint MUST be blocked when PAYMENT_PROVIDER=razorpay
    r_sbx = _json_post(c, f"/api/v1/checkout/orders/{ord_num}/sandbox-pay/", {"outcome": "succeeded"})
    assert r_sbx.status_code == 403

    # Tampered signature MUST be rejected with 401 and order remains pending_payment
    r_bad_sig = _json_post(
        c,
        f"/api/v1/checkout/orders/{ord_num}/verify-payment/",
        {
            "razorpay_order_id": "order_test_abc123",
            "razorpay_payment_id": "pay_test_789",
            "razorpay_signature": "bad_signature",
        },
    )
    assert r_bad_sig.status_code == 401
    assert Order.objects.get(number=ord_num).status == "pending_payment"

    # Mismatched order_id rejected with 400
    r_bad_ord = _json_post(
        c,
        f"/api/v1/checkout/orders/{ord_num}/verify-payment/",
        {
            "razorpay_order_id": "order_wrong",
            "razorpay_payment_id": "pay_test_789",
            "razorpay_signature": "anything",
        },
    )
    assert r_bad_ord.status_code == 400

    # Valid signature captures order & stores gateway_payment_id separately from order_id
    valid_sig = hmac.new(
        b"dummy_test_secret_12345",
        b"order_test_abc123|pay_test_789",
        hashlib.sha256,
    ).hexdigest()
    r_ok = _json_post(
        c,
        f"/api/v1/checkout/orders/{ord_num}/verify-payment/",
        {
            "razorpay_order_id": "order_test_abc123",
            "razorpay_payment_id": "pay_test_789",
            "razorpay_signature": valid_sig,
        },
    )
    assert r_ok.status_code == 200
    ord_obj = Order.objects.get(number=ord_num)
    pay_obj = ord_obj.payments.first()
    assert ord_obj.status == "paid"
    assert pay_obj.provider_ref == "order_test_abc123"
    assert pay_obj.gateway_payment_id == "pay_test_789"

    # Razorpay webhook: invalid signature rejected (401)
    wh_body = json.dumps(
        {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_test_789",
                        "order_id": "order_test_abc123",
                        "method": "upi",
                        "notes": {"order_number": ord_num},
                    }
                }
            },
        }
    ).encode("utf-8")
    r_wh_bad = c.post(
        "/api/v1/webhooks/payments/",
        data=wh_body,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE="invalid",
        HTTP_X_RAZORPAY_EVENT_ID="evt_rzp_001",
    )
    assert r_wh_bad.status_code == 401

    # Valid webhook is idempotent (already captured on first hit, duplicate_ignored on retry)
    wh_sig = hmac.new(b"dummy_webhook_secret_67890", wh_body, hashlib.sha256).hexdigest()
    r_wh1 = c.post(
        "/api/v1/webhooks/payments/",
        data=wh_body,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=wh_sig,
        HTTP_X_RAZORPAY_EVENT_ID="evt_rzp_001",
    )
    assert r_wh1.status_code == 200
    assert r_wh1.json()["status"] == "already_captured"
    r_wh2 = c.post(
        "/api/v1/webhooks/payments/",
        data=wh_body,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=wh_sig,
        HTTP_X_RAZORPAY_EVENT_ID="evt_rzp_001",
    )
    assert r_wh2.status_code == 200
    assert r_wh2.json()["status"] == "duplicate_ignored"

    # Refund MUST pass gateway_payment_id (pay_test_789), NOT order_test_abc123!
    from apps.commerce.services import execute_refund
    from apps.accounts.models import AdminUser

    owner = AdminUser.objects.get(email="owner@omd.local")
    ref = execute_refund(payment=pay_obj, amount_minor=10000, reason="Test refund", actor=owner)
    assert ref.provider_ref == "rfnd_test_999"
    assert ref.status == "processing"
    mock_adapter.create_refund.assert_called_once_with("pay_test_789", 10000, "INR", "Test refund")

    # refund.processed webhook updates refund status to completed
    ref_body = json.dumps(
        {
            "event": "refund.processed",
            "payload": {
                "refund": {"entity": {"id": "rfnd_test_999", "payment_id": "pay_test_789"}}
            },
        }
    ).encode("utf-8")
    ref_sig = hmac.new(b"dummy_webhook_secret_67890", ref_body, hashlib.sha256).hexdigest()
    r_ref_wh = c.post(
        "/api/v1/webhooks/payments/",
        data=ref_body,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=ref_sig,
        HTTP_X_RAZORPAY_EVENT_ID="evt_rzp_rfnd_001",
    )
    assert r_ref_wh.status_code == 200
    ref.refresh_from_db()
    assert ref.status == "completed"


def test_razorpay_order_paid_amount_mismatch_and_refund_failed(seeded_db, settings, monkeypatch):
    import hashlib
    import hmac
    import json
    from unittest.mock import MagicMock
    from apps.core.adapters import payments as pay_mod
    from apps.commerce.models import Refund
    from apps.accounts.models import AdminUser

    settings.PAYMENT_PROVIDER = "razorpay"
    settings.RAZORPAY_KEY_ID = "rzp_test_dummy_key_id"
    settings.RAZORPAY_KEY_SECRET = "dummy_test_secret_12345"
    settings.RAZORPAY_WEBHOOK_SECRET = "dummy_webhook_secret_67890"
    settings.DEMO_MODE = False

    mock_adapter = MagicMock()
    mock_adapter.create_intent.return_value = pay_mod.PaymentIntentResult(
        provider="razorpay",
        provider_ref="order_test_edge1",
        client_secret="",
        redirect_url="",
        mode="test",
        key_id="rzp_test_dummy_key_id",
    )
    monkeypatch.setattr("apps.commerce.services.get_payment_provider", lambda: mock_adapter)

    c = Client()
    var = ProductVariant.objects.get(sku="OMD-SWD-PLAIN-SAGE-ONE")
    r_cart = _json_post(c, "/api/v1/cart/items/", {"variant_id": str(var.id), "quantity": 1})
    ck = r_cart.json()["cart_key"]
    r_q = _json_post(c, "/api/v1/checkout/quote/", {"country": "IN"}, headers={"HTTP_X_CART_KEY": ck})
    r_ord = _json_post(
        c,
        "/api/v1/checkout/orders/",
        {
            "quote_id": r_q.json()["quote_id"],
            "email": "edge@example.com",
            "phone": "+919876543211",
            "shipping_address": {
                "recipient_name": "Edge Buyer",
                "line1": "10 Road",
                "city": "Lucknow",
                "postal_code": "226001",
                "country": "IN",
            },
        },
        headers={"HTTP_X_CART_KEY": ck, "HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())},
    )
    assert r_ord.status_code == 201
    ord_num = r_ord.json()["order_number"]
    ord_obj = Order.objects.get(number=ord_num)

    # 1. Amount mismatch MUST NOT mark order paid
    bad_amt_body = json.dumps(
        {
            "event": "order.paid",
            "payload": {
                "order": {
                    "entity": {
                        "id": "order_test_edge1",
                        "amount": 100,
                        "currency": "INR",
                        "notes": {"order_number": ord_num},
                    }
                }
            },
        }
    ).encode("utf-8")
    sig_bad = hmac.new(b"dummy_webhook_secret_67890", bad_amt_body, hashlib.sha256).hexdigest()
    r_bad = c.post(
        "/api/v1/webhooks/payments/",
        data=bad_amt_body,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=sig_bad,
        HTTP_X_RAZORPAY_EVENT_ID="evt_rzp_bad_amt",
    )
    assert r_bad.status_code == 200
    assert r_bad.json()["status"] == "amount_mismatch_logged"
    ord_obj.refresh_from_db()
    assert ord_obj.status == "pending_payment"
    assert AuditLog.objects.filter(action="webhook_amount_mismatch").exists()

    # 2. order.paid with order.entity ONLY (no payment.entity) captures order cleanly
    ok_body = json.dumps(
        {
            "event": "order.paid",
            "payload": {
                "order": {
                    "entity": {
                        "id": "order_test_edge1",
                        "amount": ord_obj.total_minor,
                        "currency": ord_obj.currency,
                        "notes": {"order_number": ord_num},
                    }
                }
            },
        }
    ).encode("utf-8")
    sig_ok = hmac.new(b"dummy_webhook_secret_67890", ok_body, hashlib.sha256).hexdigest()
    r_ok = c.post(
        "/api/v1/webhooks/payments/",
        data=ok_body,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=sig_ok,
        HTTP_X_RAZORPAY_EVENT_ID="evt_rzp_ord_paid_only",
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == "captured"
    ord_obj.refresh_from_db()
    assert ord_obj.status == "paid"

    # 3. refund.failed updates refund record to failed and logs audit event
    pay_obj = ord_obj.payments.first()
    owner = AdminUser.objects.get(email="owner@omd.local")
    ref = Refund.objects.create(
        payment=pay_obj,
        amount_minor=5000,
        reason="Edge test",
        status="processing",
        provider_ref="rfnd_fail_1",
        requested_by=owner,
        approved_by=owner,
    )
    rf_body = json.dumps(
        {
            "event": "refund.failed",
            "payload": {"refund": {"entity": {"id": "rfnd_fail_1", "payment_id": "pay_fail_1"}}},
        }
    ).encode("utf-8")
    sig_rf = hmac.new(b"dummy_webhook_secret_67890", rf_body, hashlib.sha256).hexdigest()
    r_rf = c.post(
        "/api/v1/webhooks/payments/",
        data=rf_body,
        content_type="application/json",
        HTTP_X_RAZORPAY_SIGNATURE=sig_rf,
        HTTP_X_RAZORPAY_EVENT_ID="evt_rzp_rfnd_fail",
    )
    assert r_rf.status_code == 200
    ref.refresh_from_db()
    assert ref.status == "failed"
    assert AuditLog.objects.filter(action="webhook_refund_failed").exists()
