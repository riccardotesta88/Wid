from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.gis.geos import Point
from django.utils import timezone

from apps.merchant import services
from apps.merchant.models import Coupon, MerchantProfile
from apps.radar import registry
from apps.wallet.models import MerchantWallet, WalletTransaction
from apps.wallet.services import credit_deposit

pytestmark = pytest.mark.django_db

ASTI = (44.9008, 8.2064)


@pytest.fixture
def merchant(user_factory):
    def _make(tier="bronze", balance="100.00", phone="+393000000001"):
        user = user_factory(phone, merchant=True, radar="off")
        mp = MerchantProfile.objects.create(
            user=user, business_name="Enoteca Test", category="wine_bar", address="Asti",
            location=Point(ASTI[1], ASTI[0], srid=4326), tier=tier, onboarding_status="active",
        )
        MerchantWallet.objects.create(merchant=user, balance=Decimal(balance))
        return mp

    return _make


def _coupon(mp, user, category="standard", offer_type="percentage", estimated=None):
    return Coupon.objects.create(
        merchant=mp, user=user, coupon_category=category, offer_type=offer_type,
        offer_value=Decimal("10"), offer_estimated_value=estimated, offer_description="Test",
        expires_at=timezone.now() + timedelta(hours=1),
    )


def _scan(client, coupon, value="20.00"):
    return client.post("/api/v1/merchant/coupon/validate/",
                       {"qr_payload": services.make_qr_payload(coupon), "receipt_value": value}, format="json")


@pytest.mark.parametrize("tier,category,expected", [
    ("bronze", "standard", "3.60"), ("silver", "standard", "3.00"), ("gold", "standard", "2.40"),
    ("bronze", "post_match", "3.00"), ("gold", "post_match", "1.80"),
])
def test_commission_by_tier(merchant, user_factory, client_for, tier, category, expected):
    mp = merchant(tier=tier)
    r = _scan(client_for(mp.user), _coupon(mp, user_factory("+393100000001"), category))
    assert r.status_code == 200 and r.data["result"] == "green" and r.data["commission_charged"] == expected


def test_gift_commission_on_estimated_value(merchant, user_factory, client_for):
    mp = merchant(tier="silver")
    r = _scan(client_for(mp.user), _coupon(mp, user_factory("+393100000002"), offer_type="gift", estimated=Decimal("8")), "1.00")
    assert r.data["commission_charged"] == "1.20"


def test_second_scan_is_orange_and_charges_once(merchant, user_factory, client_for):
    mp = merchant()
    c = _coupon(mp, user_factory("+393100000003"))
    _scan(client_for(mp.user), c)
    r = _scan(client_for(mp.user), c)
    assert r.status_code == 409 and r.data["result"] == "orange"
    assert WalletTransaction.objects.filter(transaction_type="commission").count() == 1


def test_cooldown_7_days_per_merchant(merchant, user_factory, client_for):
    mp = merchant()
    u = user_factory("+393100000004")
    _scan(client_for(mp.user), _coupon(mp, u))
    r = _scan(client_for(mp.user), _coupon(mp, u))
    assert r.data["result"] == "orange"


def test_tampered_or_foreign_qr_is_red(merchant, user_factory, client_for):
    mp, other = merchant(), merchant(phone="+393000000002")
    c = _coupon(mp, user_factory("+393100000005"))
    payload = services.make_qr_payload(c)
    r = client_for(mp.user).post("/api/v1/merchant/coupon/validate/", {"qr_payload": payload[:-2] + "xx", "receipt_value": 10}, format="json")
    assert r.data["result"] == "red"
    assert _scan(client_for(other.user), c).data["result"] == "red"


def test_insufficient_wallet_is_red(merchant, user_factory, client_for):
    mp = merchant(balance="1.00")
    r = _scan(client_for(mp.user), _coupon(mp, user_factory("+393100000006")), "50.00")
    assert r.data["result"] == "red"


def test_generate_requires_geofence_and_wallet(merchant, user_factory, client_for):
    mp = merchant(tier="bronze")  # geofence 50 m
    u = user_factory("+393100000007")
    c = client_for(u)
    assert c.post("/api/v1/merchant/coupon/generate/", {"merchant_id": str(mp.id)}, format="json").status_code == 409
    registry.store_position(u.id, ASTI[0] + 0.0003, ASTI[1])  # ~33 m
    r = c.post("/api/v1/merchant/coupon/generate/", {"merchant_id": str(mp.id)}, format="json")
    assert r.status_code == 201 and r.data["qr_payload"].startswith("wid://coupon/")
    MerchantWallet.objects.filter(merchant=mp.user).update(balance=0)  # a €0 il locale sparisce
    assert c.post("/api/v1/merchant/coupon/generate/", {"merchant_id": str(mp.id)}, format="json").status_code == 404


def test_flash_offer_daily_limit_bronze(merchant, client_for):
    mp = merchant(tier="bronze")
    c = client_for(mp.user)
    body = {"title": "Calice -20%", "offer_type": "percentage", "offer_value": 20}
    assert c.post("/api/v1/merchant/flash-offer/", body, format="json").status_code == 201
    assert c.post("/api/v1/merchant/flash-offer/", body, format="json").status_code == 429


def test_non_merchant_cannot_validate(user_factory, client_for):
    u = user_factory("+393100000008")
    assert client_for(u).post("/api/v1/merchant/coupon/validate/", {}, format="json").status_code == 403


def test_stripe_deposit_idempotent(merchant):
    mp = merchant(balance="0.00")
    assert credit_deposit(str(mp.user.id), Decimal("100.00"), "pi_123") is True
    assert credit_deposit(str(mp.user.id), Decimal("100.00"), "pi_123") is False
    assert MerchantWallet.objects.get(merchant=mp.user).balance == Decimal("100.00")
