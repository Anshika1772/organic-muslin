"""Tests for Resend email adapter, Shiprocket shipping adapter (dry-run safety), and STORE_MODE=test_closed."""
import io
import json
import urllib.error
import uuid
from unittest.mock import MagicMock

import pytest
from django.core.management import call_command
from django.test import Client

from apps.catalog.models import ProductVariant
from apps.commerce.models import CheckoutQuote, Order, Payment
from apps.core.adapters import payments as pay_mod
from apps.core.adapters.notifications import send_email_via_adapter
from apps.core.adapters.shipping import ShiprocketShippingAdapter, get_shipping_provider
from apps.inventory.models import Inventory, InventoryMovement


def _json_post(client, url, data, headers=None):
    return client.post(url, data=json.dumps(data), content_type="application/json", **(headers or {}))


class _FakeHTTPResp:
    def __init__(self, body: dict):
        self._raw = json.dumps(body).encode("utf-8")

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


# ---------- Resend Email Adapter Tests ----------

def test_resend_email_missing_key_fails(settings):
    settings.EMAIL_PROVIDER = "resend"
    settings.RESEND_API_KEY = ""
    settings.EMAIL_FROM_ADDRESS = "hello@example.invalid"
    with pytest.raises(RuntimeError, match="RESEND_API_KEY"):
        send_email_via_adapter("buyer@example.invalid", "Hi", "Body")


def test_resend_email_sends_expected_payload(settings, monkeypatch):
    settings.EMAIL_PROVIDER = "resend"
    settings.RESEND_API_KEY = "re_test_dummy_key"
    settings.EMAIL_FROM_ADDRESS = "Mridu Sut <orders@example.invalid>"

    captured = {}

    def fake_urlopen(req, timeout=15):
        captured["url"] = req.full_url
        captured["auth"] = req.get_header("Authorization")
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeHTTPResp({"id": "re_msg_12345"})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    res = send_email_via_adapter("buyer@example.invalid", "Order Confirmed", "Thanks!", "<p>Thanks!</p>")
    assert res.status == "sent"
    assert res.provider_ref == "re_msg_12345"
    assert res.detail == "resend_sent"
    assert captured["url"] == "https://api.resend.com/emails"
    assert captured["auth"] == "Bearer re_test_dummy_key"
    assert captured["body"]["to"] == ["buyer@example.invalid"]
    assert captured["body"]["html"] == "<p>Thanks!</p>"


