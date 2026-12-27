"""
Authentication, verification, password reset, MFA (TOTP + recovery codes), and session services.
PRD Sections 12, 13, 30.8, 34.1, 36.2, 36.3, 36.12.
"""
from datetime import timedelta
import io
import base64
import pyotp
import qrcode
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import (
    AdminMFAChallenge,
    AdminSession,
    AdminUser,
    Consent,
    Customer,
    CustomerSession,
    CustomerToken,
)
from apps.audit.services import get_client_ip, log_audit_event
from apps.cms.services import dispatch_email_notification
from apps.core.crypto import decrypt_secret, encrypt_secret, generate_secure_token, hash_token
from apps.core.exceptions import PRDAPIException
from apps.core.validators import normalize_email, validate_customer_email, validate_password_strength


def _hash_pw(raw: str) -> str:
    return make_password(raw)


def _verify_pw(raw: str, hashed: str | None) -> bool:
    if not hashed or not raw:
        return False
    return check_password(raw, hashed)


def generate_recovery_codes(count: int = 8) -> tuple[list[str], list[str]]:
    plain = [f"{generate_secure_token(3).upper()}-{generate_secure_token(3).upper()}" for _ in range(count)]
    hashed = [_hash_pw(code) for code in plain]
    return plain, hashed


def build_totp_qr_data_url(email: str, secret: str) -> str:
    uri = pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=f"{settings.BRAND_NAME} Admin")
    img = qrcode.make(uri)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


# ---------- Customer Auth ----------

def register_customer(email: str, password: str, full_name: str, marketing_consent: bool = False, request=None) -> dict:
    try:
        clean_email = validate_customer_email(email)
    except ValueError as exc:
        raise PRDAPIException("VALIDATION_ERROR", str(exc), 400, {"email": str(exc)})

    name = (full_name or "").strip()
    if not name or len(name) > 80:
        raise PRDAPIException("VALIDATION_ERROR", "Enter your name.", 400, {"full_name": "Enter your name."})

    try:
        validate_password_strength(password, clean_email)
    except ValueError as exc:
        raise PRDAPIException("VALIDATION_ERROR", str(exc), 400, {"password": str(exc)})

    existing = Customer.objects.filter(email__iexact=clean_email).first()
    if existing:
        # PRD 36.2: Same response shape to prevent account enumeration
        dispatch_email_notification(
            "verify_email",
            clean_email,
            {"name": existing.full_name, "link": f"{settings.FRONTEND_STOREFRONT_URL}/login"},
        )
        return {"customer_id": str(existing.id), "email_verification_sent": True, "verification_token_dev": None}

    with transaction.atomic():
        now = timezone.now()
        customer = Customer.objects.create(
            email=clean_email,
            password_hash=_hash_pw(password),
            full_name=name,
            marketing_consent=bool(marketing_consent),
            marketing_consent_at=now if marketing_consent else None,
        )
        if marketing_consent:
            Consent.objects.create(
                customer=customer,
                email=clean_email,
                purpose="marketing_email",
                granted=True,
                source="registration",
                ip=get_client_ip(request),
            )
        # Link any prior guest orders with same email (BR-A01)
        from apps.commerce.models import Order
        Order.objects.filter(email__iexact=clean_email, customer__isnull=True).update(customer=customer)

        raw_token = generate_secure_token(32)
        CustomerToken.objects.create(
            customer=customer,
            purpose="email_verify",
            token_hash=hash_token(raw_token),
            expires_at=now + timedelta(hours=settings.VERIFY_TOKEN_EXPIRY_HOURS),
        )
        verify_link = f"{settings.FRONTEND_STOREFRONT_URL}/verify-email?token={raw_token}"
        dispatch_email_notification(
            "verify_email",
            clean_email,
            {"name": name, "link": verify_link},
            ref_type="customer",
            ref_id=customer.id,
        )

    return {
        "customer_id": str(customer.id),
        "email_verification_sent": True,
        "verification_token_dev": raw_token if settings.DEMO_MODE else None,
    }


