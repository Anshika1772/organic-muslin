"""
Cryptographic helpers for MFA secrets, single-use tokens, and HMAC webhooks.
PRD Sections 15.2, 37, 44.
"""
import base64
import hashlib
import hmac
import secrets
import time
from cryptography.fernet import Fernet
from django.conf import settings


def _get_fernet() -> Fernet:
    key = getattr(settings, "MFA_ENCRYPTION_KEY", "") or ""
    if key:
        return Fernet(key.encode() if isinstance(key, str) else key)
    # Deterministic fallback derived from DJANGO_SECRET_KEY for dev/test only
    digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plaintext: str) -> bytes:
    return _get_fernet().encrypt(plaintext.encode("utf-8"))


def decrypt_secret(ciphertext: bytes) -> str:
    return _get_fernet().decrypt(bytes(ciphertext)).decode("utf-8")


def generate_secure_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def compute_webhook_signature(raw_body: bytes, timestamp: str, secret: str) -> str:
    signed_payload = f"{timestamp}.".encode("utf-8") + raw_body
    return hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()


def verify_webhook_signature(
    raw_body: bytes,
    signature: str,
    timestamp: str,
    secret: str,
    tolerance_seconds: int = 300,
) -> bool:
    """
    Constant-time HMAC-SHA256 verification with replay window (5 min per PRD Section 37).
    """
    if not signature or not timestamp or not secret:
        return False
    try:
        ts_int = int(timestamp)
    except (TypeError, ValueError):
        return False
    if abs(int(time.time()) - ts_int) > tolerance_seconds:
        return False
    expected = compute_webhook_signature(raw_body, timestamp, secret)
    return hmac.compare_digest(expected, signature.strip())
