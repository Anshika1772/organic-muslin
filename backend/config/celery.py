import os
import ssl
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("organic_muslin_d2c")
app.config_from_object("django.conf:settings", namespace="CELERY")


def apply_redis_tls_settings(celery_app: Celery) -> None:
    """Enable strict certificate verification when Celery connects over rediss:// TLS."""
    ssl_opts = {"ssl_cert_reqs": ssl.CERT_REQUIRED}
    broker = str(celery_app.conf.broker_url or "")
    backend = str(celery_app.conf.result_backend or "")
    if broker.startswith("rediss://") and not celery_app.conf.broker_use_ssl:
        celery_app.conf.broker_use_ssl = ssl_opts
    if backend.startswith("rediss://") and not celery_app.conf.redis_backend_use_ssl:
        celery_app.conf.redis_backend_use_ssl = ssl_opts


apply_redis_tls_settings(app)
app.autodiscover_tasks()

# Periodic background tasks (PRD Sections 8, 12, 31.2, 34.6)
app.conf.beat_schedule = {
    "release-expired-stock-reservations": {
        "task": "apps.inventory.tasks.release_expired_reservations",
        "schedule": crontab(minute="*/5"),
    },
    "check-expiring-certifications": {
        "task": "apps.catalog.tasks.check_expiring_certifications",
        "schedule": crontab(hour=2, minute=0),
    },
    "deactivate-expired-coupons": {
        "task": "apps.commerce.tasks.deactivate_expired_coupons",
        "schedule": crontab(minute="*/15"),
    },
}
