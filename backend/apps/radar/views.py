"""
AntiTinder — Radar Views
Handshake BLE, rotazione UUID, calcolo affinità, tap sui tag
"""

import logging
import uuid
from datetime import timedelta
from django.utils import timezone
from django.conf import settings
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import RadarSession, RotatingUUID
from .affinity import calculate_affinity, get_top_shared_tags
from apps.users.models import Profile
from core.mqtt_client import send_radar_signal
from core.mongodb import log_radar_event, register_rotating_uuid

logger = logging.getLogger("apps")


class UUIDRotateView(APIView):
    """
    POST /api/v1/radar/uuid/rotate/
    Il client richiede un nuovo UUID rotante (ogni 15 min).
    Previene il tracking passivo.
    """

    def post(self, request):
        user = request.user
        new_uuid = str(uuid.uuid4())
        expires_at = timezone.now() + timedelta(
            minutes=settings.BLE_UUID_ROTATION_MINUTES
        )

        # Disattiva il vecchio UUID PostgreSQL
        RotatingUUID.objects.filter(user=user, is_active=True).update(is_active=False)

        # Crea il nuovo
        rotating = RotatingUUID.objects.create(
            user=user,
            rotating_uuid=new_uuid,
            is_active=True,
            expires_at=expires_at,
        )

        # Aggiorna il profilo
        profile = user.profile
        profile.current_rotating_uuid = new_uuid
        profile.uuid_expires_at = expires_at
        profile.save(update_fields=["current_rotating_uuid", "uuid_expires_at"])

        return Response({
            "rotating_uuid": new_uuid,
            "expires_at": expires_at.isoformat(),
            "rotation_interval_minutes": settings.BLE_UUID_ROTATION_MINUTES,
        })


class HandshakeView(APIView):
    """
    POST /api/v1/radar/handshake/
    Il client invia gli UUID rilevati via BLE.
    Il server calcola l'affinità e crea una RadarSession se supera la soglia.

    Body: {
        "my_uuid": "...",
        "detected_uuids": ["uuid1", "uuid2", ...],
        "rssi_map": {"uuid1": -65, "uuid2": -72}  // RSSI in dBm
    }
    """

    def post(self, request):
        user = request.user
        my_uuid = request.data.get("my_uuid")
        detected_uuids = request.data.get("detected_uuids", [])
        rssi_map = request.data.get("rssi_map", {})

        if not my_uuid or not detected_uuids:
            return Response(
                {"error": "my_uuid e detected_uuids sono obbligatori."},
                status=status.HTTP_400_BAD_REQUEST
            )

        results = []

        for detected_uuid in detected_uuids:
            # Trova l'utente proprietario dell'UUID rilevato
            rotating = RotatingUUID.objects.filter(
                rotating_uuid=detected_uuid,
                is_active=True,
                expires_at__gt=timezone.now()
            ).select_related("user", "user__profile").first()

            if not rotating or rotating.user == user:
                continue

            other_user = rotating.user
            other_profile = other_user.profile

            # Verifica che l'altro abbia il radar attivo
            if not other_profile.radar_active or not other_profile.is_visible:
                continue

            # Calcola affinità
            my_tags = user.profile.get_tag_vector()
            other_tags = other_profile.get_tag_vector()
            affinity, shared_tag_ids = calculate_affinity(my_tags, other_tags)

            logger.info(
                f"Handshake: {user.id} <-> {other_user.id} | "
                f"Affinità: {affinity:.2%}"
            )

            if affinity < settings.BLE_AFFINITY_THRESHOLD:
                continue  # Sotto soglia: nessuna interazione

            # Verifica sessione esistente tra questi due utenti
            existing = RadarSession.objects.filter(
                user_a=user, user_b=other_user,
                status__in=["detected", "shown", "tapped"]
            ).first()
            if not existing:
                existing = RadarSession.objects.filter(
                    user_a=other_user, user_b=user,
                    status__in=["detected", "shown", "tapped"]
                ).first()

            if existing:
                results.append(self._format_session(existing, affinity, shared_tag_ids))
                continue

            # Stima distanza da RSSI
            rssi = rssi_map.get(detected_uuid)
            distance = self._rssi_to_distance(rssi) if rssi else None

            # Crea nuova RadarSession
            session = RadarSession.objects.create(
                user_a=user,
                user_b=other_user,
                uuid_a=my_uuid,
                uuid_b=detected_uuid,
                affinity_score=affinity,
                shared_tag_ids=[str(t) for t in shared_tag_ids],
                status="shown",
                estimated_distance_meters=distance,
                expires_at=timezone.now() + timedelta(seconds=settings.BLE_TAP_TIMEOUT_SECONDS * 10),
            )

            # Notifica entrambi gli utenti via MQTT
            top_tags = get_top_shared_tags(shared_tag_ids)
            mqtt_payload = {
                "event": "radar_match",
                "session_id": str(session.id),
                "affinity": affinity,
                "shared_tags": top_tags,
                "distance": distance,
            }
            send_radar_signal(str(user.id), mqtt_payload)
            send_radar_signal(str(other_user.id), mqtt_payload)

            # Log su MongoDB (anonimizzato) — fire-and-forget, non bloccante
            import asyncio
            try:
                asyncio.run(log_radar_event(
                    user_uuid=my_uuid,
                    event_type="handshake_success",
                    payload={"affinity": affinity, "tag_count": len(shared_tag_ids)}
                ))
            except RuntimeError:
                # Se già dentro un event loop (es. ASGI), usa create_task
                pass
            except Exception:
                pass

            results.append(self._format_session(session, affinity, shared_tag_ids))

        return Response({"matches": results})

    def _rssi_to_distance(self, rssi: int) -> float:
        """Stima distanza in metri da RSSI (modello log-distance)."""
        # RSSI a 1 metro di riferimento: -59 dBm (tipico BLE)
        n = 2.5  # path loss exponent (indoor)
        distance = 10 ** ((- 59 - rssi) / (10 * n))
        return round(min(distance, 100.0), 1)

    def _format_session(self, session, affinity, shared_tag_ids) -> dict:
        top_tags = get_top_shared_tags(shared_tag_ids)
        return {
            "session_id": str(session.id),
            "affinity": affinity,
            "shared_tags": top_tags,
            "status": session.status,
            "distance_meters": session.estimated_distance_meters,
        }


