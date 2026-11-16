"""
AntiTinder — Notifications App
Gestione token push (FCM/APNs) e status MQTT
"""

import uuid
import logging
from django.db import models
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from django.urls import path

logger = logging.getLogger("apps")


# ─────────────────────────────────────────────────────────────────────────────
# MODELS
# ─────────────────────────────────────────────────────────────────────────────

class DeviceToken(models.Model):
    """Token push notification del dispositivo (FCM per Android, APNs per iOS)."""
    PLATFORM_CHOICES = [
        ("android", "Android (FCM)"),
        ("ios",     "iOS (APNs)"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="device_tokens"
    )
    token = models.TextField(unique=True)
    platform = models.CharField(max_length=10, choices=PLATFORM_CHOICES)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "device_tokens"

    def __str__(self):
        return f"Token({self.user}, {self.platform})"


# ─────────────────────────────────────────────────────────────────────────────
# VIEWS
# ─────────────────────────────────────────────────────────────────────────────

class RegisterDeviceTokenView(APIView):
    """
    POST /api/v1/notifications/device/register/
    Registra il token push del dispositivo.
    Body: { "token": "fcm_token...", "platform": "android" | "ios" }
    """

    def post(self, request):
        token = request.data.get("token")
        platform = request.data.get("platform")

        if not token or platform not in ["android", "ios"]:
            return Response({"error": "token e platform (android|ios) obbligatori."}, status=400)

        # Aggiorna o crea il token
        DeviceToken.objects.update_or_create(
            token=token,
            defaults={"user": request.user, "platform": platform, "is_active": True}
        )

        return Response({"message": "Token registrato."})


class MQTTStatusView(APIView):
    """
    GET /api/v1/notifications/mqtt/status/
    Verifica stato connessione MQTT e restituisce i topic da sottoscrivere.
    """

    def get(self, request):
        user = request.user
        user_id = str(user.id)

        # Topic personalizzati per questo utente
        topics = {
            "radar_signal": f"antitinder/radar/{user_id}/signal",
            "uuid_rotate": "antitinder/uuid/rotate",
        }

        # Aggiungi topic chat per ogni sessione attiva
        from apps.chat.models import ChatSession
        active_sessions = ChatSession.objects.filter(
            status="active"
        ).filter(user_a=user) | ChatSession.objects.filter(
            status="active"
        ).filter(user_b=user)

        chat_topics = {}
        for session in active_sessions:
            sid = str(session.id)
            chat_topics[f"chat_{sid}_messages"] = f"antitinder/chat/{sid}/message"
            chat_topics[f"chat_{sid}_wipe"] = f"antitinder/chat/{sid}/wipe"

        topics.update(chat_topics)

        return Response({
            "mqtt_host": settings.MQTT_HOST,
            "mqtt_port": settings.MQTT_PORT,
            "topics_to_subscribe": topics,
            "qos": settings.MQTT_QOS,
        })


# ─────────────────────────────────────────────────────────────────────────────
# URLS
# ─────────────────────────────────────────────────────────────────────────────

urlpatterns = [
    path("device/register/", RegisterDeviceTokenView.as_view(), name="register_device"),
    path("mqtt/status/",      MQTTStatusView.as_view(),           name="mqtt_status"),
]
