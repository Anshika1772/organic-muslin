# Production Deployment Guide — Vercel + Render

**Platform:** Organic Muslin D2C E-Commerce Platform  
**Target Topology:**
1. **Storefront Frontend** → Vercel Project 1 (`apps/storefront`)
2. **Admin Panel Frontend** → Vercel Project 2 (`apps/admin` — completely separate project & domain)
3. **Django REST API Backend** → Render Web Service (`backend`)
4. **PostgreSQL 16** → Render Managed PostgreSQL
5. **Redis 7** → Render Key Value (Redis)
6. **Celery Worker** → Render Background Worker (`backend`)
7. **Celery Beat** → Render Background Worker (`backend`, **strictly 1 instance**)

> **Important Status Notice:**  
> This guide is an **inspection and deployment blueprint only**. No deployment has been executed and **no existing project files have been modified**. Review Section 12 (**Files Needing Changes Before Deployment**) and approve before applying pre-deployment code edits.

---

## 1. Project Structure & Root Directories

The workspace is a monorepo (currently **not** initialized as a Git repository — `.git` is absent):

| Component | Root Directory | Framework / Runtime | Local Port |
| --- | --- | --- | --- |
| Customer Storefront | `apps/storefront` | Next.js `15.5.31`, React `19`, TypeScript `5.7`, Tailwind CSS `3.4` | `3000` |
| Separate Custom Admin | `apps/admin` | Next.js `15.5.31`, React `19`, TypeScript `5.7`, Tailwind CSS `3.4`, Recharts `2.15` | `3001` |
| REST API Backend | `backend` | Django (`>=5.1,<6.0` in `requirements.txt`), DRF (`>=3.15,<4.0`), Gunicorn | `8000` (local fallback `8010`) |
| Docker Reference | `infrastructure/docker-compose.yml` | 7-service compose stack (see Section 10) | — |

### Version Notes
- **Python (Render):** Pin **Python `3.12.x`** (`backend/Dockerfile` uses `python:3.12-slim`). This matters because `backend/requirements.txt` pins `psycopg[binary]>=3.2,<4.0; python_version < "3.14"`.
- **Node.js (Vercel):** Pin **Node.js `22.x`** (matches both frontend Dockerfiles using `node:22-alpine`).
- **Workspace Lockfiles:** Both `package-lock.json` at the repo root and inside `apps/storefront/` and `apps/admin/` exist. Next.js builds emit a benign multiple-lockfile warning unless `outputFileTracingRoot` is configured.

---

## 2. Exact Build & Start Settings

### A. Vercel Project 1 — Storefront (`apps/storefront`)
| Setting | Exact Value |
| --- | --- |
| Framework Preset | `Next.js` |
| Root Directory | `apps/storefront` |
| Node.js Version | `22.x` |
| Install Command | `npm install` (or `npm ci`) |
| Build Command | `npm run build` |
| Output Directory | `.next` (default) |
| Development Command | `npm run dev` |

- Routes built: **29 routes** (incl. dynamic server route `ƒ /api/v1/[...path]` which proxies requests at runtime to Render).
- `apps/storefront/next.config.ts` already sets `skipTrailingSlashRedirect: true` and `images: { unoptimized: true }`.

### B. Vercel Project 2 — Custom Admin Panel (`apps/admin`)
| Setting | Exact Value |
| --- | --- |
| Framework Preset | `Next.js` |
| Root Directory | `apps/admin` |
| Node.js Version | `22.x` |
| Install Command | `npm install` (or `npm ci`) |
| Build Command | `npm run build` |
| Output Directory | `.next` (default) |
| Development Command | `npm run dev` |

- Routes built: **20 routes** (incl. dynamic server route `ƒ /api/v1/[...path]` which proxies admin requests at runtime to Render).
- `apps/admin/next.config.ts` already sets `skipTrailingSlashRedirect: true` and `images: { unoptimized: true }`.

