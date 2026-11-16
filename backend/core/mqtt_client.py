"""
wid — MQTT Client Manager (paho-mqtt)
Gestisce la comunicazione asincrona stateless con Eclipse Mosquitto.

Design: i messaggi vengono recapitati e immediatamente rimossi dalla coda.
Nessuna persistenza su disco cloud.
"""

import json
import logging
import threading
from typing import Callable, Optional
import paho.mqtt.client as mqtt
from django.conf import settings

logger = logging.getLogger("mqtt")

# ─────────────────────────────────────────────────────────────────────────────
# SINGLETON MQTT CLIENT
# ─────────────────────────────────────────────────────────────────────────────
_mqtt_client: Optional[mqtt.Client] = None
_mqtt_lock = threading.Lock()


def get_mqtt_client() -> mqtt.Client:
    """Restituisce il client MQTT singleton thread-safe."""
    global _mqtt_client
    with _mqtt_lock:
        if _mqtt_client is None or not _mqtt_client.is_connected():
            _mqtt_client = _create_client()
    return _mqtt_client


def _create_client() -> mqtt.Client:
    """Crea e connette un nuovo client MQTT."""
    client = mqtt.Client(
        client_id=f"wid_backend_{threading.get_ident()}",
        protocol=mqtt.MQTTv5,
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    )
    client.username_pw_set(settings.MQTT_USER, settings.MQTT_PASS)
    client.on_connect = _on_connect
    client.on_disconnect = _on_disconnect
    client.on_message = _on_message
    client.on_publish = _on_publish

    client.connect(
        host=settings.MQTT_HOST,
        port=settings.MQTT_PORT,
        keepalive=settings.MQTT_KEEPALIVE,
    )
    client.loop_start()
    logger.info(f"MQTT Client connesso a {settings.MQTT_HOST}:{settings.MQTT_PORT}")
    return client


# ─────────────────────────────────────────────────────────────────────────────
# CALLBACKS
# ─────────────────────────────────────────────────────────────────────────────
def _on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        logger.info("MQTT: Connessione stabilita.")
    else:
        logger.error(f"MQTT: Connessione fallita con codice {reason_code}")


def _on_disconnect(client, userdata, disconnect_flags, reason_code, properties):
    logger.warning(f"MQTT: Disconnesso (codice: {reason_code}). Riconnessione automatica...")


def _on_message(client, userdata, message):
    logger.debug("MQTT RX su %s", message.topic)  # GDPR: mai loggare i payload


def _on_publish(client, userdata, mid, reason_code, properties):
    logger.debug(f"MQTT TX: messaggio {mid} pubblicato.")


# ─────────────────────────────────────────────────────────────────────────────
# API PUBBLICA — publish helpers
# ─────────────────────────────────────────────────────────────────────────────

def publish(topic: str, payload: dict, qos: int = 1, retain: bool = False) -> bool:
    """
    Pubblica un messaggio JSON su un topic MQTT.
    Stateless: nessuna persistenza (retain=False di default).
    """
    if not getattr(settings, "MQTT_ENABLED", True):
        return False
    try:
        client = get_mqtt_client()
        result = client.publish(
            topic=topic,
            payload=json.dumps(payload),
            qos=qos,
            retain=retain,
        )
        result.wait_for_publish(timeout=5.0)
        return result.is_published()
    except Exception as e:
        logger.error("MQTT publish error su %s: %s", topic, type(e).__name__)
        return False


def send_radar_signal(user_uuid: str, payload: dict) -> bool:
    """Invia segnale radar a un utente specifico."""
    topic = settings.MQTT_TOPICS["radar_signal"].format(user_uuid=user_uuid)
    return publish(topic, payload)


def send_chat_message(session_id: str, payload: dict) -> bool:
    """Invia messaggio di chat a una sessione."""
    topic = settings.MQTT_TOPICS["chat_message"].format(session_id=session_id)
    return publish(topic, payload)


def send_wipe_signal(session_id: str, initiator_user_id: str) -> bool:
    """
    Invia il kill-signal 'Cancella Tutto' a entrambi i device.
    Il server NON salva nessun log di questa operazione.
    """
    topic = settings.MQTT_TOPICS["chat_wipe"].format(session_id=session_id)
    payload = {
        "action": "WIPE",
        "initiator": initiator_user_id,
        "timestamp": __import__("time").time(),
    }
    success = publish(topic, payload, qos=1)
    if success:
        logger.info(f"WIPE signal inviato per sessione {session_id}")
    return success


def send_flash_offer(merchant_id: str, offer_payload: dict) -> bool:
    """Notifica un'offerta lampo ai lead nel raggio del merchant."""
    topic = settings.MQTT_TOPICS["flash_offer"].format(merchant_id=merchant_id)
    return publish(topic, offer_payload)


def broadcast_uuid_rotation(payload: dict) -> bool:
    """Broadcast della rotazione UUID a tutti i client connessi."""
    topic = settings.MQTT_TOPICS["uuid_rotate"]
    return publish(topic, payload)


def subscribe(topic: str, callback: Callable, qos: int = 1):
    """Sottoscrive a un topic MQTT con callback custom."""
    client = get_mqtt_client()
    client.subscribe(topic, qos=qos)
    client.message_callback_add(topic, callback)
    logger.info(f"MQTT: Sottoscritto a {topic}")
