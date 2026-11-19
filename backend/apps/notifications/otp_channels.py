"""
wid — Invio OTP via canali gratuiti (M05). Telegram e WhatsApp (Meta Cloud
API, template "Authentication") sono i canali live, nell'ordine; un
provider SMS a pagamento resta da integrare per chi non ha collegato nessuno
dei due.
"""
import json
import logging
import urllib.error
import urllib.request

from django.conf import settings

logger = logging.getLogger("apps")


def send_otp_via_telegram(phone: str, code: str) -> bool:
    """True se il numero è collegato al bot Telegram e il messaggio è partito."""
    from .models_and_views import TelegramLink, _telegram_send_raw

    link = TelegramLink.objects.filter(phone_number=phone).first()
    if not link:
        return False
    return _telegram_send_raw(link.chat_id, f"Il tuo codice wid: {code} (valido {settings.OTP_TTL_MINUTES} minuti).")


def send_otp_via_whatsapp(phone: str, code: str) -> bool:
    """
    Invia l'OTP con il template "Authentication" di Meta Cloud API: a
    differenza di Telegram non richiede che l'utente abbia scritto prima al
    numero business, quindi funziona al primo accesso. Non attivo finché
    WHATSAPP_ACCESS_TOKEN e WHATSAPP_PHONE_NUMBER_ID non sono configurati.
    """
    token = getattr(settings, "WHATSAPP_ACCESS_TOKEN", "")
    phone_number_id = getattr(settings, "WHATSAPP_PHONE_NUMBER_ID", "")
    if not token or not phone_number_id:
        return False

    to_number = phone.lstrip("+")
    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "template",
        "template": {
            "name": settings.WHATSAPP_OTP_TEMPLATE_NAME,
            "language": {"code": settings.WHATSAPP_OTP_TEMPLATE_LANG},
            "components": [
                {"type": "body", "parameters": [{"type": "text", "text": code}]},
                {
                    "type": "button",
                    "sub_type": "url",
                    "index": "0",
                    "parameters": [{"type": "text", "text": code}],
                },
            ],
        },
    }
    url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{phone_number_id}/messages"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status == 200
    except urllib.error.HTTPError as exc:
        logger.warning("Invio OTP via WhatsApp rifiutato (%s) per ***%s", exc.code, phone[-3:])
        return False
    except Exception:
        logger.exception("Invio OTP via WhatsApp fallito per ***%s", phone[-3:])
        return False