### C. Render Web Service — Django Backend (`backend`)
| Setting | Exact Value |
| --- | --- |
| Runtime | `Python 3` (pin `PYTHON_VERSION=3.12.x`) or `Docker` (`backend/Dockerfile`) |
| Root Directory | `backend` |
| Build Command | `pip install -r requirements.txt && python manage.py collectstatic --noinput` |
| Pre-Deploy Command | `python manage.py migrate --noinput` |
| Start Command | `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 3 --timeout 120` |
| Health Check Path | `/api/health/` |
| Region | Choose **same region** as Render PostgreSQL, Render Redis, and close to Vercel serverless region (e.g., `Singapore` for India launch market) |

> **Critical Note on Render Free Plan:** Free Render web services spin down after 15 minutes of inactivity (30–60s cold start), which exceeds Vercel Hobby's default 10s serverless proxy timeout and causes `502` errors. Use an **always-on** Render plan (Starter or higher) for production.

---

## 3. Django Production Requirements Audit

Present in `backend/requirements.txt`:
- `Django>=5.1,<6.0`, `djangorestframework>=3.15,<4.0`, `django-cors-headers>=4.4,<5.0`, `django-filter>=24.3,<25.0`, `drf-spectacular>=0.27,<1.0`
- `psycopg[binary]>=3.2,<4.0; python_version < "3.14"` (installs cleanly on Render Python `3.12`)
- `gunicorn>=22.0,<24.0` (already added)
- `argon2-cffi>=23.1`, `cryptography>=42.0`, `pyotp>=2.9`, `qrcode>=7.4`, `nh3>=0.2.17`
- `celery>=5.4,<6.0`, `redis>=5.0,<6.0`
- `Pillow>=10.4`, `python-dotenv>=1.0`, `reportlab>=4.2`

**Missing / Required Before Production:**
1. **`whitenoise`** — Not currently in `requirements.txt` or `MIDDLEWARE`. Without it, `DJANGO_DEBUG=false` cannot serve static assets (such as Swagger UI CSS/JS).
2. **`boto3`** (and/or `django-storages`) — Not currently installed. Required once S3/R2 object storage is wired into `backend/apps/core/adapters/storage.py`.
3. **Production adapter implementations (critical blocker):**
   - `backend/config/settings.py:296` intentionally raises `ImproperlyConfigured` if `DJANGO_ENV=production` and `PAYMENT_PROVIDER=sandbox`.
   - `backend/apps/core/adapters/payments.py` currently raises `NotImplementedError` for any provider other than `sandbox`.
   - `backend/apps/core/adapters/shipping.py`, `notifications.py` (Email & WhatsApp), and `storage.py` likewise raise `NotImplementedError` for non-sandbox/non-local providers.
   - **Action needed:** Before going live with `DJANGO_ENV=production`, implement at least your chosen payment provider adapter (e.g., Razorpay/Stripe), email adapter (e.g., SES/SendGrid/Postmark/SMTP), shipping adapter, and S3-compatible storage adapter.
4. **Django version parity note:** Local dev venv runs Django `6.1.4` on Python `3.15.3`, whereas `requirements.txt` pins `Django>=5.1,<6.0` for Python `3.12`. Re-run the Pytest suite inside Python `3.12` / Django `5.x` during staging/CI before launch.

---

## 4. Database Configuration & Migrations

- **Engine:** `django.db.backends.postgresql` when `USE_SQLITE=false` and `DATABASE_URL` is set (`backend/config/settings.py:90–103`).
- **URL Parsing:** Already uses `urllib.parse.unquote()` on `NAME`, `USER`, and `PASSWORD` (safe for special characters) with `CONN_MAX_AGE=60` and `connect_timeout=10`.
- **Existing Migrations (8 files across all 6 domain apps):**
  - `apps/accounts/migrations/0001_initial.py`
  - `apps/audit/migrations/0001_initial.py`, `0002_initial.py`
  - `apps/catalog/migrations/0001_initial.py`, `0002_initial.py`
  - `apps/cms/migrations/0001_initial.py`
  - `apps/commerce/migrations/0001_initial.py`
  - `apps/inventory/migrations/0001_initial.py`
