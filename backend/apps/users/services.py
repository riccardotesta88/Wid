"""
wid — Servizi utenti: OTP, reputazione (Minority Report), blocchi e segnalazioni.
"""
import hashlib
import hmac
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import Block, OTPVerification, Profile, Report, ReputationEvent, User

logger = logging.getLogger("apps")


# ─────────────────────────────────────────────────────────────────────────────
# OTP
# ─────────────────────────────────────────────────────────────────────────────
def normalize_phone(value: str) -> str:
    return "".join(ch for ch in value.strip() if ch.isdigit() or ch == "+")


def _hash_code(phone: str, code: str) -> str:
    key = settings.SECRET_KEY.encode()
    return hmac.new(key, f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


def issue_otp(phone: str) -> str:
    """Crea un OTP a 6 cifre (CSPRNG). Invalida gli OTP precedenti dello stesso numero."""
    code = f"{secrets.randbelow(1_000_000):06d}"
    OTPVerification.objects.filter(phone_number=phone, is_used=False).update(is_used=True)
    OTPVerification.objects.create(
        phone_number=phone,
        code_hash=_hash_code(phone, code),
        expires_at=timezone.now() + timedelta(minutes=settings.OTP_TTL_MINUTES),
    )
    return code


def send_otp_sms(phone: str, code: str) -> None:
    """
    Canali gratuiti (M05), in ordine: Telegram se il numero è collegato al
    bot (vedi apps.notifications.TelegramWebhookView), poi WhatsApp (Meta
    Cloud API) che non richiede un collegamento preventivo. Un provider SMS
    a pagamento resta da integrare per chi non ha nessuno dei due attivo.
    In sviluppo il codice compare anche nel log SOLO con DEBUG=True.
    """
    sent = False
    try:
        from apps.notifications.otp_channels import send_otp_via_telegram

        sent = send_otp_via_telegram(phone, code)
    except Exception:
        logger.exception("Invio OTP via Telegram fallito per ***%s", phone[-3:])
    if not sent:
        try:
            from apps.notifications.otp_channels import send_otp_via_whatsapp

            sent = send_otp_via_whatsapp(phone, code)
        except Exception:
            logger.exception("Invio OTP via WhatsApp fallito per ***%s", phone[-3:])
    if not sent and settings.DEBUG:
        logger.info("OTP DEV per ***%s: %s", phone[-3:], code)


@transaction.atomic
def verify_otp(phone: str, code: str) -> bool:
    otp = (
        OTPVerification.objects.select_for_update()
        .filter(phone_number=phone, is_used=False)
        .order_by("-created_at")
        .first()
    )
    if not otp or not otp.is_valid():
        return False
    if not hmac.compare_digest(otp.code_hash, _hash_code(phone, code)):
        otp.attempts = F("attempts") + 1
        otp.save(update_fields=["attempts"])
        return False
    otp.is_used = True
    otp.save(update_fields=["is_used"])
    return True


def delete_account(user: User) -> None:
    """Cancellazione definitiva (art. 17 GDPR): chiavi Redis, foto, poi utente."""
    from apps.radar.registry import forget_user

    forget_user(user.id)
    profile = getattr(user, "profile", None)
    if profile and profile.photo:
        profile.photo.delete(save=False)
    user.delete()
    logger.info("Account eliminato (art. 17 GDPR) — utente %s", str(user.id)[:8])


def get_or_create_user(phone: str) -> tuple[User, bool]:
    user, created = User.objects.get_or_create(phone_number=phone)
    if created:
        user.set_unusable_password()
        user.save(update_fields=["password"])
        Profile.objects.create(user=user, nickname=f"wid_{str(user.id)[:6]}")
    return user, created


def revoke_all_sessions(user: User) -> int:
    """'Reset password' per utenti app (ADR-0008, nessuna password: solo OTP/social).
    Blacklist di tutti i refresh token attivi: l'utente dovrà rifare OTP/social al
    prossimo refresh. L'access token corrente resta valido fino alla scadenza naturale
    (ACCESS_TOKEN_LIFETIME)."""
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

    revoked = 0
    for token in OutstandingToken.objects.filter(user=user):
        _, created = BlacklistedToken.objects.get_or_create(token=token)
        if created:
            revoked += 1
    return revoked


# ─────────────────────────────────────────────────────────────────────────────
# SOCIAL LOGIN — Google / Apple / Facebook (ADR-0011)
# ─────────────────────────────────────────────────────────────────────────────
def verify_google_id_token(token: str) -> dict:
    """Verifica un id_token di Google Sign-In contro GOOGLE_OAUTH_CLIENT_ID."""
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token as google_id_token

    if not settings.GOOGLE_OAUTH_CLIENT_ID:
        raise ValueError("Google Sign-In non configurato.")
    try:
        claims = google_id_token.verify_oauth2_token(
            token, google_requests.Request(), settings.GOOGLE_OAUTH_CLIENT_ID,
        )
    except Exception as exc:
        raise ValueError("Token Google non valido.") from exc
    return {"provider_uid": claims["sub"], "email": claims.get("email", "")}


def verify_apple_id_token(token: str) -> dict:
    """Verifica un identityToken di Sign in with Apple contro le chiavi pubbliche JWKS di Apple."""
    import jwt
    import requests
    from jwt import PyJWKClient

    if not settings.APPLE_CLIENT_ID:
        raise ValueError("Apple Sign-In non configurato.")
    try:
        jwk_client = PyJWKClient("https://appleid.apple.com/auth/keys")
        signing_key = jwk_client.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token, signing_key.key, algorithms=["RS256"],
            audience=settings.APPLE_CLIENT_ID, issuer="https://appleid.apple.com",
        )
    except requests.RequestException as exc:
        raise ValueError("Verifica Apple non disponibile, riprova.") from exc
    except Exception as exc:
        raise ValueError("Token Apple non valido.") from exc
    return {"provider_uid": claims["sub"], "email": claims.get("email", "")}


