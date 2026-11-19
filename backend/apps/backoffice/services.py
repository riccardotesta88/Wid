"""
wid — Servizi back-office: audit log obbligatorio, 2FA TOTP, mascheramento
telefono, KPI aggregati con k-anonimato ≥ 5. Le azioni di dominio vere e
proprie restano nei services delle app toccate (apps.users, apps.merchant,
apps.wallet): qui si orchestra e si traccia soltanto.
"""
import secrets
import socket

import pyotp
from django.conf import settings
from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from .models import AdminAuditLog, StaffProfile

K_ANONYMITY_MIN = 5


def local_network_info() -> dict:
    """IP in rete locale (per testare le app sullo stesso Wi-Fi) + host consentiti attuali."""
    lan_ips = set()
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None):
            ip = info[4][0]
            if ":" not in ip and not ip.startswith("127."):
                lan_ips.add(ip)
    except socket.gaierror:
        pass
    return {
        "lan_ips": sorted(lan_ips),
        "allowed_hosts": settings.ALLOWED_HOSTS,
        "csrf_trusted_origins": settings.CSRF_TRUSTED_ORIGINS,
        "port": 8888,
    }


def mask_phone(phone_number: str) -> str:
    """Telefono sempre mascherato nel back-office: mai in chiaro (regola non negoziabile)."""
    if not phone_number or len(phone_number) < 4:
        return "***"
    return f"{'*' * (len(phone_number) - 3)}{phone_number[-3:]}"


def log_action(actor, action: str, reason: str, target_type: str = "", target_id: str = "", **metadata) -> AdminAuditLog:
    if not reason or not reason.strip():
        raise ValueError("Ogni azione di back-office richiede una motivazione.")
    return AdminAuditLog.objects.create(
        actor=actor, action=action, target_type=target_type, target_id=str(target_id),
        reason=reason.strip(), metadata=metadata,
    )


def kanon(count: int, value):
    """k-anonimato ≥ 5: sotto soglia non si restituisce il dato granulare."""
    return value if count >= K_ANONYMITY_MIN else None