- **Production Database Warning:**
  - **Do NOT run `python manage.py seed_demo_data` in production** (it is blocked in code when `DJANGO_ENV=production`).
  - Verify SSL requirement if using external Postgres (e.g., Supabase/Neon/RDS require `sslmode=require` — currently `OPTIONS` only sets `connect_timeout`; Render internal Postgres connects over private network, external Postgres URLs may need `sslmode=require` parsed from `DATABASE_URL`).
  - Create initial production roles & Owner account via a dedicated shell/script with a **unique 160-bit TOTP secret** (`pyotp.random_base32()`), **never** `JBSWY3DPEHPK3PXP`.
- **Backups:** Enable daily encrypted automated backups / Point-in-Time Recovery (PRD target: RPO 24h / RTO 4h) and schedule quarterly restore drills.

---

## 5. Redis & Celery Configuration

`backend/config/__init__.py` exports `celery_app` and `backend/config/celery.py` defines 3 Beat schedules matching existing `@shared_task` functions:

| Beat Job Name | Task Path | Schedule |
| --- | --- | --- |
| `release-expired-stock-reservations` | `apps.inventory.tasks.release_expired_reservations` | Every 5 minutes |
| `check-expiring-certifications` | `apps.catalog.tasks.check_expiring_certifications` | Daily at `02:00` (`Asia/Kolkata`) |
| `deactivate-expired-coupons` | `apps.commerce.tasks.deactivate_expired_coupons` | Every 15 minutes |

**Render Services Required:**
- **Render Key Value (Redis 7)** → Provides internal `REDIS_URL` (e.g., `redis://red-xxxx:6379`).
- **Celery Worker** (`Render Background Worker`, Root: `backend`):
  - Start Command: `celery -A config worker --loglevel=info --concurrency=2`
- **Celery Beat** (`Render Background Worker`, Root: `backend`, **strictly 1 instance**):
  - Start Command: `celery -A config beat --loglevel=info`
- **Important Bug/Hardening Note:** `backend/apps/catalog/tasks.py:24` sends certificate expiry alerts to a hardcoded placeholder `"operations@example.com"`. Replace with a configurable `Setting` or active Owner/Operations admin emails before production.
- **Django Cache:** `settings.py:115` activates `django.core.cache.backends.redis.RedisCache` automatically when `REDIS_URL` is set and `USE_SQLITE=false`.
- **TLS Redis Note:** If using Upstash or Render external TLS Redis (`rediss://...`), verify Celery broker SSL parameters (`ssl_cert_reqs`). Internal Render Redis (`redis://...`) works directly over Render's private network.

---

## 6. Complete Environment Variable Matrix

> **Never commit `.env` or `.env.local`.** Confirm `.gitignore` excludes them (already configured). Never paste real secrets into chat or source files.

### A. Vercel Project 1 — Storefront (`apps/storefront`)
| Variable | Production Value | Exposure | Required |
| --- | --- | --- | --- |
| `BACKEND_INTERNAL_URL` | `https://<your-render-api>.onrender.com` (no trailing slash) | Server-only | **Yes** |
| `NEXT_PUBLIC_BRAND_NAME` | Final approved brand name (e.g., `Organic Muslin`) | Public | Yes |
| `NEXT_PUBLIC_DEMO_MODE` | `false` (hides demo login hints) | Public | **Yes** |

### B. Vercel Project 2 — Custom Admin (`apps/admin`)
| Variable | Production Value | Exposure | Required |
| --- | --- | --- | --- |
| `BACKEND_INTERNAL_URL` | `https://<your-render-api>.onrender.com` (no trailing slash) | Server-only | **Yes** |
| `NEXT_PUBLIC_DEMO_MODE` | `false` (strictly hides demo creds & Dev TOTP Helper) | Public | **Yes** |

### C. Render Services — Backend, Celery Worker & Celery Beat (`backend`)
Apply the shared group below to all 3 Render Python services (Backend Web, Celery Worker, Celery Beat):

