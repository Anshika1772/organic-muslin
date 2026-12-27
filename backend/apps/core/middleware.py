import uuid
from django.utils.deprecation import MiddlewareMixin


class RequestIdMiddleware(MiddlewareMixin):
    """Attaches a unique X-Request-Id to every request/response (PRD Section 36)."""

    def process_request(self, request):
        incoming = request.META.get("HTTP_X_REQUEST_ID", "").strip()
        request.request_id = incoming[:64] if incoming else uuid.uuid4().hex

    def process_response(self, request, response):
        request_id = getattr(request, "request_id", None) or uuid.uuid4().hex
        response["X-Request-Id"] = request_id
        return response


class SecurityHeadersMiddleware(MiddlewareMixin):
    """OWASP-aligned security headers (PRD Section 44)."""

    def process_response(self, request, response):
        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        return response