def aggregate_platform_kpis() -> dict:
    """Solo numeri aggregati: nessun dato individuale, mai genere/"cerco"."""
    from apps.chat.models import ChatSession
    from apps.merchant.models import Coupon, MerchantProfile
    from apps.users.models import Profile

    total_users = Profile.objects.count()
    active_radar = Profile.objects.exclude(radar_mode="off").count()
    suspended = Profile.objects.filter(ban_status__in=["suspended", "review", "banned"]).count()
    merchants_active = MerchantProfile.objects.filter(onboarding_status="active").count()
    coupons_redeemed = Coupon.objects.filter(status="redeemed").count()
    sessions_open = ChatSession.objects.filter(status="active").count()
    return {
        "total_users": kanon(total_users, total_users),
        "active_radar": kanon(active_radar, active_radar),
        "suspended_accounts": kanon(suspended, suspended),
        "merchants_active": kanon(merchants_active, merchants_active),
        "coupons_redeemed": kanon(coupons_redeemed, coupons_redeemed),
        "open_chat_sessions": kanon(sessions_open, sessions_open),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Componenti — stato live dei sottosistemi (sola lettura, nessun segreto esposto)
# ─────────────────────────────────────────────────────────────────────────────
def _counts_by(queryset, field: str) -> dict:
    return {row[field]: row["n"] for row in queryset.values(field).annotate(n=Count("id"))}


# ─────────────────────────────────────────────────────────────────────────────
# Reportistica utilizzo — SOLO dati anonimizzati/aggregati, k-anonimato ≥ 5.
# Niente genere/"cerco" (art. 9 GDPR), niente righe per singolo utente.
# ─────────────────────────────────────────────────────────────────────────────
def usage_report(days: int = 14) -> dict:
    from apps.chat.models import ChatSession
    from apps.merchant.models import Coupon, MerchantProfile
    from apps.radar.models import RadarSession
    from apps.users.models import Profile, Tag

    def _kanon_counts(raw: dict) -> dict:
        return {k: v for k, v in raw.items() if v >= K_ANONYMITY_MIN}

    since = timezone.now() - timezone.timedelta(days=days)

    radar_by_status = _kanon_counts(_counts_by(RadarSession.objects.filter(created_at__gte=since), "status"))
    radar_by_intent = _kanon_counts(_counts_by(RadarSession.objects.filter(created_at__gte=since), "intent"))
    profiles_by_intent = _kanon_counts(_counts_by(Profile.objects.all(), "intent_mode"))
    profiles_by_radar_mode = _kanon_counts(_counts_by(Profile.objects.all(), "radar_mode"))
    chat_by_layer = _kanon_counts(_counts_by(ChatSession.objects.all(), "unlock_level"))
    merchants_by_tier = _kanon_counts(_counts_by(MerchantProfile.objects.filter(onboarding_status="active"), "tier"))
    coupons_by_status = _kanon_counts(_counts_by(Coupon.objects.filter(created_at__gte=since), "status"))

    top_tags_qs = (
        Tag.objects.filter(is_active=True).annotate(n=Count("profiles"))
        .filter(n__gte=K_ANONYMITY_MIN).order_by("-n")[:10]
    )
    top_tags = [{"name": t.name, "emoji": t.emoji, "count": t.n} for t in top_tags_qs]

    matches_total = RadarSession.objects.filter(created_at__gte=since, status="matched").count()
    shown_total = RadarSession.objects.filter(created_at__gte=since).count()
    match_rate = round(100 * matches_total / shown_total, 1) if shown_total >= K_ANONYMITY_MIN else None

    return {
        "period_days": days,
        "radar_by_status": radar_by_status,
        "radar_by_intent": radar_by_intent,
        "profiles_by_intent": profiles_by_intent,
        "profiles_by_radar_mode": profiles_by_radar_mode,
        "chat_by_layer": chat_by_layer,
        "merchants_by_tier": merchants_by_tier,
        "coupons_by_status": coupons_by_status,
        "top_tags": top_tags,
        "match_rate_percent": match_rate,
    }


def component_status() -> dict:
    """Panoramica per 'gestione e configurazione dei componenti' (infra + ogni app)."""
    from django.conf import settings as dj_settings
    from django.core.cache import cache

    from apps.chat.models import ChatSession
    from apps.merchant.models import MerchantProfile
    from apps.notifications.models_and_views import DeviceToken
    from apps.radar.models import RadarSession
    from apps.users.models import Profile
    from apps.wallet.models import MerchantWallet

    try:
        cache.set("backoffice_health_check", "1", timeout=5)
        redis_ok = cache.get("backoffice_health_check") == "1"
    except Exception:
        redis_ok = False

    try:
        from django_celery_beat.models import PeriodicTask

        beat_tasks = {
            "total": PeriodicTask.objects.count(),
            "enabled": PeriodicTask.objects.filter(enabled=True).count(),
        }
    except Exception:
        beat_tasks = None

    wallets = list(MerchantWallet.objects.all())
    return {
        "infra": {
            "redis": redis_ok,
            "mqtt_enabled": dj_settings.MQTT_ENABLED,
            "mqtt_host": f"{dj_settings.MQTT_HOST}:{dj_settings.MQTT_PORT}",
            "mongo_enabled": dj_settings.MONGO_ENABLED,
            "celery_beat": beat_tasks,
        },
        "users": {
            "total": Profile.objects.count(),
            "radar_active": Profile.objects.exclude(radar_mode="off").count(),
            "by_ban_status": _counts_by(Profile.objects, "ban_status"),
        },
        "radar": {
            "total_sessions": RadarSession.objects.count(),
            "by_status": _counts_by(RadarSession.objects, "status"),
        },
        "chat": {
            "by_status": _counts_by(ChatSession.objects, "status"),
        },
        "merchant": {
            "by_tier": _counts_by(MerchantProfile.objects, "tier"),
            "by_onboarding_status": _counts_by(MerchantProfile.objects, "onboarding_status"),
        },
        "wallet": {
            "total_balance": sum((w.balance for w in wallets), start=wallets[0].balance.__class__("0.00")) if wallets else None,
            "low_balance_count": sum(1 for w in wallets if w.is_low_balance),
            "zero_balance_count": sum(1 for w in wallets if not w.is_active),
        },
        "notifications": {
            "by_platform": _counts_by(DeviceToken.objects.filter(is_active=True), "platform"),
        },
    }


# ─────────────────────────────────────────────────────────────────────────────
# Tag — albero TagMacro › TagCategory › Tag (D9: lista ancora bozza)
# ─────────────────────────────────────────────────────────────────────────────
def tag_tree():
    from apps.users.models import TagMacro

    return TagMacro.objects.prefetch_related("categories__tags").order_by("sort_order", "name")


def create_tag(category_id, name: str, emoji: str = ""):
    from django.utils.text import slugify

    from apps.users.models import Tag, TagCategory

    name = name.strip()
    if not name:
        raise ValueError("Il nome del tag non può essere vuoto.")
    category = TagCategory.objects.filter(id=category_id).first()
    if not category:
        raise ValueError("Categoria non valida.")
    slug = slugify(name)
    if Tag.objects.filter(slug=slug).exists():
        raise ValueError("Esiste già un tag con questo nome.")
    return Tag.objects.create(category=category, slug=slug, name=name, emoji=emoji.strip())


def toggle_tag(tag_id) -> bool:
    from apps.users.models import Tag

    tag = Tag.objects.filter(id=tag_id).first()
    if not tag:
        return False
    tag.is_active = not tag.is_active
    tag.save(update_fields=["is_active"])
    return True


# ─────────────────────────────────────────────────────────────────────────────
# 2FA TOTP — obbligatoria per ogni account di staff
# ─────────────────────────────────────────────────────────────────────────────
def provision_totp(staff: StaffProfile) -> str:
    """Genera un nuovo secret (non ancora confermato) e restituisce l'URI otpauth://."""
    secret = pyotp.random_base32()
    staff.totp_secret = secret
    staff.totp_confirmed_at = None
    staff.save(update_fields=["totp_secret", "totp_confirmed_at"])
    return pyotp.totp.TOTP(secret).provisioning_uri(name=str(staff.user_id)[:8], issuer_name="wid back-office")


@transaction.atomic
def confirm_totp(staff: StaffProfile, code: str) -> bool:
    if not staff.totp_secret or not pyotp.totp.TOTP(staff.totp_secret).verify(code, valid_window=1):
        return False
    staff.totp_confirmed_at = timezone.now()
    staff.save(update_fields=["totp_confirmed_at"])
    return True


def verify_totp(staff: StaffProfile, code: str) -> bool:
    return bool(staff.totp_enabled and pyotp.totp.TOTP(staff.totp_secret).verify(code, valid_window=1))


# ─────────────────────────────────────────────────────────────────────────────
# Amministratori — gestione delle utenze di staff (solo superadmin)
# ─────────────────────────────────────────────────────────────────────────────
@transaction.atomic
def create_staff_account(phone: str, role: str) -> tuple[StaffProfile, str]:
    """Crea un nuovo account di staff con password temporanea (mostrata una sola volta)."""
    from apps.users.services import get_or_create_user, normalize_phone

    if role not in dict(StaffProfile.ROLE_CHOICES):
        raise ValueError("Ruolo non valido.")
    phone = normalize_phone(phone)
    if not phone:
        raise ValueError("Numero di telefono non valido.")
    user, _ = get_or_create_user(phone)
    if hasattr(user, "staff_profile"):
        raise ValueError("Questo numero è già un account di staff.")
    temp_password = secrets.token_urlsafe(9)
    user.set_password(temp_password)
    user.save(update_fields=["password"])
    staff = StaffProfile.objects.create(user=user, role=role)
    return staff, temp_password


def set_staff_role(staff: StaffProfile, role: str) -> None:
    if role not in dict(StaffProfile.ROLE_CHOICES):
        raise ValueError("Ruolo non valido.")
    staff.role = role
    staff.save(update_fields=["role"])


def toggle_staff_active(staff: StaffProfile) -> None:
    if staff.is_active and staff.role == "superadmin":
        other_active_superadmins = StaffProfile.objects.filter(
            role="superadmin", is_active=True
        ).exclude(pk=staff.pk).exists()
        if not other_active_superadmins:
            raise ValueError("Non puoi disattivare l'ultimo superadmin attivo.")
    staff.is_active = not staff.is_active
    staff.save(update_fields=["is_active"])


def reset_staff_totp(staff: StaffProfile) -> None:
    """Forza una nuova configurazione 2FA al prossimo accesso (es. dispositivo perso)."""
    staff.totp_secret = ""
    staff.totp_confirmed_at = None
    staff.save(update_fields=["totp_secret", "totp_confirmed_at"])


def generate_staff_password() -> str:
    return secrets.token_urlsafe(18)
