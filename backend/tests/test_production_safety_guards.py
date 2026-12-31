"""Focused regression tests for preview checkout safety and production PostgreSQL enforcement."""
import json
import uuid
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.test import Client

from apps.catalog.models import ProductVariant
from apps.commerce.models import CheckoutQuote, Order, Payment
from apps.core.adapters import payments as pay_mod
from apps.inventory.models import Inventory, InventoryMovement
from config.settings import build_database_config


def _json_post(client, url, data, headers=None):
    return client.post(url, data=json.dumps(data), content_type="application/json", **(headers or {}))


@pytest.fixture
def checkout_setup(db):
    call_command("seed_demo_data")
    c = Client()
    var = ProductVariant.objects.get(sku="OMD-SWD-PLAIN-SAGE-ONE")
    r_cart = _json_post(c, "/api/v1/cart/items/", {"variant_id": str(var.id), "quantity": 1})
    assert r_cart.status_code == 200
    return {"client": c, "var": var, "cart_key": r_cart.json()["cart_key"]}


# ---------- Preview Checkout Guard Tests ----------

def test_production_sandbox_rejects_checkout_with_no_side_effects(checkout_setup, settings, monkeypatch):
    c = checkout_setup["client"]
    ck = checkout_setup["cart_key"]
    var = checkout_setup["var"]

    settings.DJANGO_ENV = "production"
    settings.IS_PRODUCTION = True
    settings.DEMO_MODE = False
    settings.PAYMENT_PROVIDER = "sandbox"

    mock_get_provider = MagicMock(side_effect=AssertionError("Payment provider must not be invoked in preview mode"))
    monkeypatch.setattr("apps.commerce.services.get_payment_provider", mock_get_provider)

    orders_before = Order.objects.count()
    quotes_before = CheckoutQuote.objects.count()
    payments_before = Payment.objects.count()
    movements_before = InventoryMovement.objects.count()
    inv_before = Inventory.objects.get(variant=var, location="main").reserved

    # 1. Product browsing & cart viewing remain functional
    assert c.get("/api/v1/products/").status_code == 200
    assert c.get("/api/v1/cart/", HTTP_X_CART_KEY=ck).status_code == 200

    # 2. Checkout quote rejected before persisting a CheckoutQuote
    r_quote = _json_post(c, "/api/v1/checkout/quote/", {"country": "IN"}, headers={"HTTP_X_CART_KEY": ck})
    assert r_quote.status_code == 503
    assert r_quote.json()["error"]["code"] == "CHECKOUT_UNAVAILABLE"
    assert "preview mode" in r_quote.json()["error"]["message"].lower()

    # 3. Order creation rejected before Order, stock reservation, or Payment intent
    r_ord = _json_post(
        c,
        "/api/v1/checkout/orders/",
        {
            "email": "preview@example.com",
            "phone": "+919876543210",
            "shipping_address": {
                "recipient_name": "Preview Buyer",
                "line1": "12 MG Road",
                "city": "Lucknow",
                "postal_code": "226001",
                "country": "IN",
            },
        },
        headers={"HTTP_X_CART_KEY": ck, "HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())},
    )
    assert r_ord.status_code == 503
    assert r_ord.json()["error"]["code"] == "CHECKOUT_UNAVAILABLE"
    assert "preview mode" in r_ord.json()["error"]["message"].lower()

    assert Order.objects.count() == orders_before
    assert CheckoutQuote.objects.count() == quotes_before
    assert Payment.objects.count() == payments_before
    assert InventoryMovement.objects.count() == movements_before
    assert Inventory.objects.get(variant=var, location="main").reserved == inv_before
    mock_get_provider.assert_not_called()


def test_development_sandbox_checkout_still_works(checkout_setup, settings):
    c = checkout_setup["client"]
    ck = checkout_setup["cart_key"]

    settings.DJANGO_ENV = "development"
    settings.IS_PRODUCTION = False
    settings.DEMO_MODE = True
    settings.PAYMENT_PROVIDER = "sandbox"

    r_q = _json_post(c, "/api/v1/checkout/quote/", {"country": "IN"}, headers={"HTTP_X_CART_KEY": ck})
    assert r_q.status_code == 200
    r_ord = _json_post(
        c,
        "/api/v1/checkout/orders/",
        {
            "quote_id": r_q.json()["quote_id"],
            "email": "dev-buyer@example.com",
            "phone": "+919876543210",
            "shipping_address": {
                "recipient_name": "Dev Buyer",
                "line1": "12 MG Road",
                "city": "Lucknow",
                "postal_code": "226001",
                "country": "IN",
            },
        },
        headers={"HTTP_X_CART_KEY": ck, "HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())},
    )
    assert r_ord.status_code == 201
    assert r_ord.json()["payment"]["provider"] == "sandbox"


def test_production_razorpay_checkout_remains_enabled(checkout_setup, settings, monkeypatch):
    c = checkout_setup["client"]
    ck = checkout_setup["cart_key"]

    settings.DJANGO_ENV = "production"
    settings.IS_PRODUCTION = True
    settings.DEMO_MODE = False
    settings.PAYMENT_PROVIDER = "razorpay"

    mock_adapter = MagicMock()
    mock_adapter.create_intent.return_value = pay_mod.PaymentIntentResult(
        provider="razorpay",
        provider_ref="order_test_prod_ok",
        client_secret="",
        redirect_url="",
        mode="test",
        key_id="rzp_test_dummy_key_id",
    )
    monkeypatch.setattr("apps.commerce.services.get_payment_provider", lambda: mock_adapter)

    r_q = _json_post(c, "/api/v1/checkout/quote/", {"country": "IN"}, headers={"HTTP_X_CART_KEY": ck})
    assert r_q.status_code == 200
    r_ord = _json_post(
        c,
        "/api/v1/checkout/orders/",
        {
            "quote_id": r_q.json()["quote_id"],
            "email": "rzp-prod@example.com",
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
    assert r_ord.json()["payment"]["provider"] == "razorpay"
    assert r_ord.json()["payment"]["provider_ref"] == "order_test_prod_ok"
    mock_adapter.create_intent.assert_called_once()


# ---------- Production PostgreSQL DATABASE_URL Enforcement Tests ----------

def test_production_database_url_missing_empty_sqlite_or_malformed_fails():
    base = Path("/tmp/mridu")
    with pytest.raises(ImproperlyConfigured, match="USE_SQLITE"):
        build_database_config(is_production=True, use_sqlite=True, database_url="postgresql://u:p@db:5432/mridu", base_dir=base)
    with pytest.raises(ImproperlyConfigured, match="DATABASE_URL is required"):
        build_database_config(is_production=True, use_sqlite=False, database_url="", base_dir=base)
    with pytest.raises(ImproperlyConfigured, match="DATABASE_URL is required"):
        build_database_config(is_production=True, use_sqlite=False, database_url="   ", base_dir=base)
    with pytest.raises(ImproperlyConfigured, match="Unsupported DATABASE_URL scheme"):
        build_database_config(is_production=True, use_sqlite=False, database_url="sqlite:///db.sqlite3", base_dir=base)
    with pytest.raises(ImproperlyConfigured, match="Unsupported DATABASE_URL scheme"):
        build_database_config(is_production=True, use_sqlite=False, database_url="mysql://u:p@db:3306/mridu", base_dir=base)
    with pytest.raises(ImproperlyConfigured, match="hostname and database name"):
        build_database_config(is_production=True, use_sqlite=False, database_url="postgresql://user:pass@/", base_dir=base)
    with pytest.raises(ImproperlyConfigured, match="hostname and database name"):
        build_database_config(is_production=True, use_sqlite=False, database_url="postgresql://db.example.com:5432/", base_dir=base)


def test_production_valid_postgresql_url_preserves_ssl_and_pooling():
    base = Path("/tmp/mridu")
    cfg = build_database_config(
        is_production=True,
        use_sqlite=False,
        database_url="postgresql://omd_user:p%40ssword@pg.internal:5433/mridu_prod?sslmode=require",
        base_dir=base,
    )["default"]
    assert cfg["ENGINE"] == "django.db.backends.postgresql"
    assert cfg["NAME"] == "mridu_prod"
    assert cfg["USER"] == "omd_user"
    assert cfg["PASSWORD"] == "p@ssword"
    assert cfg["HOST"] == "pg.internal"
    assert cfg["PORT"] == "5433"
    assert cfg["CONN_MAX_AGE"] == 60
    assert cfg["OPTIONS"] == {"connect_timeout": 10, "sslmode": "require"}


def test_development_sqlite_config_continues_working():
    base = Path("/tmp/mridu")
    cfg = build_database_config(is_production=False, use_sqlite=True, database_url="", base_dir=base)["default"]
    assert cfg["ENGINE"] == "django.db.backends.sqlite3"
    assert cfg["NAME"] == base / "db.sqlite3"
    assert cfg["OPTIONS"] == {"timeout": 30}
