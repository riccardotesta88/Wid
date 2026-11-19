from decimal import Decimal

import pytest
from django.contrib.gis.geos import Point
from django.urls import reverse

from apps.merchant.models import MerchantProfile
from apps.merchant_portal import services
from apps.merchant_portal.models import MerchantStaff
from apps.merchant_portal.views import OTP_SESSION_KEY
from apps.users.services import issue_otp

pytestmark = pytest.mark.django_db

ASTI = (44.9008, 8.2064)


def _login_with_otp(client, phone):
    """Simula l'esito di login_request senza riemettere l'OTP (issue_otp invalida i precedenti)."""
    code = issue_otp(phone)
    session = client.session
    session[OTP_SESSION_KEY] = phone
    session.save()
    return code


@pytest.fixture
def merchant_owner(user_factory):
    user = user_factory("+393000000010", merchant=True, radar="off")
    mp = MerchantProfile.objects.create(
        user=user, business_name="Bar Test", category="bar", address="Asti",
        location=Point(ASTI[1], ASTI[0], srid=4326), tier="bronze", onboarding_status="active",
    )
    return mp


def test_login_request_issues_otp_and_redirects(client, merchant_owner):
    from apps.users.models import OTPVerification

    phone = merchant_owner.user.phone_number
    resp = client.post(reverse("merchant_portal:login"), {"phone_number": phone})
    assert resp.status_code == 302
    assert resp.url == reverse("merchant_portal:login_verify")
    assert OTPVerification.objects.filter(phone_number=phone, is_used=False).exists()


def test_ensure_owner_staff_is_idempotent(merchant_owner):
    staff1 = services.ensure_owner_staff(merchant_owner)
    staff2 = services.ensure_owner_staff(merchant_owner)
    assert staff1.pk == staff2.pk
    assert staff1.role == "owner"
    assert MerchantStaff.objects.filter(merchant=merchant_owner).count() == 1


def test_owner_login_via_otp_grants_dashboard_access(client, merchant_owner):
    phone = merchant_owner.user.phone_number
    code = _login_with_otp(client, phone)
    resp = client.post(reverse("merchant_portal:login_verify"), {"code": code})
    assert resp.status_code == 302
    assert resp.url == reverse("merchant_portal:dashboard")
    assert MerchantStaff.objects.filter(merchant=merchant_owner, role="owner").exists()

    dashboard = client.get(reverse("merchant_portal:dashboard"))
    assert dashboard.status_code == 200
    assert merchant_owner.business_name in dashboard.content.decode()


def test_non_merchant_phone_is_rejected(client, user_factory):
    user = user_factory("+393000000011")
    code = _login_with_otp(client, user.phone_number)
    resp = client.post(reverse("merchant_portal:login_verify"), {"code": code})
    assert resp.status_code == 200  # ri-renderizza il form con l'errore
    assert not MerchantStaff.objects.filter(user=user).exists()


def test_invite_and_remove_cashier(merchant_owner):
    staff = services.invite_cashier(merchant_owner, "+393000000012")
    assert staff.role == "cashier"
    with pytest.raises(ValueError):
        services.invite_cashier(merchant_owner, "+393000000012")
    assert services.remove_cashier(merchant_owner, staff.id)
    assert not MerchantStaff.objects.filter(id=staff.id).exists()


def test_cashier_cannot_access_wallet(client, merchant_owner):
    cashier_staff = services.invite_cashier(merchant_owner, "+393000000013")
    code = _login_with_otp(client, cashier_staff.user.phone_number)
    client.post(reverse("merchant_portal:login_verify"), {"code": code})

    resp = client.get(reverse("merchant_portal:wallet"))
    assert resp.status_code == 302  # owner_only: respinto al login


def test_flash_offer_create_and_deactivate(client, merchant_owner):
    code = _login_with_otp(client, merchant_owner.user.phone_number)
    client.post(reverse("merchant_portal:login_verify"), {"code": code})

    from apps.wallet.models import MerchantWallet

    MerchantWallet.objects.create(merchant=merchant_owner.user, balance=Decimal("50.00"))
    resp = client.post(reverse("merchant_portal:flash_offers"), {
        "title": "Aperitivo", "offer_type": "percentage", "offer_value": "20", "duration_minutes": "30",
    })
    assert resp.status_code == 302
    offer = merchant_owner.flash_offers.get()
    assert offer.title == "Aperitivo"

    resp = client.post(reverse("merchant_portal:flash_offer_deactivate", args=[offer.id]))
    assert resp.status_code == 302
    offer.refresh_from_db()
    assert not offer.is_active


def test_self_registration_flow_creates_pending_merchant(client):
    from apps.merchant_portal.views import REGISTER_OTP_SESSION_KEY

    phone = "+393000000030"
    code = issue_otp(phone)
    session = client.session
    session[REGISTER_OTP_SESSION_KEY] = phone
    session.save()

    resp = client.post(reverse("merchant_portal:register_verify"), {"code": code})
    assert resp.status_code == 302
    assert resp.url == reverse("merchant_portal:register_details")

    resp = client.post(reverse("merchant_portal:register_details"), {
        "business_name": "Trattoria Nuova", "category": "restaurant", "address": "Via Roma 1, Alba",
    })
    assert resp.status_code == 302
    assert resp.url == reverse("merchant_portal:dashboard")

    mp = MerchantProfile.objects.get(business_name="Trattoria Nuova")
    assert mp.onboarding_status == "pending"
    assert MerchantStaff.objects.filter(merchant=mp, role="owner").exists()

    dashboard = client.get(reverse("merchant_portal:dashboard"))
    assert dashboard.status_code == 200


def test_register_details_rejects_duplicate_phone(client, merchant_owner):
    from apps.merchant_portal.views import REGISTER_VERIFIED_SESSION_KEY

    session = client.session
    session[REGISTER_VERIFIED_SESSION_KEY] = merchant_owner.user.phone_number
    session.save()

    resp = client.post(reverse("merchant_portal:register_details"), {
        "business_name": "Doppione", "category": "bar", "address": "Via Test",
    })
    assert resp.status_code == 200
    assert not MerchantProfile.objects.filter(business_name="Doppione").exists()
