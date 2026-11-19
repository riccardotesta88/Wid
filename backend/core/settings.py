"""
wid — Django 5.2 Settings
Configurazione: PostgreSQL + PostGIS, Redis, MQTT, Stripe, MongoDB (post-soglia).
Costanti di dominio allineate al Piano di Sviluppo V16 (vedi blocco WID_*).
"""

import os
from pathlib import Path
from datetime import timedelta
from decouple import config

BASE_DIR = Path(__file__).resolve().parent.parent

# ─────────────────────────────────────────────────────────────────────────────
# SICUREZZA
# ─────────────────────────────────────────────────────────────────────────────
DEBUG = config("DEBUG", default=False, cast=bool)
SECRET_KEY = config("SECRET_KEY", default="")
if not SECRET_KEY:
    if not DEBUG:
        raise RuntimeError("SECRET_KEY obbligatoria quando DEBUG=False")
    SECRET_KEY = "dev-only-insecure-key"  # solo sviluppo locale
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="localhost,127.0.0.1").split(",")
# Tunnel Cloudflare (back-office "Tunnel", apps.backoffice.tunnel): dominio effimero *.trycloudflare.com
CSRF_TRUSTED_ORIGINS = config("CSRF_TRUSTED_ORIGINS", default="https://*.trycloudflare.com").split(",")

# Cookie di sessione delle webapp (merchant_portal, backoffice): Secure/HttpOnly/SameSite=Lax
SESSION_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SAMESITE = "Lax"

# Django admin: percorso non standard, solo per superuser (vedi core/admin.py)
ADMIN_URL_PATH = config("ADMIN_URL_PATH", default="staff-django-admin-7f21/")

# ─────────────────────────────────────────────────────────────────────────────
# APPLICAZIONI INSTALLATE
# ─────────────────────────────────────────────────────────────────────────────
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",  # PostGIS per geofencing
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_celery_beat",
]

LOCAL_APPS = [
    "apps.users",
    "apps.radar",
    "apps.chat",
    "apps.wallet",
    "apps.merchant",
    "apps.notifications",
    # Webapp di gestione (Piano V16 §16): HTMX, nessuna regola di business propria
    "django_htmx",
    "apps.merchant_portal",
    "apps.backoffice",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

# ─────────────────────────────────────────────────────────────────────────────
# MIDDLEWARE
# ─────────────────────────────────────────────────────────────────────────────
MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
]

ROOT_URLCONF = "core.urls"
WSGI_APPLICATION = "core.wsgi.application"

# ─────────────────────────────────────────────────────────────────────────────
# DATABASE — PostgreSQL + PostGIS
# ─────────────────────────────────────────────────────────────────────────────
DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": config("POSTGRES_DB", default="wid_db"),
        "USER": config("POSTGRES_USER", default="wid"),
        "PASSWORD": config("POSTGRES_PASSWORD", default=""),
        "HOST": config("POSTGRES_HOST", default="localhost"),
        "PORT": config("POSTGRES_PORT", default="5432"),
        "OPTIONS": {
            "connect_timeout": 10,
        },
    }
}

# ─────────────────────────────────────────────────────────────────────────────
# MONGODB — log eventi. V16: attivo solo oltre 500k eventi/giorno (MONGO_ENABLED)
# ─────────────────────────────────────────────────────────────────────────────
MONGO_ENABLED = config("MONGO_ENABLED", default=False, cast=bool)
MONGO_URI = config("MONGO_URI", default="mongodb://localhost:27017/wid_logs")
MONGO_DB_NAME = config("MONGO_DB_NAME", default="wid_logs")

# ─────────────────────────────────────────────────────────────────────────────
# REDIS — Cache, sessioni, code
# ─────────────────────────────────────────────────────────────────────────────
REDIS_URL = config("REDIS_URL", default="redis://localhost:6379/0")

CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": REDIS_URL,
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
            "CONNECTION_POOL_KWARGS": {"max_connections": 100},
            "SOCKET_CONNECT_TIMEOUT": 5,
            "SOCKET_TIMEOUT": 5,
        },
        "TIMEOUT": 300,  # 5 minuti default
    }
}

SESSION_ENGINE = "django.contrib.sessions.backends.cache"
SESSION_CACHE_ALIAS = "default"

# ─────────────────────────────────────────────────────────────────────────────
# MQTT — Eclipse Mosquitto
# ─────────────────────────────────────────────────────────────────────────────
MQTT_HOST = config("MQTT_HOST", default="localhost")
MQTT_PORT = config("MQTT_PORT", default=1883, cast=int)
MQTT_USER = config("MQTT_USER", default="wid")
MQTT_PASS = config("MQTT_PASS", default="")
MQTT_ENABLED = config("MQTT_ENABLED", default=True, cast=bool)
MQTT_KEEPALIVE = 60
MQTT_QOS = 1

