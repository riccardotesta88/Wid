"""
wid — Celery Tasks periodici (Piano V16).

Gli UUID rotanti e le posizioni GPS scadono da soli su Redis (TTL): nessun job necessario.
"""
import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger("apps")


@shared_task(name="cleanup_expired_radar_sessions")
def cleanup_expired_radar_sessions():
    """Bolle non ricambiate entro 60 s → scadute (nessun feedback di rifiuto)."""
    from apps.radar.models import RadarSession

    count = RadarSession.objects.filter(status__in=["shown", "tapped"], expires_at__lte=timezone.now()).update(
        status="expired"
    )
    return f"Expired {count} radar sessions"


@shared_task(name="expire_inactive_chat_sessions")
def expire_inactive_chat_sessions():
    """Timeout rolling 24h dall'ultimo evento → archivio 7 gg."""
    from apps.chat.services import expire_inactive_sessions

    return f"Archived {expire_inactive_sessions()} sessions"


@shared_task(name="purge_expired_archives")
def purge_expired_archives():
    """Archivio oltre 7 gg → chiuso; storico oltre 90 gg → eliminato."""
    from apps.chat.services import purge_expired_archives as purge

    return f"Closed {purge()} archived sessions"


@shared_task(name="cleanup_expired_coupons")
def cleanup_expired_coupons():
    from apps.merchant.models import Coupon

    count = Coupon.objects.filter(status="active", expires_at__lte=timezone.now()).update(status="expired")
    return f"Expired {count} coupons"


@shared_task(name="cleanup_expired_flash_offers")
def cleanup_expired_flash_offers():
    from apps.merchant.models import FlashOffer

    count = FlashOffer.objects.filter(is_active=True, expires_at__lte=timezone.now()).update(is_active=False)
    return f"Deactivated {count} flash offers"


@shared_task(name="send_low_wallet_alerts")
def send_low_wallet_alerts():
    """Alert wallet sotto €15. TODO(M07): push/email al merchant."""
    from decimal import Decimal

    from apps.wallet.models import MerchantWallet

    threshold = Decimal(str(settings.WALLET_LOW_BALANCE_ALERT_EUR))
    low = MerchantWallet.objects.filter(balance__gt=0, balance__lt=threshold).count()
    return f"{low} low wallets"


@shared_task(name="reputation_clean_week")
def reputation_clean_week():
    """+1 reputazione agli utenti senza eventi negativi negli ultimi 7 giorni."""
    from apps.users.models import Profile, ReputationEvent
    from apps.users.services import apply_reputation

    since = timezone.now() - timedelta(days=7)
    flagged = ReputationEvent.objects.filter(created_at__gte=since, delta__lt=0).values_list("user_id", flat=True)
    count = 0
    for profile in Profile.objects.filter(reputation_score__lt=100).exclude(user_id__in=flagged).select_related("user"):
        apply_reputation(profile.user, "clean_week")
        count += 1
    return f"Clean week bonus to {count} users"
