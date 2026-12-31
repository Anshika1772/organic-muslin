"""Focused unit tests for non-Razorpay staging readiness fixes."""
import io
import ssl
import sys
import types
from unittest.mock import MagicMock
from django.core.management import call_command
from django.utils import timezone
from datetime import timedelta
import pytest

from apps.catalog.models import CertificationRecord, ProductVariant, Supplier
from apps.catalog.tasks import check_expiring_certifications
from apps.cms.models import Notification
from apps.core.adapters.storage import (
    LocalObjectStorage,
    S3CompatibleObjectStorage,
    get_object_storage,
)
from apps.inventory.services import _check_and_create_low_stock_alert, get_primary_inventory
from config.celery import apply_redis_tls_settings


def test_storage_adapter_selection_and_s3_validation(settings, monkeypatch):
    settings.STORAGE_BACKEND = "local"
    assert isinstance(get_object_storage(), LocalObjectStorage)

    settings.STORAGE_BACKEND = "s3"
    monkeypatch.delenv("S3_BUCKET_NAME", raising=False)
    monkeypatch.delenv("S3_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("S3_SECRET_ACCESS_KEY", raising=False)
    with pytest.raises(RuntimeError, match="S3_BUCKET_NAME"):
        get_object_storage()

    settings.STORAGE_BACKEND = "unsupported"
    with pytest.raises(NotImplementedError):
        get_object_storage()


def test_s3_compatible_storage_public_cdn_r2_and_private(settings, monkeypatch):
    mock_client = MagicMock()
    fake_boto3 = types.SimpleNamespace(client=MagicMock(return_value=mock_client))
    monkeypatch.setitem(sys.modules, "boto3", fake_boto3)

    monkeypatch.setenv("S3_BUCKET_NAME", "mridu-media")
    monkeypatch.setenv("S3_REGION", "auto")
    monkeypatch.setenv("S3_ENDPOINT_URL", "https://acct.r2.cloudflarestorage.com")
    monkeypatch.setenv("S3_ACCESS_KEY_ID", "dummy-access")
    monkeypatch.setenv("S3_SECRET_ACCESS_KEY", "dummy-secret")

    settings.STORAGE_BACKEND = "r2"
    settings.MEDIA_CDN_BASE_URL = "https://cdn.example.invalid"

    adapter = get_object_storage()
    assert isinstance(adapter, S3CompatibleObjectStorage)
    fake_boto3.client.assert_called_once_with(
        "s3",
        region_name="auto",
        aws_access_key_id="dummy-access",
        aws_secret_access_key="dummy-secret",
        endpoint_url="https://acct.r2.cloudflarestorage.com",
    )

    f_pub = io.BytesIO(b"fake-img")
    f_pub.content_type = "image/png"
    pub_url = adapter.save(f_pub, folder="products", ext=".png", private=False)
    assert pub_url.startswith("https://cdn.example.invalid/products/")
    assert pub_url.endswith(".png")
    mock_client.upload_fileobj.assert_called_once()

    f_priv = io.BytesIO(b"%PDF-1.4")
    f_priv.content_type = "application/pdf"
    priv_url = adapter.save(f_priv, folder="certificates", ext=".pdf", private=True)
    assert priv_url.startswith("private://certificates/")
    assert priv_url.endswith(".pdf")


def test_celery_rediss_tls_settings():
    fake_app = types.SimpleNamespace(
        conf=types.SimpleNamespace(
            broker_url="rediss://user:pass@redis.example.com:6379/0",
            result_backend="rediss://user:pass@redis.example.com:6379/1",
            broker_use_ssl=None,
            redis_backend_use_ssl=None,
        )
    )
    apply_redis_tls_settings(fake_app)
    assert fake_app.conf.broker_use_ssl == {"ssl_cert_reqs": ssl.CERT_REQUIRED}
    assert fake_app.conf.redis_backend_use_ssl == {"ssl_cert_reqs": ssl.CERT_REQUIRED}

    plain_app = types.SimpleNamespace(
        conf=types.SimpleNamespace(
            broker_url="redis://localhost:6379/0",
            result_backend="redis://localhost:6379/1",
            broker_use_ssl=None,
            redis_backend_use_ssl=None,
        )
    )
    apply_redis_tls_settings(plain_app)
    assert plain_app.conf.broker_use_ssl is None
    assert plain_app.conf.redis_backend_use_ssl is None


def test_admin_alert_email_env_override(db, monkeypatch):
    call_command("seed_demo_data")
    monkeypatch.setenv("ADMIN_ALERT_EMAIL", "alerts-override@example.invalid")

    sup = Supplier.objects.first()
    CertificationRecord.objects.create(
        supplier=sup,
        type="transaction_cert",
        number="TEST-EXP-ENV-01",
        scope="Organic Muslin",
        issued_at=timezone.now().date() - timedelta(days=30),
        expires_at=timezone.now().date() + timedelta(days=10),
        status="verified",
        expiry_alert_sent=False,
    )
    sent = check_expiring_certifications()
    assert sent >= 1
    assert Notification.objects.filter(template="admin_alert", recipient="alerts-override@example.invalid").exists()

    var = ProductVariant.objects.get(sku="OMD-SWD-PLAIN-OAT-ONE")
    var.low_stock_threshold = 999
    var.save(update_fields=["low_stock_threshold"])
    inv = get_primary_inventory(var)
    from apps.inventory.models import LowStockAlert

    LowStockAlert.objects.filter(variant=var).delete()
    _check_and_create_low_stock_alert(var, inv)
    assert Notification.objects.filter(
        template="admin_alert",
        recipient="alerts-override@example.invalid",
        ref_type="variant",
        ref_id=var.id,
    ).exists()
