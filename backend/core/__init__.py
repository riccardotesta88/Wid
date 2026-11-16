# Espone l'app Celery al modulo Django per autodiscover dei task
from .celery import app as celery_app

__all__ = ("celery_app",)