def verify_facebook_token(token: str) -> dict:
    """Verifica un access_token di Facebook Login chiamando il Graph API."""
    import requests

    if not settings.FACEBOOK_APP_ID or not settings.FACEBOOK_APP_SECRET:
        raise ValueError("Facebook Login non configurato.")
    try:
        resp = requests.get(
            "https://graph.facebook.com/me",
            params={"fields": "id,email", "access_token": token},
            timeout=5,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        raise ValueError("Token Facebook non valido.") from exc
    if "id" not in data:
        raise ValueError("Token Facebook non valido.")
    return {"provider_uid": data["id"], "email": data.get("email", "")}


@transaction.atomic
def social_login(provider: str, token: str) -> tuple[User, bool]:
    """Verifica il token col provider, poi collega/crea lo User wid (ADR-0011)."""
    from .models import SocialAccount

    verifiers = {
        "google": verify_google_id_token,
        "apple": verify_apple_id_token,
        "facebook": verify_facebook_token,
    }
    verifier = verifiers.get(provider)
    if verifier is None:
        raise ValueError("Provider social non supportato.")
    claims = verifier(token)

    existing = (
        SocialAccount.objects.select_related("user")
        .filter(provider=provider, provider_uid=claims["provider_uid"])
        .first()
    )
    if existing:
        return existing.user, False

    user = User.objects.create(phone_number=None, auth_provider=provider)
    user.set_unusable_password()
    user.save(update_fields=["password"])
    SocialAccount.objects.create(
        user=user, provider=provider, provider_uid=claims["provider_uid"], email=claims.get("email", ""),
    )
    Profile.objects.create(user=user, nickname=f"wid_{str(user.id)[:6]}")
    return user, True


@transaction.atomic
def admin_set_ban_status(profile: Profile, new_status: str) -> None:
    """
    Override manuale del back-office (sospensione/riammissione/revisione).
    Sospensioni e revisioni NON si tolgono mai da sole: solo questa azione, con
    motivazione obbligatoria registrata in AdminAuditLog dal chiamante.
    """
    if new_status not in dict(Profile.BAN_STATUS):
        raise ValueError("Stato non valido.")
    profile.ban_status = new_status
    if new_status in ("suspended", "review", "banned"):
        profile.radar_mode = "off"
    profile.save(update_fields=["ban_status", "radar_mode"])


# ─────────────────────────────────────────────────────────────────────────────
# REPUTAZIONE
# ─────────────────────────────────────────────────────────────────────────────
_SEVERITY = {"none": 0, "monitored": 1, "suspended": 2, "review": 3, "banned": 4}


def status_for_score(score: int, current: str = "none") -> str:
    """
    Stato in base allo score. Sospensioni, revisioni e ban non vengono MAI
    alleggeriti automaticamente: si rimuovono solo con revisione manuale.
    """
    if score < settings.REPUTATION_MANUAL_REVIEW_BELOW:
        computed = "review"
    elif score < settings.REPUTATION_SUSPENDED_BELOW:
        computed = "suspended"
    elif score < settings.REPUTATION_MONITORED_BELOW:
        computed = "monitored"
    else:
        computed = "none"
    if _SEVERITY[current] >= _SEVERITY["suspended"] and _SEVERITY[current] > _SEVERITY[computed]:
        return current
    return computed


@transaction.atomic
def apply_reputation(user: User, event_type: str, triggered_by: User | None = None) -> int:
    delta = settings.REPUTATION_DELTAS[event_type]
    profile = Profile.objects.select_for_update().get(user=user)
    new_score = max(0, min(100, profile.reputation_score + delta))
    profile.reputation_score = new_score
    profile.ban_status = status_for_score(new_score, profile.ban_status)
    if profile.ban_status in ("suspended", "review", "banned"):
        profile.radar_mode = "off"
    profile.save(update_fields=["reputation_score", "ban_status", "radar_mode"])
    ReputationEvent.objects.create(
        user=user, event_type=event_type, delta=delta, new_score=new_score, triggered_by=triggered_by
    )
    return new_score


@transaction.atomic
def block_user(blocker: User, blocked: User) -> bool:
    if blocker == blocked:
        raise ValueError("Non puoi bloccare te stesso.")
    _, created = Block.objects.get_or_create(blocker=blocker, blocked=blocked)
    if created:
        apply_reputation(blocked, "block", triggered_by=blocker)
        # Chiude silenziosamente le connessioni attive tra i due
        from apps.chat.services import close_sessions_between

        close_sessions_between(blocker, blocked)
    return created


@transaction.atomic
def report_user(reporter: User, reported: User, category: str, context: str) -> Report:
    if reporter == reported:
        raise ValueError("Non puoi segnalare te stesso.")
    report = Report.objects.create(reporter=reporter, reported=reported, category=category, context=context)
    apply_reputation(reported, "report", triggered_by=reporter)

    since = timezone.now() - timedelta(hours=24)
    independent = (
        Report.objects.filter(reported=reported, created_at__gte=since)
        .values("reporter")
        .distinct()
        .count()
    )
    if independent >= settings.REPORTS_AUTO_SUSPEND_COUNT:
        Profile.objects.filter(user=reported).exclude(ban_status="banned").update(
            ban_status="suspended", radar_mode="off"
        )
        logger.info("Sospensione automatica per segnalazioni multiple (utente %s)", str(reported.id)[:8])
    # Una segnalazione implica anche il blocco (l'utente non deve più incontrarlo)
    block_user(reporter, reported)
    return report
