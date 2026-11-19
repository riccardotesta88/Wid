"""
wid — Notifications App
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


class TelegramLink(models.Model):
    """Collega un numero di telefono alla chat Telegram per l'invio gratuito degli OTP (M05)."""

    phone_number = models.CharField(max_length=20, primary_key=True)
    chat_id = models.BigIntegerField(unique=True)
    linked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "telegram_links"

    def __str__(self):
        return f"TelegramLink(***{self.phone_number[-3:]})"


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
            "radar_signal": f"wid/radar/{user_id}/signal",
            "uuid_rotate": "wid/uuid/rotate",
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
            chat_topics[f"chat_{sid}_messages"] = f"wid/chat/{sid}/message"
            chat_topics[f"chat_{sid}_wipe"] = f"wid/chat/{sid}/wipe"

        topics.update(chat_topics)

        return Response({
            "mqtt_host": settings.MQTT_HOST,
            "mqtt_port": settings.MQTT_PORT,
            "topics_to_subscribe": topics,
            "qos": settings.MQTT_QOS,
        })


class TelegramWebhookView(APIView):
    """
    POST /api/v1/notifications/telegram/webhook/<secret>/
    Riceve gli update del bot Telegram (canale OTP gratuito, M05). Il <secret>
    nel path sostituisce la verifica header, assente nel webhook Telegram base.
    """
    authentication_classes = []
    permission_classes = []

    def post(self, request, secret: str):
        import hmac

        if not settings.TELEGRAM_BOT_TOKEN or not hmac.compare_digest(secret, settings.TELEGRAM_WEBHOOK_SECRET):
            return Response(status=404)

        from apps.users.services import normalize_phone

        message = request.data.get("message") or {}
        chat = message.get("chat") or {}
        chat_id = chat.get("id")
        contact = message.get("contact")
        text = message.get("text", "")

        if contact and chat_id:
            phone = normalize_phone(contact.get("phone_number", ""))
            if phone:
                TelegramLink.objects.update_or_create(phone_number=phone, defaults={"chat_id": chat_id})
                _telegram_send_raw(chat_id, "Numero collegato. Da qui in poi riceverai qui i codici di accesso a wid.")
        elif text.startswith("/start") and chat_id:
            _telegram_send_raw(
                chat_id,
                "Benvenuto su wid. Condividi il tuo numero per ricevere qui i codici di accesso.",
                request_contact=True,
            )
        return Response({"ok": True})


def _telegram_send_raw(chat_id, text: str, request_contact: bool = False) -> bool:
    """Chiamata diretta all'API Bot Telegram (gratuita), senza dipendenze extra."""
    import json
    import urllib.request

    if not settings.TELEGRAM_BOT_TOKEN:
        return False
    payload = {"chat_id": chat_id, "text": text}
    if request_contact:
        payload["reply_markup"] = json.dumps({
            "keyboard": [[{"text": "Condividi numero", "request_contact": True}]],
            "resize_keyboard": True, "one_time_keyboard": True,
        })
    url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status == 200
    except Exception:
        logger.exception("Invio Telegram fallito")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# URLS
# ─────────────────────────────────────────────────────────────────────────────

urlpatterns = [
    path("device/register/", RegisterDeviceTokenView.as_view(), name="register_device"),
    path("mqtt/status/",      MQTTStatusView.as_view(),           name="mqtt_status"),
]
