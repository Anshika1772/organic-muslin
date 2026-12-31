"""Isolated security tests for private customer return-photo storage & signed URL retrieval."""
import io
import json
import sys
import types
import uuid
from datetime import timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pyotp
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from apps.accounts.models import AdminUser, Customer, Role
from apps.audit.models import AuditLog
from apps.commerce.models import Order, OrderItem, ReturnRequest
from apps.core.adapters.storage import (
    PRIVATE_MEDIA_SIGNING_SALT,
    S3CompatibleObjectStorage,
    parse_private_uri,
    sign_private_media_token,
)


VALID_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
    b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _json_post(client, url, data, headers=None):
    return client.post(url, data=json.dumps(data), content_type="application/json", **(headers or {}))


def _customer_login(client, email, password):
    r = _json_post(client, "/api/v1/auth/login/", {"email": email, "password": password})
    assert r.status_code == 200, r.content
    return r.json()["session_token"]


def _admin_login(client, email, password, secret="JBSWY3DPEHPK3PXP"):
    r1 = _json_post(client, "/api/v1/admin/auth/login/", {"email": email, "password": password})
    assert r1.status_code == 200, r1.content
    code = pyotp.TOTP(secret).now()
    r2 = _json_post(client, "/api/v1/admin/auth/mfa/", {"mfa_token": r1.json()["mfa_token"], "code": code})
    assert r2.status_code == 200, r2.content
    return r2.json()["session_token"]


@pytest.fixture
def isolated_media(settings, tmp_path):
    pub = tmp_path / "public_media"
    priv = tmp_path / "private_media"
    pub.mkdir()
    priv.mkdir()
    settings.MEDIA_ROOT = pub
    settings.PRIVATE_MEDIA_ROOT = priv
    settings.STORAGE_BACKEND = "local"
    settings.MEDIA_CDN_BASE_URL = "https://cdn.example.invalid"
    return pub, priv


@pytest.fixture
def return_setup(db, isolated_media):
    call_command("seed_demo_data")
    c = Client()

    # Customer A (seeded)
    tok_a = _customer_login(c, "parent@example.com", "ParentPass123!")
    cust_a = Customer.objects.get(email="parent@example.com")

    # Customer B (newly created & verified)
    r_reg = _json_post(
        c,
        "/api/v1/auth/register/",
        {"email": "other-buyer@example.com", "password": "OtherPass1234!", "full_name": "Other Buyer"},
    )
    assert r_reg.status_code == 201
    cust_b = Customer.objects.get(email="other-buyer@example.com")
    cust_b.email_verified_at = timezone.now()
    cust_b.save(update_fields=["email_verified_at"])
    tok_b = _customer_login(c, "other-buyer@example.com", "OtherPass1234!")

    # Use seeded variant snapshot to create fresh delivered orders for Customer A and Customer B
    sample_oi = Order.objects.filter(customer=cust_a, status="delivered").first().items.first()
    ord_a = Order.objects.create(
        number="OMD-9999-000001",
        customer=cust_a,
        email=cust_a.email,
        phone="+919000000001",
        status="delivered",
        currency="INR",
        subtotal_minor=sample_oi.unit_price_minor,
        total_minor=sample_oi.unit_price_minor,
        shipping_address={"recipient_name": "Parent", "line1": "1 Road", "city": "Delhi", "postal_code": "110001", "country": "IN"},
        idempotency_key=f"idem-{uuid.uuid4()}",
        placed_at=timezone.now() - timedelta(days=5),
        delivered_at=timezone.now() - timedelta(days=1),
    )
    oi_a = OrderItem.objects.create(
        order=ord_a,
        variant=sample_oi.variant,
        name_snapshot=sample_oi.name_snapshot,
        sku_snapshot=sample_oi.sku_snapshot,
        size_snapshot=sample_oi.size_snapshot,
        colour_snapshot=sample_oi.colour_snapshot,
        unit_price_minor=sample_oi.unit_price_minor,
        quantity=1,
    )

    # Delivered order belonging to Customer B
    ord_b = Order.objects.create(
        number="OMD-9999-000002",
        customer=cust_b,
        email=cust_b.email,
        phone="+919000000002",
        status="delivered",
        currency="INR",
        subtotal_minor=oi_a.unit_price_minor,
        total_minor=oi_a.unit_price_minor,
        shipping_address={"recipient_name": "Other Buyer", "line1": "1 Road", "city": "Delhi", "postal_code": "110001", "country": "IN"},
        idempotency_key=f"idem-{uuid.uuid4()}",
        placed_at=timezone.now() - timedelta(days=5),
        delivered_at=timezone.now() - timedelta(days=1),
    )
    oi_b = OrderItem.objects.create(
        order=ord_b,
        variant=oi_a.variant,
        name_snapshot=oi_a.name_snapshot,
        sku_snapshot=oi_a.sku_snapshot,
        size_snapshot=oi_a.size_snapshot,
        colour_snapshot=oi_a.colour_snapshot,
        unit_price_minor=oi_a.unit_price_minor,
        quantity=1,
    )
    return {
        "client": c,
        "cust_a": cust_a,
        "tok_a": tok_a,
        "ord_a": ord_a,
        "oi_a": oi_a,
        "cust_b": cust_b,
        "tok_b": tok_b,
        "ord_b": ord_b,
        "oi_b": oi_b,
        "pub": isolated_media[0],
        "priv": isolated_media[1],
    }