| Variable | Production Value / Generation Method | Notes |
| --- | --- | --- |
| `PYTHON_VERSION` | `3.12.9` | Ensures `psycopg[binary]` installs |
| `DJANGO_ENV` | `production` | Activates `ImproperlyConfigured` guards & sets `DEMO_MODE=False` |
| `DJANGO_DEBUG` | `false` | Mandatory in production |
| `DJANGO_SECRET_KEY` | `<generate 64+ random chars>` | `python -c "import secrets; print(secrets.token_urlsafe(64))"` |
| `DJANGO_ALLOWED_HOSTS` | `<api-service>.onrender.com,api.<yourdomain>.com` | Comma-separated, no `https://` |
| `MFA_ENCRYPTION_KEY` | `<generate Fernet key>` | `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `USE_SQLITE` | `false` | Mandatory in production |
| `DATABASE_URL` | Render Postgres **Internal Database URL** | Keep private over internal network |
| `REDIS_URL` | Render Key Value **Internal URL** | Shared cache backend |
| `CELERY_BROKER_URL` | `<REDIS_URL>/0` | Matches Redis DB 0 |
| `CELERY_RESULT_BACKEND` | `<REDIS_URL>/1` | Matches Redis DB 1 |
| `CELERY_TASK_ALWAYS_EAGER` | `false` | Mandatory so async tasks run in Worker |
| `COOKIE_SECURE` | `true` | Mandatory over HTTPS |
| `CORS_ALLOWED_ORIGINS` | `https://<store-domain>,https://<admin-domain>` | Exact HTTPS origins, no trailing slashes |
| `CSRF_TRUSTED_ORIGINS` | `https://<store-domain>,https://<admin-domain>` | Exact HTTPS origins, no trailing slashes |
| `NEXT_PUBLIC_STOREFRONT_URL` | `https://<store-domain>` | Used by Django for email verification/reset/tracking links |
| `NEXT_PUBLIC_ADMIN_URL` | `https://<admin-domain>` | Used by Django admin links |
| `BRAND_NAME` | Final approved brand name | Working name is TBD |
| `BRAND_TAGLINE` | Approved tagline | — |
| `BASE_CURRENCY` | `INR` | Configurable launch currency |
| `BUSINESS_TIMEZONE` | `Asia/Kolkata` | Used by Celery Beat schedule |
| `STORAGE_BACKEND` | `s3` | Requires S3/R2 adapter implementation first |
| `MEDIA_CDN_BASE_URL` | `https://cdn.<yourdomain>.com` | Public product images only |
| `S3_BUCKET_NAME` | `<bucket>` | Separate public vs private prefixes/buckets |
| `S3_REGION` | `<region>` | e.g., `ap-south-1` or `auto` (R2) |
| `S3_ENDPOINT_URL` | `<endpoint>` | Required for Cloudflare R2 / non-AWS S3 |
| `S3_ACCESS_KEY_ID` | `<secret>` | Rotate periodically |
| `S3_SECRET_ACCESS_KEY` | `<secret>` | Rotate periodically |
| `PAYMENT_PROVIDER` | `<razorpay/stripe/...>` | Cannot be `sandbox` when `DJANGO_ENV=production` |
| `PAYMENT_WEBHOOK_SECRET` | `<unique random/provider secret>` | Default dev value is blocked in prod |
| `PAYMENT_API_KEY` | `<live key>` | Provider credential |
| `PAYMENT_API_SECRET` | `<live secret>` | Provider credential |
| `SHIPPING_PROVIDER` | `<shiprocket/delhivery/dhl/...>` | Requires live adapter |
| `SHIPPING_WEBHOOK_SECRET` | `<unique random/provider secret>` | Default dev value is blocked in prod |
| `SHIPPING_API_KEY` | `<live key>` | Provider credential |
| `EMAIL_PROVIDER` | `<ses/sendgrid/postmark/smtp>` | Requires live adapter |
| `EMAIL_FROM_ADDRESS` | `noreply@<yourdomain>.com` | Must pass SPF/DKIM/DMARC |
| `WHATSAPP_PROVIDER` | `<meta_cloud/...>` | Opt-in gated (`FR-NTF-02`) |
| `ADMIN_SESSION_IDLE_SECONDS` | `1800` | Proposed 30 min idle timeout |
| `ADMIN_SESSION_ABSOLUTE_SECONDS` | `43200` | Proposed 12 h max lifetime |
| `CUSTOMER_SESSION_TIMEOUT_SECONDS` | `1209600` | 14 days |
| `MAX_LOGIN_ATTEMPTS` | `5` | Account lockout threshold |
| `LOGIN_LOCKOUT_MINUTES` | `15` | Lockout duration |