def verify_customer_email(raw_token: str) -> Customer:
    if not raw_token:
        raise PRDAPIException("VALIDATION_ERROR", "Verification token is required.", 400)
    now = timezone.now()
    with transaction.atomic():
        tok = (
            CustomerToken.objects.select_related("customer")
            .filter(token_hash=hash_token(raw_token), purpose="email_verify", used_at__isnull=True, expires_at__gt=now)
            .first()
        )
        if not tok:
            raise PRDAPIException("VALIDATION_ERROR", "Verification link is invalid or expired.", 400)
        tok.used_at = now
        tok.save(update_fields=["used_at", "updated_at"])
        customer = tok.customer
        customer.email_verified_at = now
        customer.save(update_fields=["email_verified_at", "updated_at"])
        dispatch_email_notification("welcome", customer.email, {"name": customer.full_name}, "customer", customer.id)
    return customer


def login_customer(email: str, password: str, request=None) -> tuple[Customer, str, str]:
    clean_email = normalize_email(email)
    now = timezone.now()
    customer = Customer.objects.filter(email__iexact=clean_email).first()

    if not customer:
        raise PRDAPIException("UNAUTHENTICATED", "Email or password is incorrect.", 401)

    if customer.status == "deactivated" or customer.status == "anonymised":
        raise PRDAPIException("UNAUTHENTICATED", "Email or password is incorrect.", 401)

    if customer.locked_until and customer.locked_until > now:
        raise PRDAPIException(
            "ACCOUNT_LOCKED",
            "Too many attempts. Please try again in 15 minutes or reset your password.",
            423,
        )

    if not _verify_pw(password, customer.password_hash):
        customer.failed_login_count += 1
        if customer.failed_login_count >= settings.MAX_LOGIN_ATTEMPTS:
            customer.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
            customer.save(update_fields=["failed_login_count", "locked_until", "updated_at"])
            raise PRDAPIException(
                "ACCOUNT_LOCKED",
                "Too many attempts. Please try again in 15 minutes or reset your password.",
                423,
            )
        customer.save(update_fields=["failed_login_count", "updated_at"])
        raise PRDAPIException("UNAUTHENTICATED", "Email or password is incorrect.", 401)

    customer.failed_login_count = 0
    customer.locked_until = None
    customer.last_login_at = now
    customer.save(update_fields=["failed_login_count", "locked_until", "last_login_at", "updated_at"])

    raw_session = generate_secure_token(32)
    csrf_tok = generate_secure_token(24)
    CustomerSession.objects.create(
        customer=customer,
        token_hash=hash_token(raw_session),
        csrf_token=csrf_tok,
        expires_at=now + timedelta(seconds=settings.CUSTOMER_SESSION_TIMEOUT_SECONDS),
        ip=get_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", "")[:500] if request else "",
    )
    return customer, raw_session, csrf_tok


def request_password_reset(email: str) -> str | None:
    clean_email = normalize_email(email)
    customer = Customer.objects.filter(email__iexact=clean_email, status="active").first()
    if not customer:
        return None
    now = timezone.now()
    raw_token = generate_secure_token(32)
    CustomerToken.objects.create(
        customer=customer,
        purpose="password_reset",
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(minutes=settings.RESET_TOKEN_EXPIRY_MINUTES),
    )
    reset_link = f"{settings.FRONTEND_STOREFRONT_URL}/reset-password?token={raw_token}"
    dispatch_email_notification("password_reset", customer.email, {"link": reset_link}, "customer", customer.id)
    return raw_token if settings.DEMO_MODE else None


