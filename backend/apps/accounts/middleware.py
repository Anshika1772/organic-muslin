"""
Separate session middleware ensuring storefront and admin NEVER share a session (PRD Section 13, 44).
- Storefront reads: omd_customer_session cookie OR X-Customer-Token header
- Admin reads:      omd_admin_session cookie OR X-Admin-Token header
Admin sessions enforce MFA verification + idle timeout (30m) + absolute timeout (12h).
"""
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from django.utils.deprecation import MiddlewareMixin
from apps.accounts.models import AdminSession, CustomerSession
from apps.core.crypto import hash_token


class SeparateSessionAuthMiddleware(MiddlewareMixin):
    def process_request(self, request):
        request.customer = None
        request.customer_session = None
        request.admin_user = None
        request.admin_session = None

        path = request.path or ""
        now = timezone.now()

        if path.startswith("/api/v1/admin"):
            raw_token = (
                request.META.get("HTTP_X_ADMIN_TOKEN")
                or request.COOKIES.get(settings.ADMIN_SESSION_COOKIE_NAME)
            )
            if raw_token:
                th = hash_token(raw_token)
                sess = (
                    AdminSession.objects.select_related("admin_user", "admin_user__role")
                    .filter(
                        token_hash=th,
                        revoked_at__isnull=True,
                        mfa_verified=True,
                        expires_at__gt=now,
                    )
                    .first()
                )
                if sess and sess.admin_user.status == "active":
                    idle_cutoff = now - timedelta(seconds=settings.ADMIN_SESSION_IDLE_SECONDS)
                    if sess.last_activity_at >= idle_cutoff:
                        sess.last_activity_at = now
                        sess.save(update_fields=["last_activity_at", "updated_at"])
                        request.admin_user = sess.admin_user
                        request.admin_session = sess
                    else:
                        sess.revoked_at = now
                        sess.save(update_fields=["revoked_at", "updated_at"])
        else:
            raw_token = (
                request.META.get("HTTP_X_CUSTOMER_TOKEN")
                or request.COOKIES.get(settings.CUSTOMER_SESSION_COOKIE_NAME)
            )
            if raw_token:
                th = hash_token(raw_token)
                sess = (
                    CustomerSession.objects.select_related("customer")
                    .filter(token_hash=th, revoked_at__isnull=True, expires_at__gt=now)
                    .first()
                )
                if sess and sess.customer.status == "active":
                    request.customer = sess.customer
                    request.customer_session = sess
