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
    TODO(M05): integrare il provider SMS (interfaccia astratta).
    In sviluppo il codice compare nel log SOLO con DEBUG=True e senza numero completo.
    """
    if settings.DEBUG:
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


def get_or_create_user(phone: str) -> tuple[User, bool]:
    user, created = User.objects.get_or_create(phone_number=phone)
    if created:
        user.set_unusable_password()
        user.save(update_fields=["password"])
        Profile.objects.create(user=user, nickname=f"wid_{str(user.id)[:6]}")
    return user, created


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
