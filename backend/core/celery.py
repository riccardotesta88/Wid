import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")

app = Celery("wid")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
app.autodiscover_tasks(["core"])  # core.tasks non è una app installata

# ── Schedule beat periodici ──────────────────────────────────────────────────
from celery.schedules import crontab

app.conf.beat_schedule = {
    "cleanup-radar-sessions": {"task": "cleanup_expired_radar_sessions", "schedule": 60},
    "expire-chat-sessions": {"task": "expire_inactive_chat_sessions", "schedule": 15 * 60},
    "purge-archives": {"task": "purge_expired_archives", "schedule": 60 * 60},
    "cleanup-coupons": {"task": "cleanup_expired_coupons", "schedule": 15 * 60},
    "cleanup-flash-offers": {"task": "cleanup_expired_flash_offers", "schedule": 10 * 60},
    "wallet-alerts": {"task": "send_low_wallet_alerts", "schedule": 60 * 60},
    "reputation-clean-week": {"task": "reputation_clean_week", "schedule": crontab(hour=4, minute=10, day_of_week=1)},
    # TODO(M07): "gps-wake-scan" ogni 5 min (push silenziosa Modalità Passiva iOS)
}
