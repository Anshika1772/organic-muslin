"""
Django settings for Mridu Sut D2C Platform.
Follows PRD v1.0 Draft — PostgreSQL primary, Redis/Celery async, OWASP-aligned security.
"""
import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR.parent / ".env")
load_dotenv(BASE_DIR / ".env")

# ---------- Brand & Business Config (PROPOSED / Configurable) ----------
BRAND_NAME = os.getenv("BRAND_NAME", "Mridu Sut")
BRAND_TAGLINE = os.getenv("BRAND_TAGLINE", "Little Moments, Wrapped in Love.")
BASE_CURRENCY = os.getenv("BASE_CURRENCY", "INR")
BUSINESS_TIMEZONE = os.getenv("BUSINESS_TIMEZONE", "Asia/Kolkata")
DEMO_MODE = os.getenv("DJANGO_ENV", "development") != "production"

# ---------- Core Security ----------
DJANGO_ENV = os.getenv("DJANGO_ENV", "development").lower()
IS_PRODUCTION = DJANGO_ENV == "production"
DEV_DEFAULT_SECRET = "dev-only-insecure-secret-key-replace-in-production-organic-muslin-d2c-2026"
DEV_DEFAULT_WEBHOOK_SECRET = "sandbox-webhook-secret-change-in-production"
DEV_DEFAULT_SHIPPING_WEBHOOK_SECRET = "sandbox-shipping-secret-change-in-production"

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", DEV_DEFAULT_SECRET)
DEBUG = os.getenv("DJANGO_DEBUG", "true").lower() in ("1", "true", "yes")
ALLOWED_HOSTS = [
    h.strip()
    for h in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
    if h.strip()
]

# Application-level MFA encryption key (Fernet). Auto-derived deterministically ONLY in dev/test.
MFA_ENCRYPTION_KEY = os.getenv("MFA_ENCRYPTION_KEY", "")

# ---------- Applications ----------
INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "django.contrib.auth",
    "django.contrib.sessions",
    # Third-party
    "rest_framework",
    "corsheaders",
    "drf_spectacular",
    # Local domain apps
    "apps.core",
    "apps.accounts",
    "apps.catalog",
    "apps.inventory",
    "apps.commerce",
    "apps.cms",
    "apps.audit",
]

# ---------- Middleware ----------
MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "apps.core.middleware.RequestIdMiddleware",
    "apps.core.middleware.SecurityHeadersMiddleware",
    "apps.accounts.middleware.SeparateSessionAuthMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
            ],
        },
    },
]

# ---------- Database (PostgreSQL primary; SQLite ONLY for local dev/CI fallback) ----------
def build_database_config(*, is_production: bool, use_sqlite: bool, database_url: str, base_dir: Path) -> dict:
    """Build Django DATABASES config; production strictly requires a valid PostgreSQL DATABASE_URL."""
    from django.core.exceptions import ImproperlyConfigured

    raw_url = (database_url or "").strip()
    if is_production:
        if use_sqlite:
            raise ImproperlyConfigured("USE_SQLITE must be false in production; configure PostgreSQL DATABASE_URL.")
        if not raw_url:
            raise ImproperlyConfigured("DATABASE_URL is required in production and must use PostgreSQL.")
        parsed = urlparse(raw_url)
        if parsed.scheme not in ("postgres", "postgresql"):
            raise ImproperlyConfigured(
                f"Unsupported DATABASE_URL scheme '{parsed.scheme or 'missing'}' in production; use postgres:// or postgresql://."
            )
        db_name = unquote(parsed.path.lstrip("/"))
        if not parsed.hostname or not db_name:
            raise ImproperlyConfigured("DATABASE_URL in production must include a hostname and database name.")
    elif use_sqlite or not raw_url:
        return {
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": base_dir / "db.sqlite3",
                "OPTIONS": {"timeout": 30},
            }
        }
    else:
        parsed = urlparse(raw_url)
        if parsed.scheme not in ("postgres", "postgresql"):
            raise ImproperlyConfigured(
                f"Unsupported DATABASE_URL scheme '{parsed.scheme or 'missing'}'; use postgres:// or postgresql://."
            )
        db_name = unquote(parsed.path.lstrip("/"))
        if not parsed.hostname or not db_name:
            raise ImproperlyConfigured("DATABASE_URL must include a hostname and database name.")

    db_options = {"connect_timeout": 10}
    sslmode = parse_qs(parsed.query).get("sslmode", [None])[0]
    if sslmode:
        db_options["sslmode"] = sslmode
    return {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": db_name,
            "USER": unquote(parsed.username) if parsed.username else "omd_user",
            "PASSWORD": unquote(parsed.password) if parsed.password else "",
            "HOST": parsed.hostname,
            "PORT": str(parsed.port or 5432),
            "CONN_MAX_AGE": 60,
            "OPTIONS": db_options,
        }
    }


