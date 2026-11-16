"""
AntiTinder — URL Routing Principale
Tutti gli endpoint REST sono prefissati con /api/v1/
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenBlacklistView,
)

# ─────────────────────────────────────────────────────────────────────────────
# API v1
# ─────────────────────────────────────────────────────────────────────────────
api_v1_patterns = [
    # ── Autenticazione JWT ──────────────────
    path("auth/token/",         TokenObtainPairView.as_view(),  name="token_obtain_pair"),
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
    path("admin/", admin.site.urls),
    path("api/v1/", include((api_v1_patterns, "api_v1"))),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
