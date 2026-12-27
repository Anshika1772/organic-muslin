# Deployment & Operations Guide

## Environments
- **Development:** Local SQLite fallback (`USE_SQLITE=true`) + eager Celery (`CELERY_TASK_ALWAYS_EAGER=true`) + Sandbox adapters.
- **Staging:** Docker Compose / managed cloud with PostgreSQL 16, Redis 7, Celery worker + beat, TLS, `COOKIE_SECURE=true`, test payment gateway credentials.
- **Production:** Managed PostgreSQL with daily encrypted backups (RPO 24h / RTO 4h), Redis, separate storefront & admin domains with isolated cookies, WAF/CDN, secrets manager, live approved provider credentials.

## Docker Compose (PostgreSQL + Redis + Celery + Apps)

```bash
docker compose -f infrastructure/docker-compose.yml up --build
```

## Production Checklist (Pre-Launch — PRD Section 45)
1. Replace `DJANGO_SECRET_KEY` (min 50 chars) and generate a dedicated Fernet `MFA_ENCRYPTION_KEY` (`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`).
2. Set `DJANGO_ENV=production`, `DJANGO_DEBUG=false`, `COOKIE_SECURE=true`, `USE_SQLITE=false`, `CELERY_TASK_ALWAYS_EAGER=false`, and `NEXT_PUBLIC_DEMO_MODE=false`. Startup will abort with `ImproperlyConfigured` if any critical safety check fails.
3. Replace `PAYMENT_WEBHOOK_SECRET` and `SHIPPING_WEBHOOK_SECRET` with unique environment secrets.
4. Configure live `PAYMENT_PROVIDER`, `SHIPPING_PROVIDER`, `EMAIL_PROVIDER`, `WHATSAPP_PROVIDER`, and `STORAGE_BACKEND=s3` credentials (currently TBD — see `docs/PRD_ALIGNMENT.md`).
5. Never run `seed_demo_data` in production (it is blocked in code). Create real admin accounts with individual 160-bit TOTP MFA secrets and stored recovery codes.
6. Obtain legal approval for Privacy Policy (DPDP/GDPR/UK GDPR), Terms, Returns Policy, Shipping Policy, and GST/tax rates.
7. Run PostgreSQL migrations against a real PostgreSQL 16 instance, verify Redis + Celery worker/beat execution, run quarterly backup restore drills, and test live webhooks.

## Environment Parity & Verification Commands
- **Local dev without Docker:** Runs SQLite (`USE_SQLITE=true`) + eager Celery (`CELERY_TASK_ALWAYS_EAGER=true`). This is **NOT** a substitute for staging verification on PostgreSQL 16 and Redis 7.
- **To verify PostgreSQL 16, Redis 7, Celery Worker, and Celery Beat** on a machine with Docker/WSL 2 installed:

```bash
# 1. Start full stack
docker compose -f infrastructure/docker-compose.yml up --build -d

# 2. Verify PostgreSQL connectivity & migrations
docker compose -f infrastructure/docker-compose.yml exec backend python manage.py showmigrations
docker compose -f infrastructure/docker-compose.yml exec backend python manage.py check --database default

# 3. Verify Redis ping
docker compose -f infrastructure/docker-compose.yml exec redis redis-cli ping

# 4. Verify Celery worker & Beat schedule
docker compose -f infrastructure/docker-compose.yml exec celery_worker celery -A config inspect ping
docker compose -f infrastructure/docker-compose.yml exec celery_beat celery -A config inspect scheduled

# 5. Tear down
docker compose -f infrastructure/docker-compose.yml down
```
