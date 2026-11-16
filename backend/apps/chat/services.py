"""
wid — Servizi chat: apertura sessione, eventi che alimentano lo score,
consenso Layer 4, chiusura (archivio 7 gg), wipe totale, scadenze.
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from core.mqtt_client import send_wipe_signal

from .models import ChatSession, EncounterHistory
from .scoring import is_valid_audio, is_valid_text

logger = logging.getLogger("apps")


def open_session(radar_session) -> ChatSession:
    now = timezone.now()
    return ChatSession.objects.create(
        radar_session=radar_session,
        user_a=radar_session.user_a,
        user_b=radar_session.user_b,
        intent_match=radar_session.intent,
        detection_mode=radar_session.detection_mode,
        last_interaction_at=now,
        expires_at=now + timedelta(hours=settings.SESSION_ROLLING_TIMEOUT_HOURS),
    )


def _lock(session_id, user) -> ChatSession | None:
    session = ChatSession.objects.select_for_update().filter(id=session_id, status="active").first()
    if not session or not session.involves(user):
        return None
    return session


def _after_event(session: ChatSession, user) -> dict:
    """Aggiorna score/layer, scadenza rolling e storico. Restituisce il delta per il client."""
    old_level = session.unlock_level
    if session.is_a(user):
        session.a_has_written = True
    else:
        session.b_has_written = True
    session.touch()
    session.recompute()
    session.save()
    if session.both_have_written:
        _ensure_encounters(session)
    EncounterHistory.objects.filter(connection=session).update(unlock_level_reached=session.unlock_level)
    return {
        "connection_score": session.connection_score,
        "unlock_level": session.unlock_level,
        "layer_changed": session.unlock_level != old_level,
        "blur_sigma": session.blur_sigma,
    }


def _ensure_encounters(session: ChatSession) -> None:
    for user, other in ((session.user_a, session.user_b), (session.user_b, session.user_a)):
        EncounterHistory.objects.get_or_create(
            user=user,
            connection=session,
            defaults={
                "other_user_nickname": other.profile.nickname,
                "matched_at": session.session_started_at,
                "shared_tag_ids": session.radar_session.shared_tag_ids if session.radar_session else [],
                "unlock_level_reached": session.unlock_level,
            },
        )


@transaction.atomic
def record_text(session_id, user, text: str) -> dict | None:
    """Conta un messaggio di testo. Vale per lo score solo se ≥ 10 caratteri."""
    session = _lock(session_id, user)
    if not session:
        return None
    if is_valid_text(text):
        session.text_messages_count += 1
    return _after_event(session, user)


@transaction.atomic
def record_audio(session_id, user, seconds: float) -> dict | None:
    """Conta un audio (contenuto mai sul server). Vale solo se tra 3 e 20 secondi."""
    session = _lock(session_id, user)
    if not session:
        return None
    if is_valid_audio(seconds):
        session.audio_messages_count += 1
    return _after_event(session, user)


@transaction.atomic
def record_proximity(session_id, user, minutes: float) -> dict | None:
    """Minuti di co-presenza BLE (condivisi dalla coppia)."""
    session = _lock(session_id, user)
    if not session:
        return None
    old_level = session.unlock_level
    session.proximity_minutes += minutes
    session.touch()
    session.recompute()
    session.save()
    return {
        "connection_score": session.connection_score,
        "unlock_level": session.unlock_level,
        "layer_changed": session.unlock_level != old_level,
        "blur_sigma": session.blur_sigma,
    }


@transaction.atomic
def give_layer4_consent(session_id, user) -> dict | None:
    session = _lock(session_id, user)
    if not session:
        return None
    now = timezone.now()
    if session.is_a(user):
        session.layer4_consent_a_at = now
    else:
        session.layer4_consent_b_at = now
    session.recompute()
    session.save()
    return {"unlock_level": session.unlock_level, "mutual": session.mutual_layer4_consent}


def _archive(session: ChatSession, status: str = "archived") -> None:
    now = timezone.now()
    session.status = status
    session.archive_expires_at = now + timedelta(days=settings.ARCHIVE_RETENTION_DAYS)
    session.reopen_window_until = session.last_interaction_at + timedelta(hours=settings.SESSION_REOPEN_WINDOW_HOURS)
    session.save()
    EncounterHistory.objects.filter(connection=session).update(
        visible_until=now + timedelta(days=settings.ENCOUNTER_METADATA_RETENTION_DAYS)
    )


@transaction.atomic
def close_session(session_id, user) -> bool:
    """'Connessione chiusa. I messaggi saranno eliminati in 7 giorni.'"""
    session = _lock(session_id, user)
    if not session:
        return False
    _archive(session)
    return True


def close_sessions_between(user_a, user_b) -> None:
    """Usato dal blocco: chiude in silenzio le connessioni attive tra i due."""
    for session in ChatSession.objects.filter(
        Q(user_a=user_a, user_b=user_b) | Q(user_a=user_b, user_b=user_a), status="active"
    ):
        _archive(session, status="closed")


@transaction.atomic
def wipe_session(session_id, user) -> bool:
    """Wipe totale: Kill-Signal MQTT + cancellazione storico, irreversibile."""
    session = (
        ChatSession.objects.select_for_update()
        .filter(id=session_id, status__in=["active", "archived"])
        .first()
    )
    if not session or not session.involves(user):
        return False
    session.status = "wiped"
    session.wipe_initiator = user
    session.wiped_at = timezone.now()
    session.proximity_minutes = 0
    session.text_messages_count = 0
    session.audio_messages_count = 0
    session.connection_score = 0
    session.save()
    EncounterHistory.objects.filter(connection=session).delete()
    user.profile.wipe_count += 1
    user.profile.save(update_fields=["wipe_count"])
    transaction.on_commit(lambda: send_wipe_signal(str(session.id), str(user.id)))
    return True


# ─────────────────────────────────────────────────────────────────────────────
# Job periodici (Celery)
# ─────────────────────────────────────────────────────────────────────────────
def expire_inactive_sessions() -> int:
    """Sessioni senza eventi da 24h → archiviate (7 gg sui device, poi eliminazione)."""
    count = 0
    for session in ChatSession.objects.filter(status="active", expires_at__lte=timezone.now()):
        _archive(session)
        count += 1
    return count


def purge_expired_archives() -> int:
    now = timezone.now()
    closed = ChatSession.objects.filter(status="archived", archive_expires_at__lte=now).update(status="closed")
    EncounterHistory.objects.filter(visible_until__lte=now).delete()
    return closed
