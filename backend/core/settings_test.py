"""Impostazioni per i test: cache in memoria (al posto di Redis), MQTT disattivato."""
import os

os.environ.setdefault("SECRET_KEY", "test-only-key")

from .settings import *  # noqa: E402,F401,F403

DEBUG = False
SECRET_KEY = "test-only-key"
QR_HMAC_SECRET = "test-qr-secret"
MQTT_ENABLED = False
MONGO_ENABLED = False
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
SESSION_ENGINE = "django.contrib.sessions.backends.db"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
REST_FRAMEWORK = {**REST_FRAMEWORK, "DEFAULT_THROTTLE_CLASSES": [],
                  "DEFAULT_THROTTLE_RATES": {**REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]}}
CELERY_TASK_ALWAYS_EAGER = True