*(Note: `SMTP_*`, `WHATSAPP_API_TOKEN`, and `WHATSAPP_PHONE_NUMBER_ID` from `.env.example` should be wired into `settings.py` when implementing the live adapters.)*

---

## 7. CORS, CSRF, Cookies & Proxy Architecture

### Why the Existing Next.js Proxy Architecture Works Great on Vercel + Render
Both frontends route browser requests through their own server-side Next.js API route handlers:
- Storefront Browser → `https://store.yourdomain.com/api/v1/*` → Vercel Serverless (`apps/storefront/src/app/api/v1/[...path]/route.ts`) → Render (`https://api.yourdomain.com/api/v1/*`)
- Admin Browser → `https://admin.yourdomain.com/api/v1/admin/*` → Vercel Serverless (`apps/admin/src/app/api/v1/[...path]/route.ts`) → Render (`https://api.yourdomain.com/api/v1/admin/*`)

**Key Benefits:**
- **First-party cookies:** Because Django does not set a `Domain=` attribute on `Set-Cookie`, both `omd_customer_session` and `omd_admin_session` become strictly host-only, `HttpOnly; Secure; SameSite=Lax` cookies on their respective Vercel domains (no cross-site cookie blocking in Safari/Chrome!).
- **Strict session isolation:** Storefront proxy no longer forwards `x-admin-token`.
- **Production token behavior:** `admin_auth_mfa` returns `session_token: None` when `DEMO_MODE=False`, so production relies purely on `HttpOnly` cookies.

**Items to Tighten Before Deploy:**
1. **CORS / CSRF Env Vars:** Set exact production HTTPS origins in `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` on Render (never `*`).
2. **Webhook Routing:** Configure Payment & Shipping provider webhooks to call **Render directly** (`https://api.yourdomain.com/api/v1/webhooks/payments/` and `/api/v1/webhooks/shipping/`) so raw request bodies and HMAC signature headers arrive unaltered.
3. **CSRF Middleware Note:** `django.middleware.csrf.CsrfViewMiddleware` is currently **not** in `MIDDLEWARE` (protection currently relies on `SameSite=Lax` + separate cookies). Adding explicit CSRF token validation (or `Origin`/`Referer` allowlist verification on state-changing cookie-authenticated requests) is recommended pre-launch.
4. **Client IP & User-Agent Forwarding:** Neither Next.js `route.ts` proxy currently forwards `x-forwarded-for` or `user-agent` to Render, meaning audit logs and rate limits would see Vercel's serverless IP instead of the real client IP unless forwarded.
5. **Proxy Fail-Fast:** Both `route.ts` proxies fall back to `http://127.0.0.1:8000` if `BACKEND_INTERNAL_URL` is missing — change to return a clear `500` configuration error in production if unset.
6. **Vercel Function Timeout:** Add `export const maxDuration = 30;` (or plan-appropriate limit) to both `route.ts` proxies so PDF generation and payment calls don't prematurely time out.

---

## 8. Hardcoded Localhost / Port References Found

Complete scan across `apps/storefront/src`, `apps/admin/src`, `backend/apps`, `backend/api`, and `backend/config`:

| File | Line | Reference | Impact |
| --- | --- | --- | --- |
| `apps/storefront/src/app/api/v1/[...path]/route.ts` | 7 | `"http://127.0.0.1:8000"` | Fallback only when `BACKEND_INTERNAL_URL` is unset |
| `apps/storefront/src/lib/api.ts` | 5 | `"http://127.0.0.1:8000/api/v1"` | SSR fallback only when `BACKEND_INTERNAL_URL` is unset |
| `apps/admin/src/app/api/v1/[...path]/route.ts` | 7 | `"http://127.0.0.1:8000"` | Fallback only when `BACKEND_INTERNAL_URL` is unset |
| `backend/config/settings.py` | 32 | `"localhost,127.0.0.1,testserver"` | Default only if `DJANGO_ALLOWED_HOSTS` is unset |
| `backend/config/settings.py` | 99 | `"localhost"` | Postgres host fallback only if `DATABASE_URL` omits hostname |
| `backend/config/settings.py` | 132 | `"redis://localhost:6379/0"` | Default only if `CELERY_BROKER_URL` is unset |
| `backend/config/settings.py` | 133 | `"redis://localhost:6379/1"` | Default only if `CELERY_RESULT_BACKEND` is unset |
| `backend/config/settings.py` | 176 | `"http://localhost:3000,http://localhost:3001,..."` | Default only if `CORS_ALLOWED_ORIGINS` is unset |
| `backend/config/settings.py` | 201 | `"http://localhost:3000,http://localhost:3001,..."` | Default only if `CSRF_TRUSTED_ORIGINS` is unset |
| `backend/config/settings.py` | 252 | `"http://localhost:8000/media"` | Default only if `MEDIA_CDN_BASE_URL` is unset |
| `backend/config/settings.py` | 277 | `"http://localhost:3000"` | Default only if `NEXT_PUBLIC_STOREFRONT_URL` is unset |
| `backend/config/settings.py` | 278 | `"http://localhost:3001"` | Default only if `NEXT_PUBLIC_ADMIN_URL` is unset |

