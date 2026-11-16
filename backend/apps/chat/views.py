"""
AntiTinder — Chat Views
Gestione sessione chat, relay messaggi MQTT, Wipe, Progressive Unblur
"""

import logging
from django.utils import timezone
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from .models import ChatSession
from core.mqtt_client import send_chat_message, send_wipe_signal

logger = logging.getLogger("apps")


class ChatSessionDetailView(APIView):
    """
    GET /api/v1/chat/session/{session_id}/
    Stato della sessione chat, livelli di blur, metadati.
    """

    def get(self, request, session_id):
        user = request.user
        try:
            session = ChatSession.objects.select_related(
                "user_a__profile", "user_b__profile"
            ).get(id=session_id, status="active")
        except ChatSession.DoesNotExist:
            return Response({"error": "Sessione non trovata o non attiva."},
                            status=status.HTTP_404_NOT_FOUND)

        if user not in [session.user_a, session.user_b]:
            return Response({"error": "Non autorizzato."}, status=status.HTTP_403_FORBIDDEN)

        # Determina blur per l'utente corrente
        is_a = user == session.user_a
        my_blur = session.blur_level_a if is_a else session.blur_level_b
        other_profile = session.user_b.profile if is_a else session.user_a.profile

        return Response({
            "session_id": str(session.id),
            "status": session.status,
            "blur_level": my_blur,
            "other_user": {
                "display_name": other_profile.display_name if my_blur < 50 else "???",
                "age": other_profile.age if my_blur < 50 else None,
                "bio": other_profile.bio if my_blur == 0 else None,
                "photo_available": my_blur < 100,
            },
            "chars_sent": session.chars_sent_a if is_a else session.chars_sent_b,
            "ble_copresence_minutes": (
                session.ble_copresence_minutes_a if is_a
                else session.ble_copresence_minutes_b
            ),
            "created_at": session.created_at.isoformat(),
        })


