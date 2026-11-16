"""
AntiTinder — MongoDB Client Manager (Motor async)
Gestisce la connessione asincrona a MongoDB per:
  - Log attività radar
  - Metadati dinamici dei profili
  - Log storici Offerte Lampo
"""

import logging
from motor.motor_asyncio import AsyncIOMotorClient
from django.conf import settings

logger = logging.getLogger("apps")

_mongo_client: AsyncIOMotorClient | None = None


def get_mongo_client() -> AsyncIOMotorClient:
    """Restituisce il client MongoDB singleton."""
    global _mongo_client
    if _mongo_client is None:
        _mongo_client = AsyncIOMotorClient(
            settings.MONGO_URI,
            serverSelectionTimeoutMS=5000,
            maxPoolSize=50,
            minPoolSize=5,
        )
        logger.info("MongoDB client inizializzato.")
    return _mongo_client


def get_mongo_db():
    """Restituisce il database MongoDB principale."""
    return get_mongo_client()[settings.MONGO_DB_NAME]


# ─────────────────────────────────────────────────────────────────────────────
# COLLEZIONI — Nomi centralizzati
# ─────────────────────────────────────────────────────────────────────────────
class MongoCollections:
    RADAR_LOGS = "radar_logs"           # Log segnali BLE/radar
    PROFILE_METADATA = "profile_meta"   # Metadati dinamici profilo
    FLASH_OFFER_LOGS = "flash_logs"     # Storico offerte lampo
    CHAT_METADATA = "chat_meta"         # Metadati sessioni chat (non contenuto)
    UUID_REGISTRY = "uuid_registry"     # Registro UUID rotativi attivi


async def log_radar_event(user_uuid: str, event_type: str, payload: dict):
    """
    Scrive un evento radar su MongoDB.
    Nessun dato personale — solo UUID anonimizzato.
    """
    from datetime import datetime, timezone
    db = get_mongo_db()
    collection = db[MongoCollections.RADAR_LOGS]
    document = {
        "user_uuid": user_uuid,
        "event_type": event_type,
        "payload": payload,
        "timestamp": datetime.now(timezone.utc),
        "ttl": datetime.now(timezone.utc),  # Per TTL index MongoDB (auto-cleanup)
    }
    result = await collection.insert_one(document)
    logger.debug(f"Radar event logged: {result.inserted_id}")
    return str(result.inserted_id)


async def log_flash_offer_event(merchant_id: str, offer_data: dict):
    """Registra storico delle offerte lampo."""
    from datetime import datetime, timezone
    db = get_mongo_db()
    collection = db[MongoCollections.FLASH_OFFER_LOGS]
    document = {
        "merchant_id": merchant_id,
        "offer_data": offer_data,
        "timestamp": datetime.now(timezone.utc),
    }
    result = await collection.insert_one(document)
    return str(result.inserted_id)


async def get_active_uuid(rotating_uuid: str) -> dict | None:
    """
    Verifica se un UUID rotante è ancora valido nel registro.
    Gli UUID scadono automaticamente ogni 15 minuti.
    """
    db = get_mongo_db()
    collection = db[MongoCollections.UUID_REGISTRY]
    return await collection.find_one({"rotating_uuid": rotating_uuid, "active": True})


async def register_rotating_uuid(user_id: str, rotating_uuid: str, expires_at):
    """Registra un nuovo UUID rotante per un utente."""
    db = get_mongo_db()
    collection = db[MongoCollections.UUID_REGISTRY]

    # Disattiva i precedenti UUID dell'utente
    await collection.update_many(
        {"user_id": user_id},
        {"$set": {"active": False}}
    )

    # Registra il nuovo
    document = {
        "user_id": user_id,
        "rotating_uuid": rotating_uuid,
        "active": True,
        "expires_at": expires_at,
    }
    result = await collection.insert_one(document)
    return str(result.inserted_id)