USE_SQLITE = os.getenv("USE_SQLITE", "true").lower() in ("1", "true", "yes")
DATABASE_URL = os.getenv("DATABASE_URL", "")
DATABASES = build_database_config(
    is_production=IS_PRODUCTION,
    use_sqlite=USE_SQLITE,
    database_url=DATABASE_URL,
    base_dir=BASE_DIR,
)

# ---------- Caching (Redis when available; LocMem fallback in dev/test) ----------
REDIS_URL = os.getenv("REDIS_URL", "")
if REDIS_URL and not USE_SQLITE:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "omd-local-cache",
        }
    }

# ---------- Celery ----------
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/1")
CELERY_TASK_ALWAYS_EAGER = os.getenv("CELERY_TASK_ALWAYS_EAGER", "true").lower() in ("1", "true", "yes")
CELERY_TASK_EAGER_PROPAGATES = False
CELERY_TIMEZONE = BUSINESS_TIMEZONE
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"

# ---------- Password Hashing (Argon2id preferred per PRD Section 15.2 & 44) ----------
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

# ---------- Session & Cookie Settings (Separate Storefront vs Admin) ----------
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() in ("1", "true", "yes")
COOKIE_SAMESITE = "Lax"

CUSTOMER_SESSION_COOKIE_NAME = "omd_customer_session"
CUSTOMER_CSRF_COOKIE_NAME = "omd_customer_csrf"
CUSTOMER_SESSION_TIMEOUT_SECONDS = int(os.getenv("CUSTOMER_SESSION_TIMEOUT_SECONDS", 1209600))  # 14 days

ADMIN_SESSION_COOKIE_NAME = "omd_admin_session"
ADMIN_CSRF_COOKIE_NAME = "omd_admin_csrf"
ADMIN_SESSION_IDLE_SECONDS = int(os.getenv("ADMIN_SESSION_IDLE_SECONDS", 1800))  # 30 min (PROPOSED)
ADMIN_SESSION_ABSOLUTE_SECONDS = int(os.getenv("ADMIN_SESSION_ABSOLUTE_SECONDS", 43200))  # 12 h (PROPOSED)

CART_COOKIE_NAME = "omd_cart_key"
CART_EXPIRY_DAYS = 30  # BR-S09

# Auth lockout rules (PRD FR-AUTH-02, PROPOSED)
MAX_LOGIN_ATTEMPTS = int(os.getenv("MAX_LOGIN_ATTEMPTS", 5))
LOGIN_LOCKOUT_MINUTES = int(os.getenv("LOGIN_LOCKOUT_MINUTES", 15))
VERIFY_TOKEN_EXPIRY_HOURS = 24
RESET_TOKEN_EXPIRY_MINUTES = 30
MFA_TOKEN_EXPIRY_MINUTES = 5

# ---------- CORS & CSRF ----------
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOWED_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ALLOWED_ORIGINS",
        "http://localhost:3000,http://localhost:3001,http://127.0.0.1:3000,http://127.0.0.1:3001",
    ).split(",")
    if o.strip()
]
CORS_ALLOW_HEADERS = [
    "accept",
    "accept-encoding",
    "authorization",
    "content-type",
    "dnt",
    "origin",
    "user-agent",
    "x-csrftoken",
    "x-requested-with",
    "idempotency-key",
    "x-country",
    "x-cart-key",
    "x-admin-token",
    "x-customer-token",
    "x-test-checkout-key",
]
CORS_EXPOSE_HEADERS = ["x-request-id", "retry-after", "content-disposition"]
CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CSRF_TRUSTED_ORIGINS",
        "http://localhost:3000,http://localhost:3001,http://127.0.0.1:3000,http://127.0.0.1:3001",
    ).split(",")
    if o.strip()
]

