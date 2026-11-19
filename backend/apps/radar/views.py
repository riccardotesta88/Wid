"""
wid — Radar Views: UUID rotante, posizione GPS volatile, handshake BLE, tap sui tag.

Pipeline di rilevamento (ordine vincolante V16):
  blocchi → stato/radar dell'altro → stesso intento → preferenze dating (se consentite)
  → raggio per reputazione → affinità Jaccard ≥ 60%
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.users.models import Block, User
from apps.users.services import apply_reputation
from core.events import log_radar_event
from core.mqtt_client import send_radar_signal

from . import registry
from .affinity import calculate_affinity, get_top_shared_tags
from .models import MatchingConfig, RadarSession

logger = logging.getLogger("apps")

MAX_DETECTED_PER_CALL = 50


def dating_prefs_compatible(p_a, p_b) -> bool:
    """Filtro genere/'cerco' applicato solo se ENTRAMBI hanno consenso art. 9 e intento dating."""
    if not (p_a.dating_prefs_active and p_b.dating_prefs_active):
        return True

    def wants(seeker, other) -> bool:
        if not seeker.seeking or seeker.seeking == "A":
            return True
        return other.gender == seeker.seeking

    return wants(p_a, p_b) and wants(p_b, p_a)


def rssi_to_distance(rssi) -> float | None:
    """Stima distanza (m) da RSSI con modello log-distance (−59 dBm a 1 m, n=2.5)."""
    try:
        rssi = float(rssi)
    except (TypeError, ValueError):
        return None
    return round(min(10 ** ((-59 - rssi) / 25), 100.0), 1)


class UUIDRotateView(APIView):
    """POST /api/v1/radar/uuid/rotate/ — nuovo UUID rotante (TTL 15 min, solo Redis)."""

    def post(self, request):
        if not request.user.profile.radar_active:
            return Response({"error": "Radar spento."}, status=status.HTTP_409_CONFLICT)
        new_uuid, expires_at = registry.rotate_uuid(request.user.id)
        return Response({
            "rotating_uuid": new_uuid,
            "expires_at": expires_at.isoformat(),
            "rotation_interval_minutes": settings.BLE_UUID_ROTATION_MINUTES,
        })


class PositionView(APIView):
    """
    POST /api/v1/radar/position/  Body: {"lat": 44.9, "lon": 8.2}
    Solo con radar acceso. Redis TTL 10 min, mai su PostgreSQL (consenso art. 6.1.a).
    Usata dal job di wake-up GPS della Modalità Passiva iOS (M07).
    """

    def post(self, request):
        if not request.user.profile.radar_active:
            return Response({"error": "Radar spento: posizione non raccolta."}, status=status.HTTP_409_CONFLICT)
        try:
            registry.store_position(request.user.id, float(request.data["lat"]), float(request.data["lon"]))
        except (KeyError, TypeError, ValueError):
            return Response({"error": "lat/lon non validi."}, status=400)
        return Response({"stored": True, "ttl_seconds": settings.GPS_REDIS_TTL_SECONDS})


class HandshakeView(APIView):
    """
    POST /api/v1/radar/handshake/
    Body: {"detected_uuids": ["..."], "rssi_map": {"uuid": -65}}
    """

    def post(self, request):
        user = request.user
        me = user.profile
        if not me.radar_active or not me.can_use_radar:
            return Response({"error": "Radar non attivo."}, status=status.HTTP_409_CONFLICT)

        detected = request.data.get("detected_uuids") or []
        rssi_map = request.data.get("rssi_map") or {}
        if not isinstance(detected, list) or not detected:
            return Response({"error": "detected_uuids obbligatorio."}, status=400)

        my_uuid = registry.current_uuid(user.id)
        my_tags = me.get_tag_vector()
        detection_mode = "active" if me.radar_mode == "active" else "passive"
        results = []

        for detected_uuid in detected[:MAX_DETECTED_PER_CALL]:
            other_id = registry.resolve_uuid(detected_uuid)
            if not other_id or other_id == str(user.id):
                continue
            # 1) blocchi PRIMA di qualsiasi altra elaborazione
            if Block.exists_between(user.id, other_id):
                continue
            other_user = User.objects.select_related("profile").filter(id=other_id, is_active=True).first()
            if not other_user:
                continue
            other = other_user.profile
            # 2) stato dell'altro  3) stesso intento  4) preferenze dating
            if not other.radar_active or not other.can_use_radar:
                continue
            if other.intent_mode != me.intent_mode or not dating_prefs_compatible(me, other):
                continue
            # 5) raggio ridotto per reputazione "monitorato" (se stimabile da RSSI)
            distance = rssi_to_distance(rssi_map.get(detected_uuid))
            max_range = min(me.radar_range_meters, other.radar_range_meters)
            if distance is not None and distance > max_range:
                continue
            # 6) affinità
            affinity = calculate_affinity(
                my_tags, other.get_tag_vector(), threshold=float(MatchingConfig.current().affinity_threshold)
            )
            if not affinity.passes_threshold:
                continue  # silenzio totale

            session = self._get_or_create_session(user, other_user, me.intent_mode, affinity, distance, detection_mode)
            results.append(self._format(session))
            log_radar_event(my_uuid or "", "handshake_match", {"tag_count": len(affinity.shared_tag_ids)})

        return Response({"matches": results})

    @staticmethod
    @transaction.atomic
    def _get_or_create_session(user, other_user, intent, affinity, distance, detection_mode):
        existing = (
            RadarSession.objects.select_for_update()
            .filter(
                Q(user_a=user, user_b=other_user) | Q(user_a=other_user, user_b=user),
                status__in=["shown", "tapped"],
                expires_at__gt=timezone.now(),
            )
            .first()
        )
        if existing:
            return existing
        session = RadarSession.objects.create(
            user_a=user,
            user_b=other_user,
            intent=intent,
            detection_mode=detection_mode,
            affinity_score=affinity.jaccard,
            shared_tag_ids=sorted(affinity.shared_tag_ids),
            estimated_distance_meters=distance,
            expires_at=timezone.now() + timedelta(seconds=settings.BLE_TAP_TIMEOUT_SECONDS),
        )
        payload = {
            "event": "radar_match",
            "session_id": str(session.id),
            "affinity": affinity.jaccard,
            "shared_tags": get_top_shared_tags(affinity.shared_tag_ids),
            "distance": distance,
        }

        def notify():
            send_radar_signal(str(user.id), payload)
            send_radar_signal(str(other_user.id), payload)

        transaction.on_commit(notify)
        return session

    @staticmethod
    def _format(session) -> dict:
        return {
            "session_id": str(session.id),
            "affinity": session.affinity_score,
            "shared_tags": get_top_shared_tags(session.shared_tag_ids),
            "status": session.status,
            "distance_meters": session.estimated_distance_meters,
            "expires_at": session.expires_at.isoformat(),
        }


class TagTapView(APIView):
    """
    POST /api/v1/radar/session/{session_id}/tap/  Body: {"tag_id": "..."}
    Primo tap → "waiting". Tap dell'ALTRO utente → match e apertura chat.
    Alla scadenza (60 s) la bolla torna nella nuvola senza feedback di rifiuto.
    """

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "radar_tap"

    def post(self, request, session_id):
        user = request.user
        tag_id = request.data.get("tag_id")
        with transaction.atomic():
            session = RadarSession.objects.select_for_update().filter(id=session_id).first()
            if not session or not session.involves(user):
                return Response({"error": "Sessione non trovata."}, status=status.HTTP_404_NOT_FOUND)
            if str(tag_id) not in {str(t) for t in session.shared_tag_ids}:
                return Response({"error": "Tag non condiviso."}, status=400)
            if session.status in ("shown", "tapped") and session.is_expired():
                session.status = "expired"
                session.save(update_fields=["status", "updated_at"])
            if session.status == "expired":
                return Response({"status": "expired"}, status=status.HTTP_410_GONE)
            if session.status == "matched":
                return Response({"status": "matched", "chat_session_id": str(session.chat_session.id)})

            if registry.register_tag_tap(user.id, tag_id) > settings.RADAR_MAX_TAPS_SAME_TAG_24H:
                transaction.on_commit(lambda: apply_reputation(user, "rate_limit"))
                return Response({"error": "Troppi tap sullo stesso tag."}, status=status.HTTP_429_TOO_MANY_REQUESTS)

            if session.status == "shown" or session.tapped_by_id == user.id:
                session.status = "tapped"
                session.tapped_by = user
                session.tapped_tag_id = tag_id
                session.tapped_at = timezone.now()
                session.save()
                other_id = str(session.other(user).id)
                event = {"event": "tag_tapped", "session_id": str(session.id), "tapped_tag_id": str(tag_id)}
                transaction.on_commit(lambda: send_radar_signal(other_id, event))
                return Response({"status": "waiting", "message": "Segnale inviato."})

            # status == "tapped" e tocca l'ALTRO utente → MATCH
            session.status = "matched"
            session.save(update_fields=["status", "updated_at"])
            from apps.chat.services import open_session

            chat = open_session(session)

        payload = {"event": "match", "session_id": str(session.id), "chat_session_id": str(chat.id),
                   "message": "Segnale trovato. Tocca la bolla per connettere."}
        send_radar_signal(str(session.user_a_id), payload)
        send_radar_signal(str(session.user_b_id), payload)
        return Response({"status": "matched", "chat_session_id": str(chat.id)})