def test_private_upload_never_public_and_authorized_customer_access(return_setup):
    c = return_setup["client"]
    f = SimpleUploadedFile("damage.png", VALID_PNG, content_type="image/png")

    # Unauthenticated upload rejected (fresh client with no session cookie)
    assert Client().post("/api/v1/uploads/", {"file": f}).status_code == 401

    f.seek(0)
    r_up = c.post("/api/v1/uploads/", {"file": f}, HTTP_X_CUSTOMER_TOKEN=return_setup["tok_a"])
    assert r_up.status_code == 201
    body = r_up.json()
    uri = body["url"]
    signed_url = body["signed_url"]

    assert uri.startswith("private://returns/")
    assert "cdn.example.invalid" not in uri
    assert "cdn.example.invalid" not in signed_url
    assert body["expires_in"] == 300

    # Stored strictly in PRIVATE_MEDIA_ROOT, NOT public MEDIA_ROOT
    assert list((return_setup["pub"] / "returns").glob("*")) == [] if (return_setup["pub"] / "returns").exists() else True
    _, fname = parse_private_uri(uri)
    assert (return_setup["priv"] / "returns" / fname).is_file()

    # Unauthenticated fetch rejected (fresh client with no session cookie)
    assert Client().get(signed_url).status_code == 401

    # Authorized customer fetches own photo with strict headers
    r_get = c.get(signed_url, HTTP_X_CUSTOMER_TOKEN=return_setup["tok_a"])
    assert r_get.status_code == 200
    assert r_get.content == VALID_PNG
    assert r_get["Content-Type"] == "image/png"
    assert r_get["Cache-Control"] == "private, no-store"
    assert r_get["X-Content-Type-Options"] == "nosniff"

    # Cross-customer token reuse blocked (Customer B using Customer A's signed URL)
    r_cross = c.get(signed_url, HTTP_X_CUSTOMER_TOKEN=return_setup["tok_b"])
    assert r_cross.status_code == 403

    # Attach to Customer A's return request
    r_ret = _json_post(
        c,
        "/api/v1/returns/",
        {
            "order_id": str(return_setup["ord_a"].id),
            "items": [{"order_item_id": str(return_setup["oi_a"].id), "quantity": 1}],
            "reason": "damaged",
            "comment": "Seam torn on delivery",
            "photos": [uri],
        },
        headers={"HTTP_X_CUSTOMER_TOKEN": return_setup["tok_a"]},
    )
    assert r_ret.status_code == 201

    # Customer B CANNOT attach Customer A's private photo URI to Customer B's return
    r_steal = _json_post(
        c,
        "/api/v1/returns/",
        {
            "order_id": str(return_setup["ord_b"].id),
            "items": [{"order_item_id": str(return_setup["oi_b"].id), "quantity": 1}],
            "reason": "damaged",
            "comment": "Trying to reference another customer photo",
            "photos": [uri],
        },
        headers={"HTTP_X_CUSTOMER_TOKEN": return_setup["tok_b"]},
    )
    assert r_steal.status_code == 403

    # Customer A's order detail includes signed photo_urls; guest tracking does NOT
    r_ord = c.get(f"/api/v1/me/orders/{return_setup['ord_a'].id}/", HTTP_X_CUSTOMER_TOKEN=return_setup["tok_a"])
    assert r_ord.status_code == 200
    assert len(r_ord.json()["returns"][0]["photo_urls"]) == 1
    r_trk = c.get(f"/api/v1/orders/{return_setup['ord_a'].number}/tracking/?email={return_setup['cust_a'].email}")
    assert r_trk.status_code == 200
    assert "photo_urls" not in r_trk.json()["returns"][0]


