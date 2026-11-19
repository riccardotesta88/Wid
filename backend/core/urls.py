"""
wid — URL Routing Principale
Tutti gli endpoint REST sono prefissati con /api/v1/
"""

from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework_simplejwt.views import TokenBlacklistView, TokenRefreshView

from core import admin  # noqa: F401 — applica site_header e has_permission (solo superuser)
from django.contrib import admin as django_admin
from core import views as core_views

# ─────────────────────────────────────────────────────────────────────────────
# API v1
# ─────────────────────────────────────────────────────────────────────────────
api_v1_patterns = [
    # ── Autenticazione JWT ──────────────────
    # Login con password NON esposto: l'identità passa solo da OTP (users/auth/otp/*)
    path("auth/token/refresh/", TokenRefreshView.as_view(),     name="token_refresh"),
    path("auth/token/logout/",  TokenBlacklistView.as_view(),   name="token_blacklist"),

    # ── App: Users (profili, tag, registrazione) ──
    path("users/",      include("apps.users.urls",        namespace="users")),

    # ── App: Radar (BLE, UUID, affinità) ──────────
    path("radar/",      include("apps.radar.urls",        namespace="radar")),

    # ── App: Chat (sessioni, messaggi, wipe) ───────
    path("chat/",       include("apps.chat.urls",         namespace="chat")),

    # ── App: Wallet (ricarica, saldo, transazioni) ─
    path("wallet/",     include("apps.wallet.urls",       namespace="wallet")),

    # ── App: Merchant (lead, coupon, offerte lampo) ─
    path("merchant/",   include("apps.merchant.urls",     namespace="merchant")),

    # ── App: Notifiche (push, MQTT status) ─────────
    path("notifications/", include("apps.notifications.urls", namespace="notifications")),
]

urlpatterns = [
    path("", core_views.home, name="home"),
    path(settings.ADMIN_URL_PATH, django_admin.site.urls),
    path("api/v1/", include((api_v1_patterns, "api_v1"))),

    # ── Webapp di gestione (Piano V16 §16): Django templates + HTMX ──
    # wid.app/merchant — portale merchant (OTP + sessione web)
    path("merchant/", include("apps.merchant_portal.urls", namespace="merchant_portal")),
    # ops.wid.app (D12: dominio/percorso definitivo) — back-office staff, 2FA TOTP
    path("ops/", include("apps.backoffice.urls", namespace="backoffice")),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
