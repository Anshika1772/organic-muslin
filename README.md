# Mridu Sut D2C E-Commerce Platform

*Little Moments, Wrapped in Love.*

A complete, modular, production-ready global D2C e-commerce platform for **Mridu Sut** (organic muslin baby products), built strictly against `PRD_Organic_Muslin_D2C_Full.pdf` (v1.0 Draft, 83 pages).

> **Evidence & Integrity Notice (PRD Section 1 & 27):**  
> - Brand name: **Mridu Sut** — *Little Moments, Wrapped in Love.*
> - All numeric business rules marked `PROPOSED` (15-day return window, 15-min stock hold, ₹1,999 free shipping threshold, 5-attempt lockout, 30-min admin idle timeout, 5 low-stock threshold) are configurable via Admin Settings.  
> - External providers (Payments, Shipping, Email, WhatsApp, Analytics, Storage) are **TBD** and implemented via clean **adapter interfaces + clearly labelled Sandbox implementations**.  
> - **Certification Claim Gate (`FR-CAT-03` / `BR-C02`):** Product pages never display GOTS claims unless a linked certificate record is `verified` AND unexpired. Demo seed records are clearly labelled `DEMO SAMPLE RECORD`.

## Monorepo Structure

```text
organic-muslin-d2c/
  apps/
    storefront/          # Separate Next.js 15 editorial customer storefront (:3000)
    admin/               # Separate Next.js 15 custom SaaS admin dashboard (:3001)
  backend/               # Django + Django REST Framework API (:8000)
    apps/
      core/              # UUID base models, RBAC matrix, crypto, money, validators, adapters
      accounts/          # Customers, addresses, separate sessions, AdminUser, Role, MFA
      catalog/           # Categories, suppliers, certs, products, variants, bundles, reviews
      inventory/         # Batches, row-locked inventory, append-only movement ledger, alerts
      commerce/          # Countries, shipping rates, cart, coupons, quotes, orders, webhooks, refunds, returns, PDFs
      cms/               # Content pages, banners, FAQs, notifications, settings, newsletter, contact, waitlist
      audit/             # Immutable audit log, price history, privacy requests
    api/
      v1/                # Customer & public REST API (/api/v1/)
      admin_v1/          # Custom Admin REST API (/api/v1/admin/)
    tests/               # Pytest acceptance suite (UAT-01..UAT-42)
  infrastructure/
    docker-compose.yml   # PostgreSQL 16 + Redis 7 + Backend + Celery Worker + Beat + Frontends
  tests/e2e/             # Playwright end-to-end specs
  docs/
    API.md
    DEPLOYMENT.md
    PRD_ALIGNMENT.md
  .env.example
```

## Quick Start (Local Development)

### 1. Backend (Django REST Framework)

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo_data
.\.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000
```

- API Health: `http://localhost:8000/api/health/`
- OpenAPI / Swagger Docs: `http://localhost:8000/api/docs/`

### 2. Customer Storefront (Next.js — `:3000`)

```powershell
cd apps\storefront
npm run dev
```

Open `http://localhost:3000`.

### 3. Separate Custom Admin Dashboard (Next.js — `:3001`)

```powershell
cd apps\admin
npm run dev
```

Open `http://localhost:3001`.

### 4. Demo Accounts (Development Only — Blocked in Production)

> **Security Safeguards (Enforced in Code):**
> - `python manage.py seed_demo_data` **refuses to run** when `DJANGO_ENV=production`.
> - `DJANGO_ENV=production` **fails to boot** (`ImproperlyConfigured`) if `DJANGO_DEBUG=true`, `USE_SQLITE=true`, `COOKIE_SECURE=false`, `MFA_ENCRYPTION_KEY` is missing, `PAYMENT_PROVIDER=sandbox`, or default secrets remain unchanged.
> - Demo credential hints on storefront and admin login pages are **hidden unless `NEXT_PUBLIC_DEMO_MODE=true`** (set only in local `.env.local`).

**Customer Storefront:**
- `parent@example.com` / `ParentPass123!`

**Custom Admin Dashboard (Mandatory TOTP MFA):**
- **Owner:** `owner@omd.local` / `OwnerPass123!`
- **Operations:** `ops@omd.local` / `OpsPass1234!`
- **Support:** `support@omd.local` / `SupportPass123!`
- **Finance:** `finance@omd.local` / `FinancePass123!`
- **Dev TOTP Secret:** `JBSWY3DPEHPK3PXP` (80-bit dev-only secret; new admins created via API receive unique 160-bit secrets via `pyotp.random_base32()`)

### 5. Demo Coupons
- `WELCOME10` — 10% off (min ₹500)
- `FREESHIP` — Free standard shipping (min ₹999)
- `ONCEONLY` — ₹200 fixed off, 1 use per customer
- `EXPIRED20` — Expired code (for testing error states)

## Running Tests

```powershell
# Backend Pytest Suite (10 acceptance & security tests)
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_prd_suite.py

# Playwright E2E Browser Suite (uses installed Chrome; requires Django :8010, Storefront :3000, Admin :3001)
npx playwright test
# Or open HTML report:
npx playwright show-report

# Frontend Typecheck & Production Build
cd apps\storefront && npx tsc --noEmit && npm run build
cd apps\admin && npx tsc --noEmit && npm run build
```

## Infrastructure Requirements & Notes
- **Local dev without Docker/WSL:** Uses SQLite (`USE_SQLITE=true`) and eager Celery (`CELERY_TASK_ALWAYS_EAGER=true`).
- **Port note:** If another host process occupies port `8000`, run Django on `127.0.0.1:8010` and pass `BACKEND_INTERNAL_URL=http://127.0.0.1:8010` to both Next.js apps (`src/app/api/v1/[...path]/route.ts` reads it dynamically at runtime).
- **PostgreSQL 16 + Redis 7 + Celery verification:** Requires Docker Desktop / WSL 2 (or standalone PostgreSQL 16 + Redis 7). See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
