"""
wid — Servizi merchant: QR firmati, limite 1 coupon/7 gg, geofence, validazione
con esito verde/arancio/rosso e commissione atomica per tier.
"""
import base64
import io
import math
from datetime import timedelta
from decimal import Decimal

import qrcode
from django.conf import settings
from django.core import signing
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import Coupon, MerchantProfile

QR_SALT = "wid.coupon.qr"
QR_PREFIX = "wid://coupon/"


# ─────────────────────────────────────────────────────────────────────────────
# QR
# ─────────────────────────────────────────────────────────────────────────────
def make_qr_payload(coupon: Coupon) -> str:
    token = signing.dumps(str(coupon.id), key=settings.QR_HMAC_SECRET, salt=QR_SALT, compress=True)
    return f"{QR_PREFIX}{token}"


def parse_qr_payload(payload: str) -> str | None:
    """Restituisce il coupon_id se la firma è valida, altrimenti None."""
    if not payload or not payload.startswith(QR_PREFIX):
        return None
    try:
        return signing.loads(payload[len(QR_PREFIX):], key=settings.QR_HMAC_SECRET, salt=QR_SALT)
    except signing.BadSignature:
        return None


def qr_png_base64(data: str) -> str:
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    buf = io.BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


# ─────────────────────────────────────────────────────────────────────────────
# Regole
# ─────────────────────────────────────────────────────────────────────────────
def haversine_m(lat1, lon1, lat2, lon2) -> float:
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def in_geofence(merchant: MerchantProfile, position: dict | None) -> bool:
    if not merchant.location or not position:
        return False
    return haversine_m(position["lat"], position["lon"], merchant.location.y, merchant.location.x) <= merchant.geofence_radius_meters


def recently_redeemed(user, merchant) -> bool:
    since = timezone.now() - timedelta(days=settings.COUPON_COOLDOWN_DAYS)
    return Coupon.objects.filter(user=user, merchant=merchant, status="redeemed", redeemed_at__gte=since).exists()


def flash_offers_today(merchant) -> int:
    start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    return merchant.flash_offers.filter(started_at__gte=start).count()


def commission_base(coupon: Coupon, receipt_value: Decimal) -> Decimal:
    """Omaggio: commissione sul valore stimato dichiarato dal merchant."""
    if coupon.offer_type == "gift" and coupon.offer_estimated_value:
        return coupon.offer_estimated_value
    return receipt_value


# ─────────────────────────────────────────────────────────────────────────────
# Validazione (scansione QR del merchant)
# ─────────────────────────────────────────────────────────────────────────────
class ValidationResult(dict):
    """{"result": "green"|"orange"|"red", ...}"""


@transaction.atomic
def validate_and_redeem(merchant_user, coupon_id: str, receipt_value: Decimal) -> ValidationResult:
    from apps.wallet.services import charge_commission

    coupon = Coupon.objects.select_for_update().select_related("merchant__user").filter(id=coupon_id).first()
    if not coupon or coupon.merchant.user_id != merchant_user.pk:
        return ValidationResult(result="red", reason="Coupon non valido per questo locale.")
    if coupon.status == "redeemed" or recently_redeemed(coupon.user, coupon.merchant):
        return ValidationResult(result="orange", reason="Coupon già utilizzato negli ultimi 7 giorni.")
    if not coupon.is_valid():
        return ValidationResult(result="red", reason="Coupon scaduto o annullato.")
    if coupon.min_spend and receipt_value < coupon.min_spend:
        return ValidationResult(result="red", reason=f"Spesa minima €{coupon.min_spend}.")

    rate = coupon.merchant.commission_rate(coupon.coupon_category)
    commission = (commission_base(coupon, receipt_value) * rate).quantize(Decimal("0.01"))
    charge = charge_commission(merchant_user, commission, coupon, receipt_value)
    if not charge["success"]:
        return ValidationResult(result="red", reason=charge["error"])

    coupon.status = "redeemed"
    coupon.transaction_value = receipt_value
    coupon.commission_pct = rate
    coupon.commission_amount = commission
    coupon.redeemed_at = timezone.now()
    coupon.save()
    if coupon.flash_offer_id:
        type(coupon.flash_offer).objects.filter(id=coupon.flash_offer_id).update(
            current_redemptions=F("current_redemptions") + 1
        )
    return ValidationResult(
        result="green",
        coupon_id=str(coupon.id),
        receipt_value=str(receipt_value),
        commission_rate=str(rate),
        commission_charged=str(commission),
        new_wallet_balance=charge["new_balance"],
        wallet_low_balance=charge["low_balance"],
        wallet_active=charge["wallet_active"],
    )

