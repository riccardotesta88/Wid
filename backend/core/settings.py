"""
AntiTinder — Django 5 Settings
Configurazione completa: PostgreSQL + PostGIS, MongoDB, Redis, MQTT, Stripe
"""

import os
from pathlib import Path
from datetime import timedelta
from decouple import config

BASE_DIR = Path(__file__).resolve().parent.parent

# ─────────────────────────────────────────────────────────────────────────────
# SICUREZZA
# ─────────────────────────────────────────────────────────────────────────────
SECRET_KEY = config("SECRET_KEY", default="dev-secret-key-CHANGE-IN-PROD")
DEBUG = config("DEBUG", default=False, cast=bool)
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="*").split(",")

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
]

ROOT_URLCONF = "core.urls"
WSGI_APPLICATION = "core.wsgi.application"

# ─────────────────────────────────────────────────────────────────────────────
# DATABASE — PostgreSQL + PostGIS
# ─────────────────────────────────────────────────────────────────────────────
DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": config("POSTGRES_DB", default="antitinder_db"),
        "USER": config("POSTGRES_USER", default="antitinder_user"),
        "PASSWORD": config("POSTGRES_PASSWORD", default="antitinder_pass"),
        "HOST": config("POSTGRES_HOST", default="localhost"),
        "PORT": config("POSTGRES_PORT", default="5432"),
        "OPTIONS": {
            "connect_timeout": 10,
        },
    }
}

# ─────────────────────────────────────────────────────────────────────────────
# MONGODB — Motor (async) per log radar e metadati dinamici
# ─────────────────────────────────────────────────────────────────────────────
MONGO_URI = config(
    "MONGO_URI",
    default="mongodb://antitinder_user:antitinder_pass@localhost:27017/antitinder_logs"
)
MONGO_DB_NAME = config("MONGO_DB_NAME", default="antitinder_logs")

# ─────────────────────────────────────────────────────────────────────────────
# REDIS — Cache, sessioni, code
# ─────────────────────────────────────────────────────────────────────────────
REDIS_URL = config("REDIS_URL", default="redis://:antitinder_redis_pass@localhost:6379/0")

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
MQTT_USER = config("MQTT_USER", default="antitinder")
MQTT_PASS = config("MQTT_PASS", default="mqtt_pass")
MQTT_KEEPALIVE = 60
MQTT_QOS = 1

# Topic MQTT — struttura gerarchica
MQTT_TOPICS = {
    "radar_signal":   "antitinder/radar/{user_uuid}/signal",
    "chat_message":   "antitinder/chat/{session_id}/message",
    "chat_wipe":      "antitinder/chat/{session_id}/wipe",
    "coupon_validate":"antitinder/coupon/{coupon_id}/validate",
    "flash_offer":    "antitinder/merchant/{merchant_id}/flash",
    "uuid_rotate":    "antitinder/uuid/rotate",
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
    ],
    "DEFAULT_THROTTLE_RATES": {
        "user": "1000/hour",
        "anon": "100/hour",
    },
}

# ─────────────────────────────────────────────────────────────────────────────
# JWT — Token Configuration
# ─────────────────────────────────────────────────────────────────────────────
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=1),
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
# BUSINESS LOGIC CONSTANTS
# ─────────────────────────────────────────────────────────────────────────────
# Radar
BLE_UUID_ROTATION_MINUTES = 15          # UUID rigenerato ogni 15 min
BLE_AFFINITY_THRESHOLD = 0.60           # 60% soglia minima affinità
BLE_RADAR_RANGE_METERS = 30             # raggio radar BLE
BLE_TAP_TIMEOUT_SECONDS = 30            # timeout risposta tap

# Chat / Unblur
UNBLUR_CHARS_PER_STEP = 500             # caratteri per ridurre sfocatura
UNBLUR_TIME_STEP_MINUTES = 10           # minuti co-presenza BLE
UNBLUR_INITIAL_GAUSSIAN = 100           # sfocatura iniziale 100%

# Wallet Merchant
WALLET_MIN_DEPOSIT_EUR = 100            # deposito minimo €100
WALLET_BLOCK_THRESHOLD_EUR = 15         # blocco sotto €15
PLATFORM_COMMISSION_RATE = 0.15         # commissione 15%

# Coupon
COUPON_QR_EXPIRY_MINUTES = 60           # QR valido 60 minuti
FLASH_OFFER_MAX_DURATION_MINUTES = 120  # offerta lampo max 2 ore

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
        "apps": {"handlers": ["console"], "level": "DEBUG", "propagate": False},
        "mqtt": {"handlers": ["console"], "level": "DEBUG", "propagate": False},
    },
}
