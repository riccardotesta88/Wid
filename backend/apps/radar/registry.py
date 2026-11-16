"""
wid — Registro volatile su Redis (via cache Django).

T3  session_uuid_map  : uuid rotante → user_id     TTL 15 min
T3b user_gps_positions: user_id → {lat, lon, ts}    TTL 10 min — MAI su PostgreSQL

Nessuna persistenza: allo scadere del TTL i dati spariscono. forget_user()
cancella subito tutto (radar spento, wipe, cancellazione account).
"""
import uuid
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

_UUID_KEY = "wid:uuid:{}"
_USER_UUID_KEY = "wid:user-uuid:{}"
_GPS_KEY = "wid:gps:{}"
_TAP_KEY = "wid:tap:{}:{}"  # user, tag


def _uuid_ttl() -> int:
    return settings.BLE_UUID_ROTATION_MINUTES * 60


def rotate_uuid(user_id) -> tuple[str, timezone.datetime]:
    """Genera un nuovo UUID rotante e invalida subito il precedente."""
    previous = cache.get(_USER_UUID_KEY.format(user_id))
    if previous:
        cache.delete(_UUID_KEY.format(previous))
    new_uuid = str(uuid.uuid4())
    ttl = _uuid_ttl()
    cache.set(_UUID_KEY.format(new_uuid), str(user_id), ttl)
    cache.set(_USER_UUID_KEY.format(user_id), new_uuid, ttl)
    return new_uuid, timezone.now() + timedelta(seconds=ttl)


def resolve_uuid(rotating_uuid: str) -> str | None:
    """Restituisce l'user_id proprietario di un UUID ancora valido."""
    try:
        uuid.UUID(str(rotating_uuid))
    except (ValueError, TypeError):
        return None
    return cache.get(_UUID_KEY.format(rotating_uuid))


def current_uuid(user_id) -> str | None:
    return cache.get(_USER_UUID_KEY.format(user_id))


def store_position(user_id, lat: float, lon: float) -> None:
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Coordinate non valide")
    cache.set(
        _GPS_KEY.format(user_id),
        {"lat": round(lat, 5), "lon": round(lon, 5), "updated_at": timezone.now().isoformat()},
        settings.GPS_REDIS_TTL_SECONDS,
    )


def get_position(user_id) -> dict | None:
    return cache.get(_GPS_KEY.format(user_id))


def register_tag_tap(user_id, tag_id) -> int:
    """Conta i tap sullo stesso tag nelle ultime 24h (V16: max 3)."""
    key = _TAP_KEY.format(user_id, tag_id)
    if cache.add(key, 1, 24 * 3600):
        return 1
    try:
        return cache.incr(key)
    except ValueError:  # chiave scaduta tra add e incr
        cache.set(key, 1, 24 * 3600)
        return 1


def forget_user(user_id) -> None:
    previous = cache.get(_USER_UUID_KEY.format(user_id))
    if previous:
        cache.delete(_UUID_KEY.format(previous))
    cache.delete_many([_USER_UUID_KEY.format(user_id), _GPS_KEY.format(user_id)])