def test_signed_url_expiry_tamper_traversal_and_wrong_folder(return_setup, monkeypatch):
    c = return_setup["client"]
    f = SimpleUploadedFile("issue.png", VALID_PNG, content_type="image/png")
    r_up = c.post("/api/v1/uploads/", {"file": f}, HTTP_X_CUSTOMER_TOKEN=return_setup["tok_a"])
    uri = r_up.json()["url"]
    signed_url = r_up.json()["signed_url"]

    # Tampered signature rejected
    assert c.get(signed_url + "tamper", HTTP_X_CUSTOMER_TOKEN=return_setup["tok_a"]).status_code == 403

    # Expired token rejected (simulate clock > 300s later)
    import time
    real_time = time.time
    monkeypatch.setattr(time, "time", lambda: real_time() + 305)
    r_exp = c.get(signed_url, HTTP_X_CUSTOMER_TOKEN=return_setup["tok_a"])
    assert r_exp.status_code == 403
    assert "expired" in r_exp.json()["error"]["message"].lower()
    monkeypatch.setattr(time, "time", real_time)

    # Customer CANNOT retrieve certificate PDFs via customer endpoint
    cert_uri = f"private://certificates/{'a' * 32}.pdf"
    cert_tok = sign_private_media_token(cert_uri, scope="customer", actor_id=str(return_setup["cust_a"].id))
    assert c.get(f"/api/v1/uploads/private/?token={cert_tok}", HTTP_X_CUSTOMER_TOKEN=return_setup["tok_a"]).status_code == 403

    # Path traversal blocked
    with pytest.raises(ValueError):
        parse_private_uri("private://returns/../../etc/passwd")
    with pytest.raises(ValueError):
        parse_private_uri("private://returns/../certificates/" + "a" * 32 + ".pdf")