# ---------- Django REST Framework ----------
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
        "rest_framework.parsers.FormParser",
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
    "EXCEPTION_HANDLER": "apps.core.exceptions.prd_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.PRDPagination",
    "PAGE_SIZE": 24,
    "UNAUTHENTICATED_USER": None,
    # Disable DRF ?format= interception so PRD API-43 ?format=csv works cleanly
    "URL_FORMAT_OVERRIDE": None,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Mridu Sut D2C Platform API",
    "DESCRIPTION": (
        "Versioned REST API for the custom Mridu Sut D2C storefront (/api/v1/) "
        "and separate custom admin dashboard (/api/v1/admin/). Little Moments, Wrapped in Love."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# ---------- Internationalization & Timezone ----------
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# ---------- Static & Media / Storage Abstraction ----------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
PRIVATE_MEDIA_ROOT = BASE_DIR / "private_media"
MEDIA_CDN_BASE_URL = os.getenv("MEDIA_CDN_BASE_URL", "http://localhost:8000/media")
STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "local").lower()  # local | s3 | r2
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "")
S3_REGION = os.getenv("S3_REGION", "auto")
S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL", "")
S3_ACCESS_KEY_ID = os.getenv("S3_ACCESS_KEY_ID", "")
S3_SECRET_ACCESS_KEY = os.getenv("S3_SECRET_ACCESS_KEY", "")
ADMIN_ALERT_EMAIL = os.getenv("ADMIN_ALERT_EMAIL", "")

# ---------- Provider Adapter Configuration (All TBD — Sandbox defaults) ----------
PAYMENT_PROVIDER = os.getenv("PAYMENT_PROVIDER", "sandbox").lower()
PAYMENT_WEBHOOK_SECRET = os.getenv("PAYMENT_WEBHOOK_SECRET", "sandbox-webhook-secret-change-in-production")
RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "")
RAZORPAY_WEBHOOK_SECRET = os.getenv("RAZORPAY_WEBHOOK_SECRET", "")
SHIPPING_PROVIDER = os.getenv("SHIPPING_PROVIDER", "sandbox").lower()
SHIPPING_WEBHOOK_SECRET = os.getenv("SHIPPING_WEBHOOK_SECRET", "sandbox-shipping-secret-change-in-production")
SHIPROCKET_EMAIL = os.getenv("SHIPROCKET_EMAIL", "")
SHIPROCKET_PASSWORD = os.getenv("SHIPROCKET_PASSWORD", "")
SHIPROCKET_API_TOKEN = os.getenv("SHIPROCKET_API_TOKEN", "")
SHIPROCKET_PICKUP_LOCATION = os.getenv("SHIPROCKET_PICKUP_LOCATION", "Primary")
# Explicit safety gate: never book real shipments unless explicitly enabled
SHIPROCKET_LIVE_BOOKING_ENABLED = os.getenv("SHIPROCKET_LIVE_BOOKING_ENABLED", "false").lower() in ("1", "true", "yes")
EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "console").lower()
EMAIL_FROM_ADDRESS = os.getenv("EMAIL_FROM_ADDRESS", "noreply@example.com")
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
WHATSAPP_PROVIDER = os.getenv("WHATSAPP_PROVIDER", "sandbox").lower()

# Store checkout mode: "open" | "test_closed"
# Fail-closed in production: unset/empty/unknown defaults to "test_closed"
_raw_store_mode = os.getenv("STORE_MODE", "").strip().lower()
if _raw_store_mode in ("open", "test_closed"):
    STORE_MODE = _raw_store_mode
else:
    STORE_MODE = "test_closed" if IS_PRODUCTION else "open"
TEST_CHECKOUT_ACCESS_KEY = os.getenv("TEST_CHECKOUT_ACCESS_KEY", "")
TEST_ACCESS_COOKIE_NAME = "omd_test_access"
TEST_ACCESS_CSRF_COOKIE_NAME = "omd_test_csrf"
TEST_ACCESS_COOKIE_TTL_SECONDS = int(os.getenv("TEST_ACCESS_COOKIE_TTL_SECONDS", 7200))  # 2 hours
TEST_ACCESS_MAX_FAILED_ATTEMPTS = int(os.getenv("TEST_ACCESS_MAX_FAILED_ATTEMPTS", 5))
TEST_ACCESS_LOCKOUT_SECONDS = int(os.getenv("TEST_ACCESS_LOCKOUT_SECONDS", 900))  # 15 minutes
# Number of trusted reverse proxies appending to X-Forwarded-For (Render = 1)
TRUSTED_PROXY_COUNT = max(1, int(os.getenv("TRUSTED_PROXY_COUNT", 1)))
# Optional shared HMAC secret between Vercel proxy and Render backend to verify edge client IP
PROXY_SHARED_SECRET = os.getenv("PROXY_SHARED_SECRET", "")