def reset_password(raw_token: str, new_password: str) -> Customer:
    now = timezone.now()
    with transaction.atomic():
        tok = (
            CustomerToken.objects.select_related("customer")
            .filter(token_hash=hash_token(raw_token), purpose="password_reset", used_at__isnull=True, expires_at__gt=now)
            .first()
        )
        if not tok:
            raise PRDAPIException("VALIDATION_ERROR", "Reset link is invalid or expired.", 400)
        customer = tok.customer
        try:
            validate_password_strength(new_password, customer.email)
        except ValueError as exc:
            raise PRDAPIException("VALIDATION_ERROR", str(exc), 400, {"password": str(exc)})
        tok.used_at = now
        tok.save(update_fields=["used_at", "updated_at"])
        customer.password_hash = _hash_pw(new_password)
        customer.failed_login_count = 0
        customer.locked_until = None
        customer.save(update_fields=["password_hash", "failed_login_count", "locked_until", "updated_at"])
        # Revoke all active sessions (PRD 30.8, UAT-14)
        CustomerSession.objects.filter(customer=customer, revoked_at__isnull=True).update(revoked_at=now)
    return customer


def logout_customer_session(session: CustomerSession | None):
    if session:
        session.revoked_at = timezone.now()
        session.save(update_fields=["revoked_at", "updated_at"])


# ---------- Admin Auth & Mandatory MFA ----------

def admin_login_step1(email: str, password: str, request=None) -> dict:
    clean_email = normalize_email(email)
    now = timezone.now()
    admin = AdminUser.objects.select_related("role").filter(email__iexact=clean_email).first()
    if not admin or admin.status == "deactivated":
        raise PRDAPIException("UNAUTHENTICATED", "Email or password is incorrect.", 401)

    if admin.locked_until and admin.locked_until > now:
        raise PRDAPIException("ACCOUNT_LOCKED", "Account temporarily locked. Try again in 15 minutes.", 423)

    if not _verify_pw(password, admin.password_hash):
        admin.failed_login_count += 1
        if admin.failed_login_count >= settings.MAX_LOGIN_ATTEMPTS:
            admin.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
            admin.save(update_fields=["failed_login_count", "locked_until", "updated_at"])
            log_audit_event(
                actor_type="system",
                action="admin_account_locked",
                entity="admin_users",
                entity_id=admin.id,
                after={"email": admin.email},
                request=request,
            )
            raise PRDAPIException("ACCOUNT_LOCKED", "Account temporarily locked. Try again in 15 minutes.", 423)
        admin.save(update_fields=["failed_login_count", "updated_at"])
        raise PRDAPIException("UNAUTHENTICATED", "Email or password is incorrect.", 401)

    raw_mfa_token = generate_secure_token(32)
    AdminMFAChallenge.objects.create(
        admin_user=admin,
        token_hash=hash_token(raw_mfa_token),
        expires_at=now + timedelta(minutes=settings.MFA_TOKEN_EXPIRY_MINUTES),
        ip=get_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", "")[:500] if request else "",
    )
    resp = {
        "mfa_required": True,
        "mfa_token": raw_mfa_token,
        "mfa_enrolled": bool(admin.mfa_enabled),
    }
    if not admin.mfa_enabled:
        secret = decrypt_secret(admin.mfa_secret_enc)
        resp["qr_code_data_url"] = build_totp_qr_data_url(admin.email, secret)
        resp["manual_secret"] = secret
    return resp


