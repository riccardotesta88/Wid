"""
wid — Log eventi anonimizzati (fire-and-forget).

V16: MongoDB si attiva solo oltre 500k eventi/giorno (settings.MONGO_ENABLED).
Finché è disattivato le funzioni sono no-op: nessuna dipendenza a runtime.
Mai inserire dati personali nei payload (GDPR).
"""
import asyncio
import logging

from django.conf import settings

logger = logging.getLogger("apps")


def _run(coro) -> None:
    try:
        asyncio.run(coro)
    except RuntimeError:
        # già dentro un event loop (ASGI): si delega a un task
        try:
            asyncio.get_running_loop().create_task(coro)
        except RuntimeError:
            coro.close()
    except Exception as exc:  # noqa: BLE001 — il log non deve mai bloccare il flusso
        logger.warning("Log evento non riuscito: %s", type(exc).__name__)


def log_radar_event(rotating_uuid: str, event_type: str, payload: dict) -> None:
    if not settings.MONGO_ENABLED:
        return
    from core.mongodb import log_radar_event as _log

    _run(_log(user_uuid=rotating_uuid, event_type=event_type, payload=payload))


def log_flash_offer_event(merchant_id: str, payload: dict) -> None:
    if not settings.MONGO_ENABLED:
        return
    from core.mongodb import log_flash_offer_event as _log

    _run(_log(merchant_id, payload))