class TagTapView(APIView):
    """
    POST /api/v1/radar/session/{session_id}/tap/
    Utente fa tap su un tag condiviso. Se l'altro risponde → match → chat aperta.

    Body: { "tag_id": "..." }
    """

    def post(self, request, session_id):
        user = request.user
        tag_id = request.data.get("tag_id")

        try:
            session = RadarSession.objects.get(id=session_id)
        except RadarSession.DoesNotExist:
            return Response({"error": "Sessione non trovata."}, status=status.HTTP_404_NOT_FOUND)

        # Verifica che l'utente sia parte della sessione
        if user not in [session.user_a, session.user_b]:
            return Response({"error": "Non autorizzato."}, status=status.HTTP_403_FORBIDDEN)

        if session.is_expired():
            session.status = "expired"
            session.save()
            return Response({"error": "Sessione scaduta."}, status=status.HTTP_410_GONE)

        if session.status == "shown":
            # Primo tap: attendi risposta dell'altro
            session.status = "tapped"
            session.tapped_tag_id = tag_id
            session.tapped_at = timezone.now()
            session.save()

            # Notifica l'altro utente del tap
            other_user = session.user_b if user == session.user_a else session.user_a
            send_radar_signal(str(other_user.id), {
                "event": "tag_tapped",
                "session_id": str(session.id),
                "tapped_tag_id": tag_id,
            })

            return Response({
                "status": "waiting",
                "message": "Tap inviato. Attendi la risposta dell'altro utente.",
            })

        elif session.status == "tapped":
            # Secondo tap → MATCH! Apri canale chat
            session.status = "matched"
            session.save()

            # Crea sessione chat
            from apps.chat.models import ChatSession
            chat_session = ChatSession.objects.create(
                radar_session=session,
                user_a=session.user_a,
                user_b=session.user_b,
            )

            # Notifica entrambi via MQTT
            match_payload = {
                "event": "match",
                "session_id": str(session.id),
                "chat_session_id": str(chat_session.id),
                "message": "È un match! La chat è aperta.",
            }
            send_radar_signal(str(session.user_a.id), match_payload)
            send_radar_signal(str(session.user_b.id), match_payload)

            return Response({
                "status": "matched",
                "chat_session_id": str(chat_session.id),
                "message": "Match! La chat è ora disponibile.",
            })

        return Response({"error": f"Stato sessione non valido: {session.status}"},
                        status=status.HTTP_400_BAD_REQUEST)