def test_resend_email_http_error_raises(settings, monkeypatch):
    settings.EMAIL_PROVIDER = "resend"
    settings.RESEND_API_KEY = "re_test_dummy_key"
    settings.EMAIL_FROM_ADDRESS = "orders@example.invalid"

    def fake_urlopen(req, timeout=15):
        raise urllib.error.HTTPError(
            req.full_url, 403, "Forbidden", hdrs=None, fp=io.BytesIO(b'{"message":"domain not verified"}')
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    with pytest.raises(RuntimeError, match="Resend API error HTTP 403"):
        send_email_via_adapter("buyer@example.invalid", "Hi", "Body")


# ---------- Shiprocket Shipping Adapter Tests ----------

def test_shiprocket_missing_credentials_fails(settings):
    settings.SHIPPING_PROVIDER = "shiprocket"
    settings.SHIPROCKET_API_TOKEN = ""
    settings.SHIPROCKET_EMAIL = ""
    settings.SHIPROCKET_PASSWORD = ""
    with pytest.raises(RuntimeError, match="SHIPROCKET_API_TOKEN"):
        get_shipping_provider()


def test_shiprocket_dry_run_never_books_real_shipment(settings, monkeypatch):
    settings.SHIPPING_PROVIDER = "shiprocket"
    settings.SHIPROCKET_API_TOKEN = "dummy_sr_token"
    settings.SHIPROCKET_LIVE_BOOKING_ENABLED = False

    mock_open = MagicMock(side_effect=AssertionError("Must NOT call Shiprocket API in dry-run mode"))
    monkeypatch.setattr("urllib.request.urlopen", mock_open)

    adapter = get_shipping_provider()
    assert isinstance(adapter, ShiprocketShippingAdapter)
    res = adapter.create_shipment(
        "OMD-2612-000099",
        {"recipient_name": "Test Buyer", "line1": "12 MG Road", "city": "Lucknow", "postal_code": "226001", "country": "IN"},
        weight_g=350,
    )
    assert res.mode == "shiprocket_dry_run"
    assert res.tracking_no.startswith("SRDRY-")
    assert "No Real Shipment" in res.service
    mock_open.assert_not_called()


def test_shiprocket_live_booking_when_explicitly_enabled(settings, monkeypatch):
    settings.SHIPPING_PROVIDER = "shiprocket"
    settings.SHIPROCKET_EMAIL = "ops@example.invalid"
    settings.SHIPROCKET_PASSWORD = "dummy_password"
    settings.SHIPROCKET_API_TOKEN = ""
    settings.SHIPROCKET_PICKUP_LOCATION = "Primary"
    settings.SHIPROCKET_LIVE_BOOKING_ENABLED = True

    calls = []

    def fake_urlopen(req, timeout=20):
        calls.append(req.full_url)
        if req.full_url.endswith("/auth/login"):
            return _FakeHTTPResp({"token": "sr_jwt_abc"})
        return _FakeHTTPResp({"order_id": 555, "shipment_id": 777, "awb_code": "AWB123456", "courier_name": "Delhivery"})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    res = get_shipping_provider().create_shipment(
        "OMD-2612-000100",
        {"recipient_name": "Test Buyer", "line1": "12 MG Road", "city": "Lucknow", "postal_code": "226001", "country": "IN", "email": "b@example.invalid", "phone": "+919876543210", "order_total": 999},
        weight_g=400,
    )
    assert res.mode == "shiprocket_live"
    assert res.tracking_no == "AWB123456"
    assert res.carrier == "Delhivery"
    assert len(calls) == 2


# ---------- STORE_MODE=test_closed Backend Gate Tests ----------

@pytest.fixture
def closed_store_setup(db):
    call_command("seed_demo_data")
    c = Client()
    var = ProductVariant.objects.get(sku="OMD-SWD-PLAIN-SAGE-ONE")
    r_cart = _json_post(c, "/api/v1/cart/items/", {"variant_id": str(var.id), "quantity": 1})
    assert r_cart.status_code == 200
    return {"client": c, "var": var, "cart_key": r_cart.json()["cart_key"]}


def test_store_mode_test_closed_blocks_public_and_fails_closed(closed_store_setup, settings, monkeypatch):
    c = closed_store_setup["client"]
    ck = closed_store_setup["cart_key"]
    var = closed_store_setup["var"]

    settings.DJANGO_ENV = "production"
    settings.IS_PRODUCTION = True
    settings.DEMO_MODE = False
    settings.PAYMENT_PROVIDER = "razorpay"

    mock_adapter = MagicMock()
    monkeypatch.setattr("apps.commerce.services.get_payment_provider", lambda: mock_adapter)

    orders_before = Order.objects.count()
    quotes_before = CheckoutQuote.objects.count()
    payments_before = Payment.objects.count()
    moves_before = InventoryMovement.objects.count()
    res_before = Inventory.objects.get(variant=var, location="main").reserved

    # Missing / unknown STORE_MODE in production MUST default to closed
    for bad_mode in ("", "unknown_mode", "test_closed"):
        settings.STORE_MODE = bad_mode
        settings.TEST_CHECKOUT_ACCESS_KEY = ""
        r_q = _json_post(c, "/api/v1/checkout/quote/", {"country": "IN"}, headers={"HTTP_X_CART_KEY": ck})
        assert r_q.status_code == 503
        assert r_q.json()["error"]["code"] == "CHECKOUT_CLOSED"

        r_o = _json_post(
            c,
            "/api/v1/checkout/orders/",
            {
                "email": "pub@example.com",
                "phone": "+919876543210",
                "shipping_address": {"recipient_name": "Public", "line1": "1 St", "city": "Delhi", "postal_code": "110001", "country": "IN"},
            },
            headers={"HTTP_X_CART_KEY": ck, "HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())},
        )
        assert r_o.status_code == 503
        assert r_o.json()["error"]["code"] == "CHECKOUT_CLOSED"

    # Configured key with WRONG header -> still blocked
    settings.STORE_MODE = "test_closed"
    settings.TEST_CHECKOUT_ACCESS_KEY = "tester-secret-xyz-123"
    r_wrong = _json_post(
        c,
        "/api/v1/checkout/quote/",
        {"country": "IN"},
        headers={"HTTP_X_CART_KEY": ck, "HTTP_X_TEST_CHECKOUT_KEY": "wrong-key"},
    )
    assert r_wrong.status_code == 503
    assert r_wrong.json()["error"]["code"] == "CHECKOUT_CLOSED"

    # Browsing, cart, and config stay 200; secret key NEVER leaked in /config/
    assert c.get("/api/v1/products/").status_code == 200
    assert c.get("/api/v1/cart/", HTTP_X_CART_KEY=ck).status_code == 200
    cfg = c.get("/api/v1/config/").json()
    assert cfg["store_mode"] == "test_closed"
    assert "tester-secret-xyz-123" not in json.dumps(cfg)

    # Zero side effects
    assert Order.objects.count() == orders_before
    assert CheckoutQuote.objects.count() == quotes_before
    assert Payment.objects.count() == payments_before
    assert InventoryMovement.objects.count() == moves_before
    assert Inventory.objects.get(variant=var, location="main").reserved == res_before
    mock_adapter.create_intent.assert_not_called()


def test_store_mode_test_closed_allows_authorized_tester_only(closed_store_setup, settings, monkeypatch):
    c = closed_store_setup["client"]
    ck = closed_store_setup["cart_key"]

    settings.DJANGO_ENV = "production"
    settings.IS_PRODUCTION = True
    settings.DEMO_MODE = False
    settings.PAYMENT_PROVIDER = "razorpay"
    settings.STORE_MODE = "test_closed"
    settings.TEST_CHECKOUT_ACCESS_KEY = "tester-secret-xyz-123"

    mock_adapter = MagicMock()
    mock_adapter.create_intent.return_value = pay_mod.PaymentIntentResult(
        provider="razorpay",
        provider_ref="order_test_gate_ok",
        client_secret="",
        redirect_url="",
        mode="test",
        key_id="rzp_test_dummy_key_id",
    )
    monkeypatch.setattr("apps.commerce.services.get_payment_provider", lambda: mock_adapter)

    hdrs = {"HTTP_X_CART_KEY": ck, "HTTP_X_TEST_CHECKOUT_KEY": "tester-secret-xyz-123"}
    r_q = _json_post(c, "/api/v1/checkout/quote/", {"country": "IN"}, headers=hdrs)
    assert r_q.status_code == 200

    hdrs["HTTP_IDEMPOTENCY_KEY"] = str(uuid.uuid4())
    r_o = _json_post(
        c,
        "/api/v1/checkout/orders/",
        {
            "quote_id": r_q.json()["quote_id"],
            "email": "tester@example.com",
            "phone": "+919876543210",
            "shipping_address": {"recipient_name": "Tester", "line1": "1 St", "city": "Delhi", "postal_code": "110001", "country": "IN"},
        },
        headers=hdrs,
    )
    assert r_o.status_code == 201
    assert r_o.json()["payment"]["provider"] == "razorpay"
    mock_adapter.create_intent.assert_called_once()


# ---------- Browser Test-Access Cookie Gate Security Tests ----------

def test_browser_test_access_csrf_origin_missing_config_and_rate_limit(closed_store_setup, settings, caplog):
    from django.core.cache import cache

    cache.clear()
    c = closed_store_setup["client"]
    ck = closed_store_setup["cart_key"]

    settings.DJANGO_ENV = "production"
    settings.IS_PRODUCTION = True
    settings.DEMO_MODE = False
    settings.PAYMENT_PROVIDER = "razorpay"
    settings.STORE_MODE = "test_closed"
    settings.TEST_CHECKOUT_ACCESS_KEY = "super-secret-browser-key-999"
    settings.TEST_ACCESS_MAX_FAILED_ATTEMPTS = 5
    settings.TEST_ACCESS_LOCKOUT_SECONDS = 900

    # 1. Missing CSRF cookie/header -> 403
    r_no_csrf = _json_post(c, "/api/v1/checkout/test-access/", {"access_key": "super-secret-browser-key-999"})
    assert r_no_csrf.status_code == 403
    assert "omd_test_access" not in r_no_csrf.cookies

    # 2. Fetch CSRF token via GET (never leaks key)
    r_get = c.get("/api/v1/checkout/test-access/")
    assert r_get.status_code == 200
    assert r_get.json()["unlocked"] is False
    csrf_tok = r_get.json()["csrf_token"]
    assert "super-secret-browser-key-999" not in json.dumps(r_get.json())

    # 3. Cross-origin POST rejected even with valid CSRF token
    r_xo = _json_post(
        c,
        "/api/v1/checkout/test-access/",
        {"access_key": "super-secret-browser-key-999"},
        headers={"HTTP_X_CSRFTOKEN": csrf_tok, "HTTP_ORIGIN": "https://evil.example.invalid"},
    )
    assert r_xo.status_code == 403

    # 4. Missing TEST_CHECKOUT_ACCESS_KEY config stays closed (503)
    settings.TEST_CHECKOUT_ACCESS_KEY = ""
    r_nocfg = _json_post(
        c,
        "/api/v1/checkout/test-access/",
        {"access_key": "anything"},
        headers={"HTTP_X_CSRFTOKEN": csrf_tok},
    )
    assert r_nocfg.status_code == 503
    assert r_nocfg.json()["error"]["code"] == "CHECKOUT_CLOSED"

    # 5. Wrong key -> 403 (first 4), then 429 on 5th failed attempt; key NEVER logged
    settings.TEST_CHECKOUT_ACCESS_KEY = "super-secret-browser-key-999"
    caplog.clear()
    wrong_attempt = "my-typed-secret-attempt-777"
    for idx in range(5):
        r_bad = _json_post(
            c,
            "/api/v1/checkout/test-access/",
            {"access_key": wrong_attempt},
            headers={"HTTP_X_CSRFTOKEN": csrf_tok, "HTTP_X_FORWARDED_FOR": "203.0.113.42"},
        )
        assert "omd_test_access" not in r_bad.cookies
        if idx < 4:
            assert r_bad.status_code == 403
        else:
            assert r_bad.status_code == 429
            assert r_bad.get("Retry-After") == "900"

    # Even the CORRECT key is rate-limited during lockout window
    r_locked = _json_post(
        c,
        "/api/v1/checkout/test-access/",
        {"access_key": "super-secret-browser-key-999"},
        headers={"HTTP_X_CSRFTOKEN": csrf_tok, "HTTP_X_FORWARDED_FOR": "203.0.113.42"},
    )
    assert r_locked.status_code == 429
    assert wrong_attempt not in caplog.text
    assert "super-secret-browser-key-999" not in caplog.text

    # Checkout remains closed
    r_q = _json_post(c, "/api/v1/checkout/quote/", {"country": "IN"}, headers={"HTTP_X_CART_KEY": ck})
    assert r_q.status_code == 503
    assert r_q.json()["error"]["code"] == "CHECKOUT_CLOSED"


def test_browser_test_access_cookie_unlocks_and_invalidates_on_tamper_expiry_rotation(closed_store_setup, settings, monkeypatch):
    import time
    from django.core.cache import cache

    cache.clear()
    c = closed_store_setup["client"]
    ck = closed_store_setup["cart_key"]

    settings.DJANGO_ENV = "production"
    settings.IS_PRODUCTION = True
    settings.DEMO_MODE = False
    settings.PAYMENT_PROVIDER = "razorpay"
    settings.STORE_MODE = "test_closed"
    settings.TEST_CHECKOUT_ACCESS_KEY = "initial-key-abc-123"
    settings.TEST_ACCESS_COOKIE_TTL_SECONDS = 7200

    mock_adapter = MagicMock()
    mock_adapter.create_intent.return_value = pay_mod.PaymentIntentResult(
        provider="razorpay",
        provider_ref="order_test_cookie_ok",
        client_secret="",
        redirect_url="",
        mode="test",
        key_id="rzp_test_dummy_key_id",
    )
    monkeypatch.setattr("apps.commerce.services.get_payment_provider", lambda: mock_adapter)

    # Unlock via POST with CSRF token
    csrf_tok = c.get("/api/v1/checkout/test-access/").json()["csrf_token"]
    r_ok = _json_post(
        c,
        "/api/v1/checkout/test-access/",
        {"access_key": "initial-key-abc-123"},
        headers={"HTTP_X_CSRFTOKEN": csrf_tok, "HTTP_X_FORWARDED_FOR": "203.0.113.55"},
    )
    assert r_ok.status_code == 200
    cookie = r_ok.cookies["omd_test_access"]
    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Lax"

    # Cookie alone unlocks quote & order creation (no X-Test-Checkout-Key header needed)
    r_q = _json_post(c, "/api/v1/checkout/quote/", {"country": "IN"}, headers={"HTTP_X_CART_KEY": ck})
    assert r_q.status_code == 200
    r_o = _json_post(
        c,
        "/api/v1/checkout/orders/",
        {
            "quote_id": r_q.json()["quote_id"],
            "email": "cookie-tester@example.com",
            "phone": "+919876543210",
            "shipping_address": {"recipient_name": "Cookie Tester", "line1": "1 St", "city": "Delhi", "postal_code": "110001", "country": "IN"},
        },
        headers={"HTTP_X_CART_KEY": ck, "HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())},
    )
    assert r_o.status_code == 201
    saved_cookie_val = cookie.value

    # Tampered cookie rejected (stays closed)
    c_bad = Client()
    c_bad.cookies["omd_test_access"] = saved_cookie_val + "tamper"
    assert _json_post(c_bad, "/api/v1/checkout/quote/", {"country": "IN"}, headers={"HTTP_X_CART_KEY": ck}).status_code == 503

    # Expired cookie rejected (> 7200s)
    real_time = time.time
    monkeypatch.setattr(time, "time", lambda: real_time() + 7205)
    c_exp = Client()
    c_exp.cookies["omd_test_access"] = saved_cookie_val
    assert _json_post(c_exp, "/api/v1/checkout/quote/", {"country": "IN"}, headers={"HTTP_X_CART_KEY": ck}).status_code == 503
    monkeypatch.setattr(time, "time", real_time)

    # Rotating TEST_CHECKOUT_ACCESS_KEY immediately invalidates old valid cookie
    settings.TEST_CHECKOUT_ACCESS_KEY = "rotated-key-xyz-999"
    c_rot = Client()
    c_rot.cookies["omd_test_access"] = saved_cookie_val
    assert _json_post(c_rot, "/api/v1/checkout/quote/", {"country": "IN"}, headers={"HTTP_X_CART_KEY": ck}).status_code == 503


def test_rate_limit_ignores_spoofed_xff_and_isolates_vercel_proxy_testers(closed_store_setup, settings):
    import hashlib
    import hmac
    from django.core.cache import cache

    cache.clear()
    c = closed_store_setup["client"]
    settings.DJANGO_ENV = "production"
    settings.IS_PRODUCTION = True
    settings.DEMO_MODE = False
    settings.PAYMENT_PROVIDER = "razorpay"
    settings.STORE_MODE = "test_closed"
    settings.TEST_CHECKOUT_ACCESS_KEY = "real-tester-key-555"
    settings.TEST_ACCESS_MAX_FAILED_ATTEMPTS = 5
    settings.TEST_ACCESS_LOCKOUT_SECONDS = 900
    settings.TRUSTED_PROXY_COUNT = 1
    settings.PROXY_SHARED_SECRET = "proxy-hmac-secret-test-123"

    csrf_tok = c.get("/api/v1/checkout/test-access/").json()["csrf_token"]

    # 1. Spoofing leftmost X-Forwarded-For MUST NOT bypass rate limit (rightmost hop is trusted)
    for i in range(5):
        r = _json_post(
            c,
            "/api/v1/checkout/test-access/",
            {"access_key": "wrong"},
            headers={
                "HTTP_X_CSRFTOKEN": csrf_tok,
                "HTTP_X_FORWARDED_FOR": f"10.0.0.{i}, 203.0.113.99",
            },
        )
        assert r.status_code == (403 if i < 4 else 429)

    # 2. Forged X-Proxy-Client-IP with invalid HMAC falls back to rightmost XFF (still locked!)
    r_forged = _json_post(
        c,
        "/api/v1/checkout/test-access/",
        {"access_key": "real-tester-key-555"},
        headers={
            "HTTP_X_CSRFTOKEN": csrf_tok,
            "HTTP_X_FORWARDED_FOR": "203.0.113.99",
            "HTTP_X_PROXY_CLIENT_IP": "198.51.100.77",
            "HTTP_X_PROXY_IP_SIG": "forged_bad_sig",
        },
    )
    assert r_forged.status_code == 429

    # 3. Two testers sharing the SAME Vercel egress IP (198.51.100.1) stay isolated via signed edge IP
    def _sig(ip: str) -> str:
        return hmac.new(b"proxy-hmac-secret-test-123", ip.encode("utf-8"), hashlib.sha256).hexdigest()

    for i in range(5):
        r_a = _json_post(
            c,
            "/api/v1/checkout/test-access/",
            {"access_key": "wrong"},
            headers={
                "HTTP_X_CSRFTOKEN": csrf_tok,
                "HTTP_X_FORWARDED_FOR": "198.51.100.1",
                "HTTP_X_PROXY_CLIENT_IP": "203.0.113.10",
                "HTTP_X_PROXY_IP_SIG": _sig("203.0.113.10"),
            },
        )
        assert r_a.status_code == (403 if i < 4 else 429)

    # Tester B behind the SAME Vercel egress IP can STILL unlock cleanly!
    r_b = _json_post(
        c,
        "/api/v1/checkout/test-access/",
        {"access_key": "real-tester-key-555"},
        headers={
            "HTTP_X_CSRFTOKEN": csrf_tok,
            "HTTP_X_FORWARDED_FOR": "198.51.100.1",
            "HTTP_X_PROXY_CLIENT_IP": "203.0.113.11",
            "HTTP_X_PROXY_IP_SIG": _sig("203.0.113.11"),
        },
    )
    assert r_b.status_code == 200
    assert r_b.json()["unlocked"] is True