# ─────────────────────────────────────────────────────────────────────────────
# Telegram — canale gratuito per l'invio dei codici OTP (M05, in attesa del
# provider SMS reale). Il numero si collega al bot condividendo il contatto.
# ─────────────────────────────────────────────────────────────────────────────
TELEGRAM_BOT_TOKEN = config("TELEGRAM_BOT_TOKEN", default="")
TELEGRAM_BOT_USERNAME = config("TELEGRAM_BOT_USERNAME", default="")
TELEGRAM_WEBHOOK_SECRET = config("TELEGRAM_WEBHOOK_SECRET", default="")

# ─────────────────────────────────────────────────────────────────────────────
# WhatsApp (Meta Cloud API) — secondo canale gratuito per l'invio dei codici
# OTP (M05): usa il template "Authentication" pre-approvato da Meta, inviabile
# a qualsiasi numero senza opt-in preventivo. Fallback dopo Telegram.
# ─────────────────────────────────────────────────────────────────────────────
WHATSAPP_ACCESS_TOKEN = config("WHATSAPP_ACCESS_TOKEN", default="")
WHATSAPP_PHONE_NUMBER_ID = config("WHATSAPP_PHONE_NUMBER_ID", default="")
WHATSAPP_OTP_TEMPLATE_NAME = config("WHATSAPP_OTP_TEMPLATE_NAME", default="otp_code")
WHATSAPP_OTP_TEMPLATE_LANG = config("WHATSAPP_OTP_TEMPLATE_LANG", default="it")
WHATSAPP_API_VERSION = config("WHATSAPP_API_VERSION", default="v21.0")

# Topic MQTT — struttura gerarchica
MQTT_TOPICS = {
    "radar_signal":   "wid/radar/{user_uuid}/signal",
    "chat_message":   "wid/chat/{session_id}/message",
    "chat_wipe":      "wid/chat/{session_id}/wipe",
    "coupon_validate":"wid/coupon/{coupon_id}/validate",
    "flash_offer":    "wid/merchant/{merchant_id}/flash",
    "uuid_rotate":    "wid/uuid/rotate",
}

# ─────────────────────────────────────────────────────────────────────────────
# STRIPE — Wallet & Pagamenti
# ─────────────────────────────────────────────────────────────────────────────
STRIPE_SECRET_KEY = config("STRIPE_SECRET_KEY", default="sk_test_placeholder")
STRIPE_WEBHOOK_SECRET = config("STRIPE_WEBHOOK_SECRET", default="whsec_placeholder")
STRIPE_PUBLISHABLE_KEY = config("STRIPE_PUBLISHABLE_KEY", default="pk_test_placeholder")

# ─────────────────────────────────────────────────────────────────────────────
# MODELLO UTENTE CUSTOM
# ─────────────────────────────────────────────────────────────────────────────
AUTH_USER_MODEL = "users.User"

# ─────────────────────────────────────────────────────────────────────────────
# DJANGO REST FRAMEWORK
# ─────────────────────────────────────────────────────────────────────────────
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_RENDERER_CLASSES": (
        "rest_framework.renderers.JSONRenderer",
    ),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.AnonRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "user": "1000/hour",
        "anon": "100/hour",
        "otp_request": "5/hour",   # per IP — anti abuso SMS
        "otp_verify": "20/hour",
        "social_login": "20/hour",  # ADR-0011
        "radar_tap": "10/min",     # V16: max 10 tap/min
    },
}

# ─────────────────────────────────────────────────────────────────────────────
# JWT — Token Configuration
# ─────────────────────────────────────────────────────────────────────────────
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=30),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "ALGORITHM": "HS256",
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# ─────────────────────────────────────────────────────────────────────────────
# CORS
# ─────────────────────────────────────────────────────────────────────────────
CORS_ALLOW_ALL_ORIGINS = DEBUG
CORS_ALLOWED_ORIGINS = config(
    "CORS_ALLOWED_ORIGINS",
    default="http://localhost:3000,http://localhost:8000"
).split(",")

# ─────────────────────────────────────────────────────────────────────────────
# CELERY — Task asincroni (rotazione UUID, notifiche push)
# ─────────────────────────────────────────────────────────────────────────────
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "Europe/Rome"
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"

