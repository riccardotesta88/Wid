import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")

app = Celery("antitinder")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

# ── Schedule beat periodici ──────────────────────────────────────────────────
from celery.schedules import crontab

app.conf.beat_schedule = {
    # Rotazione UUID ogni 15 minuti
    "rotate-uuids": {
        "task": "rotate_all_uuids",
        "schedule": 15 * 60,  # 900 secondi
    },
    # Cleanup sessioni radar scadute ogni 5 minuti
    "cleanup-radar-sessions": {
        "task": "cleanup_expired_radar_sessions",
        "schedule": 5 * 60,
    },
    # Cleanup coupon scaduti ogni ora
    "cleanup-coupons": {
        "task": "cleanup_expired_coupons",
        "schedule": 60 * 60,
    },
    # Cleanup offerte lampo ogni 10 minuti
    "cleanup-flash-offers": {
        "task": "cleanup_expired_flash_offers",
        "schedule": 10 * 60,
    },
    # Alert wallet bassi ogni 30 minuti
    "wallet-alerts": {
        "task": "send_low_wallet_alerts",
        "schedule": 30 * 60,
    },
}