All 12 are **env-configurable fallbacks** (zero hardcoded browser API calls to localhost). All packing-slip PDF links use relative `/api/v1/orders/.../packing-slip/` paths routed cleanly through the Vercel proxy.

---

## 9. Media & Static File Storage Requirements

1. **Product Editorial Photos (12 static images):** Live inside `apps/storefront/public/images/*.jpg` and are served natively from Vercel's global Edge CDN. Zero Render involvement required.
2. **User/Admin Uploaded Files (critical):**
   - Product gallery uploads, customer return-defect photos, and private supplier/GOTS certificate PDFs currently use `LocalObjectStorage` (`backend/media/` and `backend/private_media/`).
   - **Render's local disk is ephemeral** (wiped on every redeploy/restart) AND `backend/config/urls.py:35` disables `/media/` serving when `DJANGO_DEBUG=false`.
   - **Required:** Provision an S3-compatible bucket (AWS S3 or Cloudflare R2) with:
     - Public read (via CDN) for product media only.
     - **Private, non-public** prefix/bucket with short-lived pre-signed download URLs for certificate PDFs and return evidence photos.
     - Implement the S3 adapter inside `backend/apps/core/adapters/storage.py` (using `boto3`).
3. **Django Static Files (Swagger UI / DRF):**
   - Add `whitenoise` to `requirements.txt` and `MIDDLEWARE`, configure `STATICFILES_STORAGE` / `STORAGES`, and run `collectstatic --noinput` in Render's Build Command.

---

## 10. Mapping Docker Compose Services to Vercel + Render

| `infrastructure/docker-compose.yml` Service | Vercel / Render Replacement | Notes |
| --- | --- | --- |
| `postgres` (`postgres:16-alpine`) | Render Managed PostgreSQL 16 | Enable automated daily backups |
| `redis` (`redis:7-alpine`) | Render Key Value (Redis 7) | Use internal URL over private network |
| `backend` (Django + Gunicorn) | Render Web Service (`backend`) | Needs `whitenoise` + `collectstatic` + `/api/health/` health check |
| `celery_worker` | Render Background Worker (`backend`) | Same env vars as `backend`; runs `celery -A config worker` |
| `celery_beat` | Render Background Worker (`backend`) | **Strictly 1 replica**; runs `celery -A config beat` |
| `storefront` (`apps/storefront`) | Vercel Project 1 | Edge CDN + `/api/v1/[...path]` runtime proxy |
| `admin` (`apps/admin`) | Vercel Project 2 | Separate domain & project; isolated session cookie |

---

## 11. Production Security Audit