# ─────────────────────────────────────────────────────────────────────────────
# COSTANTI DI DOMINIO — Piano V16 / ADR-0001 (modificare solo con nuova ADR)
# ─────────────────────────────────────────────────────────────────────────────
# Radar
BLE_UUID_ROTATION_MINUTES = 15          # UUID rotante, solo Redis (TTL)
BLE_AFFINITY_THRESHOLD = 0.60           # Jaccard PURO (pesi solo per UI)
BLE_RADAR_RANGE_METERS = 30             # raggio BLE standard
BLE_RADAR_RANGE_MONITORED_METERS = 15   # reputazione 50–79
BLE_TAP_TIMEOUT_SECONDS = 60            # timeout tap bolla, nessun feedback rifiuto
GPS_WAKEUP_RADIUS_METERS = 100          # Passiva iOS
GPS_REDIS_TTL_SECONDS = 600             # GPS mai su PostgreSQL
RADAR_MAX_TAPS_SAME_TAG_24H = 3

# Tag
TAGS_MIN_PER_USER = 3
TAGS_MAX_PER_USER = 8

# Chat / score / sblocco progressivo
CHAT_TEXT_MAX_CHARS = 160
CHAT_TEXT_MIN_VALID_CHARS = 10
CHAT_AUDIO_MAX_SECONDS = 20
CHAT_AUDIO_MIN_VALID_SECONDS = 3
SCORE_WEIGHT_BLE_MINUTE = 1
SCORE_WEIGHT_TEXT = 2
SCORE_WEIGHT_AUDIO = 3
UNLOCK_LAYER_THRESHOLDS = {1: 0, 2: 20, 3: 60, 4: 60}   # L4 = 60 + consenso reciproco
LAYER4_CONSENT_WINDOW_HOURS = 24
SESSION_ROLLING_TIMEOUT_HOURS = 24
SESSION_REOPEN_WINDOW_HOURS = 48
ARCHIVE_RETENTION_DAYS = 7
ENCOUNTER_METADATA_RETENTION_DAYS = 90

# Reputazione (Minority Report)
REPUTATION_START = 100
REPUTATION_DELTAS = {"report": -5, "block": -2, "rate_limit": -3, "clean_week": 1, "achievement": 2}
REPUTATION_MONITORED_BELOW = 80
REPUTATION_SUSPENDED_BELOW = 50
REPUTATION_MANUAL_REVIEW_BELOW = 20
REPORTS_AUTO_SUSPEND_COUNT = 3          # segnalazioni indipendenti in 24h

# Merchant / wallet
MERCHANT_TIERS = {
    "bronze": {"fee": 0, "commission": "0.18", "post_match_commission": "0.15", "geofence_m": 50,
               "flash_per_day": 1, "cpc_tags": 0, "wallet_min": 100},
    "silver": {"fee": 49, "commission": "0.15", "post_match_commission": "0.12", "geofence_m": 100,
               "flash_per_day": 5, "cpc_tags": 2, "wallet_min": 100},
    "gold":   {"fee": 89, "commission": "0.12", "post_match_commission": "0.09", "geofence_m": 200,
               "flash_per_day": None, "cpc_tags": 5, "wallet_min": 200},
}
WALLET_LOW_BALANCE_ALERT_EUR = 15       # alert; a €0 locale nascosto e coupon sospesi
COUPON_COOLDOWN_DAYS = 7                # 1 coupon per utente per merchant ogni 7 gg
COUPON_QR_EXPIRY_MINUTES = 60           # coupon standard/flash
POST_MATCH_QR_TTL_HOURS = 48
FLASH_OFFER_MAX_DURATION_MINUTES = 120
QR_HMAC_SECRET = config("QR_HMAC_SECRET", default=SECRET_KEY)

# OTP
OTP_TTL_MINUTES = 5
OTP_MAX_ATTEMPTS = 5
MIN_AGE_YEARS = 18

# Social login (ADR-0011) — verifica server-side del token, mai fiducia nel client
GOOGLE_OAUTH_CLIENT_ID = config("GOOGLE_OAUTH_CLIENT_ID", default="")
APPLE_CLIENT_ID = config("APPLE_CLIENT_ID", default="")  # Services ID Apple
FACEBOOK_APP_ID = config("FACEBOOK_APP_ID", default="")
FACEBOOK_APP_SECRET = config("FACEBOOK_APP_SECRET", default="")

# ─────────────────────────────────────────────────────────────────────────────
# TEMPLATES, STATIC, MEDIA
# ─────────────────────────────────────────────────────────────────────────────
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]  # CSS/JS condivisi delle webapp (merchant_portal, backoffice, sito)
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# ─────────────────────────────────────────────────────────────────────────────
# INTERNAZIONALIZZAZIONE
# ─────────────────────────────────────────────────────────────────────────────
LANGUAGE_CODE = "it-it"
TIME_ZONE = "Europe/Rome"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ─────────────────────────────────────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────────────────────────────────────
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{levelname}] {asctime} {module} — {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        "django": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "apps": {"handlers": ["console"], "level": config("APP_LOG_LEVEL", default="INFO"), "propagate": False},
        "mqtt": {"handlers": ["console"], "level": config("APP_LOG_LEVEL", default="INFO"), "propagate": False},
    },
}