def admin_verify_mfa_step2(mfa_token: str, code: str, request=None) -> tuple[AdminUser, str, str]:
    now = timezone.now()
    clean_code = (code or "").strip().replace(" ", "")
    if not mfa_token or not clean_code:
        raise PRDAPIException("UNAUTHENTICATED", "Code is incorrect or expired.", 401)

    challenge = (
        AdminMFAChallenge.objects.select_related("admin_user", "admin_user__role")
        .filter(token_hash=hash_token(mfa_token), used_at__isnull=True, expires_at__gt=now)
        .first()
    )
    if not challenge or challenge.admin_user.status != "active":
        raise PRDAPIException("UNAUTHENTICATED", "Code is incorrect or expired.", 401)

    admin = challenge.admin_user
    secret = decrypt_secret(admin.mfa_secret_enc)
    totp = pyotp.TOTP(secret)
    verified = totp.verify(clean_code, for_time=now, valid_window=1)

    # Check single-use recovery code fallback
    if not verified and admin.recovery_codes_hash:
        remaining = []
        matched = False
        for h in admin.recovery_codes_hash:
            if not matched and check_password(clean_code.upper(), h):
                matched = True
            else:
                remaining.append(h)
        if matched:
            verified = True
            admin.recovery_codes_hash = remaining

    if not verified:
        admin.failed_login_count += 1
        admin.save(update_fields=["failed_login_count", "updated_at"])
        raise PRDAPIException("UNAUTHENTICATED", "Code is incorrect or expired.", 401)

    with transaction.atomic():
        challenge.used_at = now
        challenge.save(update_fields=["used_at", "updated_at"])
        admin.mfa_enabled = True
        admin.failed_login_count = 0
        admin.locked_until = None
        admin.last_login_at = now
        admin.save(
            update_fields=["mfa_enabled", "failed_login_count", "locked_until", "last_login_at", "recovery_codes_hash", "updated_at"]
        )
        raw_session = generate_secure_token(32)
        csrf_tok = generate_secure_token(24)
        AdminSession.objects.create(
            admin_user=admin,
            token_hash=hash_token(raw_session),
            csrf_token=csrf_tok,
            mfa_verified=True,
            last_activity_at=now,
            expires_at=now + timedelta(seconds=settings.ADMIN_SESSION_ABSOLUTE_SECONDS),
            ip=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:500] if request else "",
        )
        log_audit_event(
            actor_type="admin",
            actor_id=admin.id,
            actor_label=f"{admin.email} ({admin.role.name})",
            action="admin_login",
            entity="admin_users",
            entity_id=admin.id,
            request=request,
        )
    return admin, raw_session, csrf_tok


def admin_dev_totp_helper(mfa_token: str) -> dict:
    """
    DEV-ONLY helper returning QR enrollment details & current RFC 6238 code for a valid
    pending MFA challenge. Strictly returns 404 unless DEMO_MODE and DEBUG and not IS_PRODUCTION.
    Never bypasses MFA verification.
    """
    if getattr(settings, "IS_PRODUCTION", False) or not getattr(settings, "DEMO_MODE", False) or not getattr(settings, "DEBUG", False):
        raise PRDAPIException("NOT_FOUND", "Not found.", 404)
    if not mfa_token:
        raise PRDAPIException("VALIDATION_ERROR", "Missing MFA challenge token.", 400)
    now = timezone.now()
    challenge = (
        AdminMFAChallenge.objects.select_related("admin_user")
        .filter(token_hash=hash_token(mfa_token), used_at__isnull=True, expires_at__gt=now)
        .first()
    )
    if not challenge or challenge.admin_user.status != "active":
        raise PRDAPIException("UNAUTHENTICATED", "MFA challenge is invalid or expired.", 401)
    admin = challenge.admin_user
    secret = decrypt_secret(admin.mfa_secret_enc)
    totp = pyotp.TOTP(secret)
    period = int(totp.interval)
    return {
        "dev_only": True,
        "email": admin.email,
        "manual_secret": secret,
        "qr_code_data_url": build_totp_qr_data_url(admin.email, secret),
        "current_code": totp.at(now),
        "seconds_remaining": period - (int(now.timestamp()) % period),
        "algorithm": "SHA1",
        "digits": int(totp.digits),
        "period": period,
        "server_utc": now.isoformat(),
    }


def verify_admin_reauth_password(admin_user: AdminUser, password: str):
    """PRD 34.1 & 36.16: Sensitive actions require password re-entry."""
    if not _verify_pw(password, admin_user.password_hash):
        raise PRDAPIException(
            "UNAUTHENTICATED",
            "Password verification failed. Please re-enter your current password.",
            401,
            {"password": "Incorrect password."},
        )


def create_admin_account(email: str, full_name: str, password: str, role) -> tuple[AdminUser, str, list[str]]:
    secret = pyotp.random_base32()
    plain_codes, hashed_codes = generate_recovery_codes(8)
    admin = AdminUser.objects.create(
        email=normalize_email(email),
        full_name=full_name.strip(),
        password_hash=_hash_pw(password),
        role=role,
        mfa_secret_enc=encrypt_secret(secret),
        mfa_enabled=False,
        recovery_codes_hash=hashed_codes,
    )
    return admin, secret, plain_codes