### Already Enforced (Preserve Unchanged)
- Argon2id password hashing (`PASSWORD_HASHERS`).
- Separate HttpOnly session cookies for Storefront (`omd_customer_session`) vs Admin (`omd_admin_session`), plus header/cookie isolation.
- Mandatory Admin TOTP MFA + recovery codes + idle timeout (30 min) + absolute timeout (12 h).
- `POST /api/v1/admin/auth/dev-totp/` and `manage.py dev_totp` return `404` / `CommandError` outside local dev mode.
- `manage.py seed_demo_data` refuses to run when `DJANGO_ENV=production`.
- `ImproperlyConfigured` startup guards block `DJANGO_DEBUG=true`, default/short `DJANGO_SECRET_KEY`, `USE_SQLITE=true`, `COOKIE_SECURE=false`, missing `MFA_ENCRYPTION_KEY`, default `PAYMENT_WEBHOOK_SECRET`, default `SHIPPING_WEBHOOK_SECRET`, and `PAYMENT_PROVIDER=sandbox`.
- `admin_auth_mfa` omits `session_token` from JSON when `DEMO_MODE=False`.
- HMAC-SHA256 webhook signature verification + 5-min replay protection + event idempotency.
- Append-only `InventoryMovement` ledger & `AuditLog`, IDOR protection on packing slips, PII masking with audited reveal, backend-enforced 4-role RBAC.
- Security response headers (`X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`).

