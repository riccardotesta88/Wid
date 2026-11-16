"""
wid — Chat Views: stato connessione, eventi score, Layer 4, chiusura, wipe, storico.

Contenuti: testo max 160 caratteri, audio max 20 s. Il server non salva mai i contenuti.
"""
import logging

from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.mqtt_client import send_chat_message

from . import services
from .models import ChatSession, EncounterHistory

logger = logging.getLogger("apps")

NOT_FOUND = Response({"error": "Sessione non trovata o non attiva."}, status=status.HTTP_404_NOT_FOUND)


def _other_user_view(session: ChatSession, user, request) -> dict:
    """Ciò che l'utente vede dell'altro, in base al layer raggiunto."""
    other = session.other(user).profile
    level = session.unlock_level
    data = {"nickname": other.nickname, "unlock_level": level, "blur_sigma": session.blur_sigma}
    if level >= 2:
        data["bio"] = other.bio
    if level >= 3:
        data["age"] = other.age
    # TODO(M11): servire varianti già sfocate lato server (oggi la sfocatura è applicata dal client)
    if other.photo and level >= 2:
        data["photo_url"] = request.build_absolute_uri(other.photo.url)
    return data


def _session_payload(session: ChatSession, user, request) -> dict:
    is_a = session.is_a(user)
    return {
        "session_id": str(session.id),
        "status": session.status,
        "connection_score": session.connection_score,
        "unlock_level": session.unlock_level,
        "blur_sigma": session.blur_sigma,
        "proximity_minutes": session.proximity_minutes,
        "layer4_consent_given": bool(session.layer4_consent_a_at if is_a else session.layer4_consent_b_at),
        "both_have_written": session.both_have_written,
        "expires_at": session.expires_at.isoformat(),
        "other_user": _other_user_view(session, user, request),
        "limits": {"text_max_chars": settings.CHAT_TEXT_MAX_CHARS, "audio_max_seconds": settings.CHAT_AUDIO_MAX_SECONDS},
    }


class ChatSessionDetailView(APIView):
    """GET /api/v1/chat/session/{id}/"""

    def get(self, request, session_id):
        session = ChatSession.objects.select_related("user_a__profile", "user_b__profile").filter(
            id=session_id, status="active"
        ).first()
        if not session or not session.involves(request.user):
            return NOT_FOUND
        return Response(_session_payload(session, request.user, request))


class SendMessageView(APIView):
    """
    POST /api/v1/chat/session/{id}/send/  Body: {"content": "..."}
    Relay TRANSITORIO via server (il contenuto passa dal backend senza essere salvato).
    Da sostituire con E2EE client→client (M10): l'app userà /event/.
    """

    def post(self, request, session_id):
        content = (request.data.get("content") or "").strip()
        if not content:
            return Response({"error": "Messaggio vuoto."}, status=400)
        if len(content) > settings.CHAT_TEXT_MAX_CHARS:
            return Response({"error": f"Max {settings.CHAT_TEXT_MAX_CHARS} caratteri."}, status=400)
        result = services.record_text(session_id, request.user, content)
        if result is None:
            return NOT_FOUND
        send_chat_message(str(session_id), {
            "event": "message",
            "sender_id": str(request.user.id),
            "content": content,
            "timestamp": timezone.now().isoformat(),
        })
        return Response({"status": "sent", **result})


class MessageEventView(APIView):
    """
    POST /api/v1/chat/session/{id}/event/
    Per client E2EE: il server riceve solo metadati, mai il contenuto.
    Body: {"type": "text", "length": 42} oppure {"type": "audio", "seconds": 7.5}
    """

    def post(self, request, session_id):
        kind = request.data.get("type")
        try:
            if kind == "text":
                length = int(request.data.get("length", 0))
                if not 0 < length <= settings.CHAT_TEXT_MAX_CHARS:
                    return Response({"error": "Lunghezza non valida."}, status=400)
                result = services.record_text(session_id, request.user, "x" * length)
            elif kind == "audio":
                seconds = float(request.data.get("seconds", 0))
                if not 0 < seconds <= settings.CHAT_AUDIO_MAX_SECONDS:
                    return Response({"error": f"Audio max {settings.CHAT_AUDIO_MAX_SECONDS} s."}, status=400)
                result = services.record_audio(session_id, request.user, seconds)
            else:
                return Response({"error": "type deve essere text o audio."}, status=400)
        except (TypeError, ValueError):
            return Response({"error": "Valore non valido."}, status=400)
        if result is None:
            return NOT_FOUND
        return Response(result)


class BLECopresenceUpdateView(APIView):
    """POST /api/v1/chat/session/{id}/ble-update/  Body: {"minutes": 5}"""

    def post(self, request, session_id):
        try:
            minutes = float(request.data.get("minutes", 0))
        except (TypeError, ValueError):
            minutes = 0
        if not 0 < minutes <= 60:
            return Response({"error": "Valore minuti non valido (0–60)."}, status=400)
        result = services.record_proximity(session_id, request.user, minutes)
        if result is None:
            return NOT_FOUND
        return Response(result)


class Layer4ConsentView(APIView):
    """POST /api/v1/chat/session/{id}/layer4-consent/ — consenso esplicito, finestra 24h, nessun sollecito."""

    def post(self, request, session_id):
        result = services.give_layer4_consent(session_id, request.user)
        if result is None:
            return NOT_FOUND
        return Response(result)


class CloseSessionView(APIView):
    """POST /api/v1/chat/session/{id}/close/ — archivio cifrato sui device per 7 giorni."""

    def post(self, request, session_id):
        if not services.close_session(session_id, request.user):
            return NOT_FOUND
        return Response({"status": "archived", "message": "Connessione chiusa. I messaggi saranno eliminati in 7 giorni."})


class WipeSessionView(APIView):
    """DELETE /api/v1/chat/session/{id}/wipe/ — irreversibile, su entrambi i device."""

    def delete(self, request, session_id):
        if not services.wipe_session(session_id, request.user):
            return NOT_FOUND
        return Response({"status": "wiped", "message": "Fatto. Come se non fosse mai successo."})


class ActiveSessionsView(APIView):
    """GET /api/v1/chat/sessions/"""

    def get(self, request):
        user = request.user
        sessions = (
            ChatSession.objects.filter(Q(user_a=user) | Q(user_b=user), status="active")
            .select_related("user_a__profile", "user_b__profile")
            .order_by("-last_interaction_at")
        )
        data = [
            {
                "session_id": str(s.id),
                "unlock_level": s.unlock_level,
                "blur_sigma": s.blur_sigma,
                "other_nickname": s.other(user).profile.nickname,
                "last_interaction_at": s.last_interaction_at.isoformat(),
                "expires_at": s.expires_at.isoformat(),
            }
            for s in sessions
        ]
        return Response({"sessions": data, "count": len(data)})


class EncounterHistoryView(APIView):
    """GET /api/v1/chat/encounters/ — "I tuoi incontri. Ogni segnale che hai toccato." """

    def get(self, request):
        from apps.radar.affinity import get_top_shared_tags

        items = EncounterHistory.objects.filter(user=request.user, is_visible=True)
        data = [
            {
                "id": str(e.id),
                "nickname": e.other_user_nickname,
                "matched_at": e.matched_at.isoformat(),
                "location_area": e.location_area,
                "shared_tags": get_top_shared_tags(e.shared_tag_ids),
                "unlock_level_reached": e.unlock_level_reached,
                "went_out_together": e.has_post_match_coupon,
            }
            for e in items
        ]
        return Response({"encounters": data, "count": len(data)})