class SendMessageView(APIView):
    """
    POST /api/v1/chat/session/{session_id}/send/
    Invia un messaggio via MQTT. Il contenuto NON è salvato sul DB.
    Il DB aggiorna solo il contatore di caratteri per l'unblur.

    Body: { "content": "testo del messaggio" }
    """

    def post(self, request, session_id):
        user = request.user
        content = request.data.get("content", "").strip()

        if not content:
            return Response({"error": "Messaggio vuoto."}, status=status.HTTP_400_BAD_REQUEST)

        if len(content) > 1000:
            return Response({"error": "Messaggio troppo lungo (max 1000 caratteri)."},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            session = ChatSession.objects.get(id=session_id, status="active")
        except ChatSession.DoesNotExist:
            return Response({"error": "Sessione non trovata o non attiva."},
                            status=status.HTTP_404_NOT_FOUND)

        if user not in [session.user_a, session.user_b]:
            return Response({"error": "Non autorizzato."}, status=status.HTTP_403_FORBIDDEN)

        # Aggiorna contatore caratteri per progressive unblur
        char_count = len(content)
        is_a = user == session.user_a

        if is_a:
            session.chars_sent_a += char_count
        else:
            session.chars_sent_b += char_count
        session.save(update_fields=[
            "chars_sent_a" if is_a else "chars_sent_b"
        ])

        # Ricalcola blur levels
        old_blur = session.blur_level_a if is_a else session.blur_level_b
        session.update_blur_levels()
        new_blur = session.blur_level_a if is_a else session.blur_level_b

        # Pubblica su MQTT (stateless — non salvato)
        mqtt_payload = {
            "event": "message",
            "sender_id": str(user.id),
            "content": content,
            "timestamp": timezone.now().isoformat(),
        }
        send_chat_message(str(session_id), mqtt_payload)

        response_data = {"status": "sent", "timestamp": timezone.now().isoformat()}

        # Notifica sblocco se il blur è cambiato
        if new_blur < old_blur:
            response_data["blur_update"] = {
                "old_blur": old_blur,
                "new_blur": new_blur,
                "unlocked": new_blur == 0,
            }

        return Response(response_data)


class BLECopresenceUpdateView(APIView):
    """
    POST /api/v1/chat/session/{session_id}/ble-update/
    Il client segnala che è ancora nella stessa cella BLE dell'altro utente.
    Aggiorna il contatore co-presenza per l'unblur.

    Body: { "minutes": 10.0 }
    """

    def post(self, request, session_id):
        user = request.user
        minutes = float(request.data.get("minutes", 0))

        if minutes <= 0 or minutes > 60:
            return Response({"error": "Valore minuti non valido (0-60)."},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            session = ChatSession.objects.get(id=session_id, status="active")
        except ChatSession.DoesNotExist:
            return Response({"error": "Sessione non trovata."}, status=status.HTTP_404_NOT_FOUND)

        if user not in [session.user_a, session.user_b]:
            return Response({"error": "Non autorizzato."}, status=status.HTTP_403_FORBIDDEN)

        is_a = user == session.user_a
        if is_a:
            session.ble_copresence_minutes_a += minutes
        else:
            session.ble_copresence_minutes_b += minutes
        session.save()

        session.update_blur_levels()

        return Response({
            "status": "updated",
            "ble_copresence_minutes": (
                session.ble_copresence_minutes_a if is_a
                else session.ble_copresence_minutes_b
            ),
            "new_blur_level": session.blur_level_a if is_a else session.blur_level_b,
        })


class WipeSessionView(APIView):
    """
    DELETE /api/v1/chat/session/{session_id}/wipe/
    Comando "Cancella Tutto" — elimina la sessione su entrambi i device via MQTT.
    Il server NON conserva log del contenuto.
    """

    def delete(self, request, session_id):
        user = request.user

        try:
            session = ChatSession.objects.get(id=session_id, status="active")
        except ChatSession.DoesNotExist:
            return Response({"error": "Sessione non trovata."}, status=status.HTTP_404_NOT_FOUND)

        if user not in [session.user_a, session.user_b]:
            return Response({"error": "Non autorizzato."}, status=status.HTTP_403_FORBIDDEN)

        # 1. Invia kill-signal MQTT a entrambi i device
        wipe_sent = send_wipe_signal(str(session_id), str(user.id))

        # 2. Aggiorna stato nel DB (solo metadata, no contenuto)
        session.status = "wiped"
        session.wipe_initiator = user
        session.wiped_at = timezone.now()
        # Reset contatori (nessuna traccia)
        session.chars_sent_a = 0
        session.chars_sent_b = 0
        session.ble_copresence_minutes_a = 0.0
        session.ble_copresence_minutes_b = 0.0
        session.save()

        # 3. Aggiorna contatore wipe sul profilo
        user.profile.wipe_count += 1
        user.profile.save(update_fields=["wipe_count"])

        logger.info(
            f"WIPE eseguito: sessione {session_id} da utente {user.id}. "
            f"MQTT kill-signal inviato: {wipe_sent}"
        )

        return Response({
            "status": "wiped",
            "message": "Sessione eliminata su entrambi i dispositivi.",
            "mqtt_signal_sent": wipe_sent,
        })


class ActiveSessionsView(APIView):
    """
    GET /api/v1/chat/sessions/
    Lista delle sessioni chat attive dell'utente.
    """

    def get(self, request):
        user = request.user
        sessions = ChatSession.objects.filter(
            status="active"
        ).filter(
            user_a=user
        ) | ChatSession.objects.filter(
            status="active"
        ).filter(
            user_b=user
        )

        data = []
        for s in sessions.order_by("-created_at"):
            is_a = user == s.user_a
            blur = s.blur_level_a if is_a else s.blur_level_b
            other = s.user_b if is_a else s.user_a
            data.append({
                "session_id": str(s.id),
                "blur_level": blur,
                "other_display_name": other.profile.display_name if blur < 50 else "???",
                "created_at": s.created_at.isoformat(),
            })

        return Response({"sessions": data, "count": len(data)})