# ---------- Business Defaults (All PROPOSED & configurable in Admin Settings) ----------
DEFAULT_RESERVATION_MINUTES = 15  # BR-S02
DEFAULT_LOW_STOCK_THRESHOLD = 5   # BR-S07
DEFAULT_MAX_CART_QTY = 10         # BR-S10
DEFAULT_MAX_CART_LINES = 20       # PRD 30.5
DEFAULT_RETURN_WINDOW_DAYS = 15   # BR-R01
DEFAULT_HANDLING_DAYS = 2         # BR-O07
DEFAULT_CERT_EXPIRY_ALERT_DAYS = 30  # FR-ADM-06
DEFAULT_FREE_SHIPPING_THRESHOLD_MINOR = 199900  # Rs. 1,999 (PROPOSED)
DEFAULT_GIFT_WRAP_PRICE_MINOR = 14900           # Rs. 149 (PROPOSED)
DEFAULT_REFUND_APPROVAL_THRESHOLD_MINOR = 250000  # Rs. 2,500 (PROPOSED)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
FRONTEND_STOREFRONT_URL = os.getenv("NEXT_PUBLIC_STOREFRONT_URL", "http://localhost:3000")
FRONTEND_ADMIN_URL = os.getenv("NEXT_PUBLIC_ADMIN_URL", "http://localhost:3001")

# ---------- Production Safety Guards ----------
ALLOW_SANDBOX_PAYMENTS = os.getenv("ALLOW_SANDBOX_PAYMENTS", "false").lower() in ("1", "true", "yes")

if IS_PRODUCTION:
    from django.core.exceptions import ImproperlyConfigured

    if DEBUG:
        raise ImproperlyConfigured("DJANGO_DEBUG must be false when DJANGO_ENV=production.")
    if SECRET_KEY == DEV_DEFAULT_SECRET or len(SECRET_KEY) < 50:
        raise ImproperlyConfigured("Set a strong unique DJANGO_SECRET_KEY (min 50 chars) in production.")
    if USE_SQLITE:
        raise ImproperlyConfigured("USE_SQLITE must be false in production; configure PostgreSQL DATABASE_URL.")
    if not REDIS_URL:
        raise ImproperlyConfigured("REDIS_URL is required in production so rate limits and cache are shared across workers.")
    if not COOKIE_SECURE:
        raise ImproperlyConfigured("COOKIE_SECURE must be true in production (HTTPS required).")
    if not MFA_ENCRYPTION_KEY:
        raise ImproperlyConfigured("MFA_ENCRYPTION_KEY must be explicitly configured in production.")
    if PAYMENT_WEBHOOK_SECRET == DEV_DEFAULT_WEBHOOK_SECRET:
        raise ImproperlyConfigured("Replace default PAYMENT_WEBHOOK_SECRET in production.")
    if SHIPPING_WEBHOOK_SECRET == DEV_DEFAULT_SHIPPING_WEBHOOK_SECRET:
        raise ImproperlyConfigured("Replace default SHIPPING_WEBHOOK_SECRET in production.")
    if PAYMENT_PROVIDER == "sandbox" and not ALLOW_SANDBOX_PAYMENTS:
        raise ImproperlyConfigured(
            "PAYMENT_PROVIDER cannot be 'sandbox' when DJANGO_ENV=production "
            "(set ALLOW_SANDBOX_PAYMENTS=true only for initial non-transactional preview deploys)."
        )
    if PAYMENT_PROVIDER == "razorpay":
        if not RAZORPAY_KEY_ID or not RAZORPAY_KEY_SECRET:
            raise ImproperlyConfigured("RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET are required when PAYMENT_PROVIDER=razorpay.")
        if not RAZORPAY_WEBHOOK_SECRET:
            raise ImproperlyConfigured("RAZORPAY_WEBHOOK_SECRET is required when PAYMENT_PROVIDER=razorpay.")
    if STORAGE_BACKEND in ("s3", "r2"):
        if not S3_BUCKET_NAME or not S3_ACCESS_KEY_ID or not S3_SECRET_ACCESS_KEY:
            raise ImproperlyConfigured(
                "S3_BUCKET_NAME, S3_ACCESS_KEY_ID, and S3_SECRET_ACCESS_KEY are required when STORAGE_BACKEND=s3 or r2."
            )
    if EMAIL_PROVIDER == "resend":
        if not RESEND_API_KEY or not EMAIL_FROM_ADDRESS or EMAIL_FROM_ADDRESS == "noreply@example.com":
            raise ImproperlyConfigured(
                "RESEND_API_KEY and a verified EMAIL_FROM_ADDRESS are required when EMAIL_PROVIDER=resend."
            )
    if SHIPPING_PROVIDER == "shiprocket":
        if not SHIPROCKET_API_TOKEN and (not SHIPROCKET_EMAIL or not SHIPROCKET_PASSWORD):
            raise ImproperlyConfigured(
                "SHIPROCKET_API_TOKEN or SHIPROCKET_EMAIL + SHIPROCKET_PASSWORD are required when SHIPPING_PROVIDER=shiprocket."
            )

    # TLS proxy & HSTS hardening for Render
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", "true").lower() in ("1", "true", "yes")
    SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]
    SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "3600"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