def test_admin_rbac_for_private_return_photos(return_setup, monkeypatch):
    c = return_setup["client"]
    f = SimpleUploadedFile("admin-view.png", VALID_PNG, content_type="image/png")
    r_up = c.post("/api/v1/uploads/", {"file": f}, HTTP_X_CUSTOMER_TOKEN=return_setup["tok_a"])
    uri = r_up.json()["url"]
    cust_signed = r_up.json()["signed_url"]

    ReturnRequest.objects.create(
        number="RET-9999-ADMIN1",
        order=return_setup["ord_a"],
        status="requested",
        reason="damaged",
        comment="Corner frayed",
        photos=[uri],
    )

    sup_tok = _admin_login(c, "support@omd.local", "SupportPass123!")
    ops_tok = _admin_login(c, "ops@omd.local", "OpsPass1234!")

    # Unauthenticated admin photo fetch -> 401 (fresh client with no session cookie)
    assert Client().get("/api/v1/admin/returns/photo/?token=abc").status_code == 401

    # Support (returns=F) gets signed photo_urls & can fetch
    r_list = c.get("/api/v1/admin/returns/", HTTP_X_ADMIN_TOKEN=sup_tok)
    assert r_list.status_code == 200
    target = [x for x in r_list.json()["items"] if x["number"] == "RET-9999-ADMIN1"][0]
    admin_url = target["photo_urls"][0]
    r_photo = c.get(admin_url, HTTP_X_ADMIN_TOKEN=sup_tok)
    assert r_photo.status_code == 200
    assert r_photo.content == VALID_PNG
    assert r_photo["Cache-Control"] == "private, no-store"

    # Cross-admin token reuse blocked (Ops using Support's signed URL)
    assert c.get(admin_url, HTTP_X_ADMIN_TOKEN=ops_tok).status_code == 403

    # Admin cannot use a customer-scoped token
    cust_tok_val = cust_signed.split("token=")[1]
    assert c.get(f"/api/v1/admin/returns/photo/?token={cust_tok_val}", HTTP_X_ADMIN_TOKEN=sup_tok).status_code == 403

    # Role lacking returns permission -> 403 + AuditLog entry
    no_ret_role = Role.objects.create(name="catalog_only", permissions={"returns": "-", "products": "R"})
    from django.contrib.auth.hashers import make_password
    from apps.core.crypto import encrypt_secret
    no_ret_admin = AdminUser.objects.create(
        email="noret@omd.local",
        full_name="No Returns",
        password_hash=make_password("NoRetPass123!"),
        role=no_ret_role,
        mfa_enabled=True,
        mfa_secret_enc=encrypt_secret("JBSWY3DPEHPK3PXP"),
        status="active",
    )
    noret_tok = _admin_login(c, no_ret_admin.email, "NoRetPass123!")
    assert c.get(admin_url, HTTP_X_ADMIN_TOKEN=noret_tok).status_code == 403
    assert AuditLog.objects.filter(actor_id=no_ret_admin.id, action="permission_denied", entity="returns").exists()

    # Expired admin signed URL -> 403
    import time
    real_time = time.time
    monkeypatch.setattr(time, "time", lambda: real_time() + 305)
    assert c.get(admin_url, HTTP_X_ADMIN_TOKEN=sup_tok).status_code == 403
    monkeypatch.setattr(time, "time", real_time)


def test_s3_private_return_photo_never_uses_public_cdn(monkeypatch):
    mock_client = MagicMock()
    mock_client.generate_presigned_url.return_value = "https://signed.r2.example.invalid/exp"
    mock_client.get_object.return_value = {"Body": io.BytesIO(VALID_PNG), "ContentType": "image/png"}
    fake_boto3 = types.SimpleNamespace(client=MagicMock(return_value=mock_client))
    monkeypatch.setitem(sys.modules, "boto3", fake_boto3)

    adapter = S3CompatibleObjectStorage(
        bucket_name="mridu-private",
        region="auto",
        endpoint_url="https://acct.r2.cloudflarestorage.com",
        access_key_id="dummy-ak",
        secret_access_key="dummy-sk",
        cdn_base_url="https://cdn.example.invalid",
    )
    f = io.BytesIO(VALID_PNG)
    f.content_type = "image/png"
    uri = adapter.save(f, folder="returns", ext=".png", private=True)
    assert uri.startswith("private://returns/")
    assert "cdn.example.invalid" not in uri

    data, ctype = adapter.read_private(uri)
    assert data == VALID_PNG
    assert ctype == "image/png"
    presigned = adapter.get_private_download_url(uri, expires_in=300)
    assert presigned == "https://signed.r2.example.invalid/exp"
    mock_client.generate_presigned_url.assert_called_once()
