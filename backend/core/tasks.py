"""
AntiTinder — Celery Tasks
Task periodici asincroni: rotazione UUID, cleanup sessioni scadute
"""

import logging
from celery import shared_task
from django.utils import timezone

logger = logging.getLogger("apps")


@shared_task(name="rotate_all_uuids")
def rotate_all_uuids():
    """
    Task periodico: disattiva UUID scaduti ogni 15 minuti.
    Triggered da celery-beat.
    """
    from apps.radar.models import RotatingUUID
    from core.mqtt_client import broadcast_uuid_rotation

    expired = RotatingUUID.objects.filter(
        is_active=True,
        expires_at__lte=timezone.now()
    )
    count = expired.count()
    expired.update(is_active=False)

    if count > 0:
        broadcast_uuid_rotation({"event": "uuid_rotate", "expired_count": count})
        logger.info(f"UUID Rotation: {count} UUID disattivati.")

    return f"Rotated {count} UUIDs"


@shared_task(name="cleanup_expired_radar_sessions")
def cleanup_expired_radar_sessions():
    """
    Task periodico: marca come scadute le RadarSession oltre il timeout.
    """
    from apps.radar.models import RadarSession

    expired = RadarSession.objects.filter(
        status__in=["detected", "shown", "tapped"],
        expires_at__lte=timezone.now()
    )
    count = expired.count()
    expired.update(status="expired")
    logger.info(f"Cleanup: {count} RadarSession scadute.")
    return f"Cleaned {count} sessions"


@shared_task(name="cleanup_expired_coupons")
def cleanup_expired_coupons():
    """
    Task periodico: marca come scaduti i coupon oltre la validità.
    """
    from apps.merchant.models import Coupon

    expired = Coupon.objects.filter(
        status="active",
        expires_at__lte=timezone.now()
    )
    count = expired.count()
    expired.update(status="expired")
    logger.info(f"Cleanup: {count} coupon scaduti.")
    return f"Cleaned {count} coupons"


@shared_task(name="cleanup_expired_flash_offers")
def cleanup_expired_flash_offers():
    """
    Task periodico: disattiva le offerte lampo scadute.
    """
    from apps.merchant.models import FlashOffer

    expired = FlashOffer.objects.filter(
        is_active=True,
        expires_at__lte=timezone.now()
    )
    count = expired.count()
    expired.update(is_active=False)
    logger.info(f"Cleanup: {count} offerte lampo disattivate.")
    return f"Cleaned {count} flash offers"


@shared_task(name="send_low_wallet_alerts")
def send_low_wallet_alerts():
    """
    Task periodico: notifica i merchant con wallet vicino alla soglia di blocco.
    """
    from apps.wallet.models import MerchantWallet
    from decimal import Decimal
    from django.conf import settings

    threshold = Decimal(str(settings.WALLET_BLOCK_THRESHOLD_EUR))
    warning_threshold = threshold * Decimal("2")  # Avviso al doppio della soglia

    low_wallets = MerchantWallet.objects.filter(
        balance__gt=Decimal("0"),
        balance__lte=warning_threshold,
        is_active=True,
    ).select_related("merchant")

    for wallet in low_wallets:
        logger.info(
            f"Wallet basso: merchant {wallet.merchant.id} — saldo €{wallet.balance}"
        )
        # In produzione: invia notifica push o email

    return f"Checked {low_wallets.count()} low wallets"
