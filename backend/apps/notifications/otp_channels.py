"""
wid — Invio OTP via canali gratuiti (M05). Telegram è l'unico canale live;
WhatsApp resta un'interfaccia pronta per un provider futuro (Meta Cloud API
o Twilio), qui non configurato per mancanza di credenziali verificate.
"""
import logging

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
    Stub per un futuro provider WhatsApp (Meta Cloud API ha un livello gratuito
    per conversazioni avviate dall'utente). Non attivo finché WHATSAPP_* non è
    configurato: evita di promettere un invio che non parte davvero.
    """
    if not getattr(settings, "WHATSAPP_ACCESS_TOKEN", ""):
        return False
    return False