### Security Gaps to Address Before Public Launch
1. **TLS Proxy & HSTS headers missing in `backend/config/settings.py`:** Add under `if IS_PRODUCTION:`:
   - `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")` (required behind Render's TLS terminator!)
   - `SECURE_SSL_REDIRECT = True`
   - `SECURE_HSTS_SECONDS = 31536000` (start lower e.g. `300` while verifying custom domains, then raise to 1 year)
   - `SECURE_HSTS_INCLUDE_SUBDOMAINS = True`, `SECURE_HSTS_PRELOAD = True`
   - `SESSION_COOKIE_SECURE = True`, `CSRF_COOKIE_SECURE = True`
2. **Enforce CSRF / Origin check** on cookie-authenticated unsafe methods (`POST`/`PUT`/`PATCH`/`DELETE`) since `CsrfViewMiddleware` is not currently enabled.
3. **Swagger / OpenAPI exposure:** `/api/docs/` and `/api/schema/` are currently public. Consider restricting them to authenticated admins or disabling them when `IS_PRODUCTION=True` unless intentionally public.
4. **Rate limiting on public auth/form endpoints:** Currently Django relies on account lockout (5 attempts) rather than IP-based DRF throttling / WAF rate limiting (enable Cloudflare / Vercel Firewall / DRF `AnonRateThrottle`).
5. **Dev-only cookie fallback check:** Double-check customer login view also omits `session_token` when `DEMO_MODE=False` (already review `backend/api/v1/views.py` during pre-deploy edits).
6. **Hardcoded placeholder email** `"operations@example.com"` in `backend/apps/catalog/tasks.py:24`.
7. **Secrets hygiene:** Confirm `apps/storefront/.env.local` and `apps/admin/.env.local` remain untracked when Git is initialized.

---

## 12. Files Needing Changes Before Deployment (Awaiting Your Approval)

**None of these have been modified yet.** Approve which items you want implemented before pushing to Git:

| # | File | Change Needed | Priority |
| --- | --- | --- | --- |
| 1 | `backend/requirements.txt` | Add `whitenoise` (and `boto3` once S3/R2 is selected) | **Required** |
| 2 | `backend/config/settings.py` | Add `whitenoise` middleware/storage, `SECURE_PROXY_SSL_HEADER`, `SECURE_SSL_REDIRECT`, HSTS settings, external Postgres `sslmode` option, `SMTP_*` / `WHATSAPP_*` / `S3_*` env bindings, and optional Swagger prod gate | **Required** |
| 3 | `backend/apps/core/adapters/storage.py` | Implement S3/R2 adapter (public + private signed URLs) for uploads & certificate PDFs | **Required** |
| 4 | `backend/apps/core/adapters/payments.py` | Implement chosen live payment gateway adapter (Razorpay / Stripe / etc.) | **Required** (prod blocks `sandbox`) |
| 5 | `backend/apps/core/adapters/notifications.py` | Implement chosen email adapter (SES / SendGrid / Postmark / SMTP) and WhatsApp BSP | **Required** |
| 6 | `backend/apps/core/adapters/shipping.py` | Implement chosen carrier/aggregator adapter | **Required** for live labels |
| 7 | `backend/apps/catalog/tasks.py` | Replace hardcoded `"operations@example.com"` with configurable recipient(s) | Recommended |
| 8 | `apps/storefront/src/app/api/v1/[...path]/route.ts` | Forward `x-forwarded-for` / `user-agent`, fail fast if `BACKEND_INTERNAL_URL` missing in prod, set `maxDuration` | Recommended |
| 9 | `apps/admin/src/app/api/v1/[...path]/route.ts` | Same as above (keep `x-admin-token` / `cookie` scoped strictly to admin) | Recommended |
| 10 | `apps/storefront/next.config.ts` & `apps/admin/next.config.ts` | Optionally add `outputFileTracingRoot` to silence multiple-lockfile warning | Optional |
| 11 | `render.yaml` (new optional Blueprint) | Declarative Render config for Web + Postgres + Redis + Worker + Beat | Optional |
| 12 | Git repository (`.git`) | Run `git init`, verify `.gitignore` excludes `.env*` & `db.sqlite3`, push to private GitHub repo | **Required** for Vercel & Render |

---

## 13. Recommended Step-by-Step Deployment Sequence (Later)

1. **Pre-deploy code changes:** Approve & apply Section 12 items (at minimum: `whitenoise`, TLS/HSTS settings, live Payment + Email + S3 adapters, and proxy IP forwarding).
2. **Initialize Git & push to a private GitHub repository:**
   - Verify `.env`, `.env.local`, `backend/db.sqlite3`, `node_modules/`, `.next/`, and `.venv/` are NOT staged.
3. **Provision Render data services (same region):**
   - Create **Render PostgreSQL 16** (copy Internal Database URL).
   - Create **Render Key Value / Redis 7** (copy Internal URL).
4. **Create Render Backend Web Service (`backend`):**
   - Connect repo, set Root Directory = `backend`, Build/Pre-Deploy/Start commands from Section 2C, Health Check = `/api/health/`.
   - Set all env vars from Section 6C (initially with placeholder Vercel URLs for `CORS_ALLOWED_ORIGINS` / `CSRF_TRUSTED_ORIGINS`).
   - Confirm `/api/health/` returns HTTP `200` and migrations ran cleanly.
5. **Create Render Background Workers (`backend`):**
   - Create **Celery Worker** service with same env vars (`celery -A config worker --loglevel=info --concurrency=2`).
   - Create **Celery Beat** service with same env vars (**strictly 1 instance**, `celery -A config beat --loglevel=info`).
6. **Deploy Vercel Project 1 (`apps/storefront`):**
   - Connect repo, Root Directory = `apps/storefront`, set `BACKEND_INTERNAL_URL`, `NEXT_PUBLIC_BRAND_NAME`, `NEXT_PUBLIC_DEMO_MODE=false`.
7. **Deploy Vercel Project 2 (`apps/admin`):**
   - Connect same repo as a **separate** Vercel project, Root Directory = `apps/admin`, set `BACKEND_INTERNAL_URL`, `NEXT_PUBLIC_DEMO_MODE=false`.
8. **Connect domains & finalize Render env vars:**
   - Attach custom domains (e.g., `shop.yourdomain.com`, `admin.yourdomain.com`, `api.yourdomain.com`).
   - Update Render `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `NEXT_PUBLIC_STOREFRONT_URL`, and `NEXT_PUBLIC_ADMIN_URL`, then redeploy Render services.
9. **Create real production Owner admin (never `seed_demo_data`):**
   - Use Render Shell to create the initial roles + Owner account with a unique 160-bit TOTP secret, enroll immediately in an authenticator app, and save recovery codes offline.
10. **Configure provider webhooks directly to Render:**
    - `https://api.<yourdomain>.com/api/v1/webhooks/payments/`
    - `https://api.<yourdomain>.com/api/v1/webhooks/shipping/`
11. **Post-deploy smoke tests:**
    - Storefront loads over HTTPS with zero console errors; browse → cart → live test checkout → webhook capture → confirmation email.
    - Admin loads on separate domain, Dev TOTP Helper is hidden, `/api/v1/admin/auth/dev-totp/` returns `404`, Owner MFA login succeeds with real authenticator app, cross-app cookie isolation holds.
    - Verify Celery Worker responds to `celery -A config inspect ping` and Beat schedules all 3 periodic jobs.
    - Confirm legal approval for policies, tax/GST rates, and real verified GOTS certificates before opening to customers.
