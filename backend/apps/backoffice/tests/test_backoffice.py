import pyotp
import pytest
from django.urls import reverse

from apps.backoffice import services
from apps.backoffice.models import AdminAuditLog, GdprRequest, StaffProfile
from apps.users.models import Profile, User

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff_user(user_factory):
    user = user_factory("+393000000020")
    user.set_password("super-secret-pw")
    user.save(update_fields=["password"])
    StaffProfile.objects.create(user=user, role="superadmin")
    return user


def test_mask_phone():
    assert services.mask_phone("+393331234567") == "**********567"
    assert services.mask_phone("") == "***"


def test_log_action_requires_reason(staff_user):
    with pytest.raises(ValueError):
        services.log_action(staff_user, "merchant_approve", "   ")
    log = services.log_action(staff_user, "merchant_approve", "Documenti verificati", target_type="merchant", target_id="abc")
    assert isinstance(log, AdminAuditLog)
    assert log.reason == "Documenti verificati"


def test_login_requires_totp_before_dashboard(client, staff_user):
    resp = client.post(reverse("backoffice:login"), {"phone_number": staff_user.phone_number, "password": "super-secret-pw"})
    assert resp.status_code == 302
    assert resp.url == reverse("backoffice:totp_setup")

    dashboard = client.get(reverse("backoffice:dashboard"))
    assert dashboard.status_code == 302
    assert dashboard.url == reverse("backoffice:totp_setup")


def test_totp_setup_then_dashboard_access(client, staff_user):
    client.post(reverse("backoffice:login"), {"phone_number": staff_user.phone_number, "password": "super-secret-pw"})
    client.get(reverse("backoffice:totp_setup"))  # genera il secret
    staff = StaffProfile.objects.get(user=staff_user)
    code = pyotp.totp.TOTP(staff.totp_secret).now()

    resp = client.post(reverse("backoffice:totp_setup"), {"code": code})
    assert resp.status_code == 302
    assert resp.url == reverse("backoffice:dashboard")

    dashboard = client.get(reverse("backoffice:dashboard"))
    assert dashboard.status_code == 200


def test_kanon_hides_small_counts():
    assert services.kanon(3, 3) is None
    assert services.kanon(5, 5) == 5


def _authed_staff_client(client, staff_user):
    client.post(reverse("backoffice:login"), {"phone_number": staff_user.phone_number, "password": "super-secret-pw"})
    client.get(reverse("backoffice:totp_setup"))
    staff = StaffProfile.objects.get(user=staff_user)
    code = pyotp.totp.TOTP(staff.totp_secret).now()
    client.post(reverse("backoffice:totp_setup"), {"code": code})
    return client


def test_components_view_shows_live_status(client, staff_user):
    _authed_staff_client(client, staff_user)
    resp = client.get(reverse("backoffice:components"))
    assert resp.status_code == 200
    assert "Infrastruttura" in resp.content.decode()


def test_tunnel_view_shows_lan_ip_and_allowed_hosts(client, staff_user):
    _authed_staff_client(client, staff_user)
    resp = client.get(reverse("backoffice:tunnel"))
    assert resp.status_code == 200
    body = resp.content.decode()
    assert "ALLOWED_HOSTS" in body
    assert "rete locale" in body


def test_tags_view_create_and_toggle(client, staff_user, tags):
    _authed_staff_client(client, staff_user)
    cat = tags[0].category

    resp = client.post(reverse("backoffice:tags"), {
        "action": "create_tag", "category_id": cat.id, "name": "Tag Prova", "emoji": "", "reason": "Test",
    })
    assert resp.status_code == 302
    from apps.users.models import Tag

    new_tag = Tag.objects.get(slug="tag-prova")
    assert new_tag.category_id == cat.id

    resp = client.post(reverse("backoffice:tags"), {
        "action": "toggle_tag", "tag_id": new_tag.id, "reason": "Test",
    })
    assert resp.status_code == 302
    new_tag.refresh_from_db()
    assert not new_tag.is_active


def test_gdpr_erasure_deletes_account(user_factory, staff_user):
    target = user_factory("+393000000021")
    req = GdprRequest.objects.create(user=target, request_type="erasure")

    services.log_action(staff_user, "gdpr_erasure_fulfilled", "Richiesta art.17 verificata", target_type="gdpr_request", target_id=req.id)
    from apps.users.services import delete_account

    delete_account(target)
    assert not Profile.objects.filter(user_id=target.id).exists()


def _matching_payload(**overrides):
    payload = {
        "affinity_threshold": "0.60", "tags_min_per_user": 3, "tags_max_per_user": 8,
        "score_weight_ble_minute": 1, "score_weight_text": 2, "score_weight_audio": 3,
        "layer1_threshold": 0, "layer2_threshold": 20, "layer3_threshold": 60, "layer4_threshold": 60,
        "reason": "Calibrazione pilota",
    }
    payload.update(overrides)
    return payload


def test_matching_config_view_requires_reason(client, staff_user):
    _authed_staff_client(client, staff_user)
    resp = client.post(reverse("backoffice:matching_config"), _matching_payload(reason=""))
    assert resp.status_code == 302
    from apps.radar.models import MatchingConfig

    assert MatchingConfig.current().affinity_threshold == MatchingConfig._meta.get_field("affinity_threshold").default


def test_matching_config_view_updates_and_logs(client, staff_user):
    _authed_staff_client(client, staff_user)
    resp = client.post(reverse("backoffice:matching_config"), _matching_payload(affinity_threshold="0.75", layer2_threshold=25))
    assert resp.status_code == 302

    from apps.radar.models import MatchingConfig

    cfg = MatchingConfig.current()
    assert str(cfg.affinity_threshold) == "0.75"
    assert cfg.layer2_threshold == 25
    assert AdminAuditLog.objects.filter(action="matching_config_update").exists()


def test_matching_config_view_rejects_bad_layer_order(client, staff_user):
    _authed_staff_client(client, staff_user)
    resp = client.post(reverse("backoffice:matching_config"), _matching_payload(layer1_threshold=50, layer2_threshold=10))
    assert resp.status_code == 302
    from apps.radar.models import MatchingConfig

    cfg = MatchingConfig.current()
    assert cfg.layer1_threshold == 0  # non modificato: richiesta scartata


def test_usage_reports_view_is_k_anonymous(client, staff_user):
    _authed_staff_client(client, staff_user)
    resp = client.get(reverse("backoffice:usage_reports"))
    assert resp.status_code == 200
    assert "Reportistica" in resp.content.decode()

    from apps.backoffice.services import usage_report

    report = usage_report()
    # mai esposti in aggregato: genere e "cerco" (art. 9 GDPR) — non devono nemmeno essere tra le chiavi
    assert not any("gender" in k or "seeking" in k for k in report)


def test_help_view_links_presentation(client, staff_user):
    _authed_staff_client(client, staff_user)
    resp = client.get(reverse("backoffice:help"))
    assert resp.status_code == 200
    assert "presentations/wid-pitch.html" in resp.content.decode()


def test_admins_view_create_shows_temp_password_once(client, staff_user):
    _authed_staff_client(client, staff_user)
    resp = client.post(reverse("backoffice:admins"), {
        "action": "create", "phone_number": "+393000000099", "role": "moderator", "reason": "Nuovo moderatore",
    })
    assert resp.status_code == 200
    assert "Password temporanea" in resp.content.decode()

    from apps.users.models import User

    new_user = User.objects.get(phone_number="+393000000099")
    assert new_user.staff_profile.role == "moderator"
    assert AdminAuditLog.objects.filter(action="staff_create").exists()


def test_admins_view_cannot_deactivate_last_superadmin(client, staff_user):
    _authed_staff_client(client, staff_user)
    staff = StaffProfile.objects.get(user=staff_user)
    resp = client.post(reverse("backoffice:admins"), {
        "action": "toggle_active", "staff_id": staff.pk, "reason": "Test",
    })
    assert resp.status_code == 302
    staff.refresh_from_db()
    assert staff.is_active  # non disattivato: era l'ultimo superadmin attivo


def test_admins_view_reset_totp(client, staff_user):
    _authed_staff_client(client, staff_user)
    staff = StaffProfile.objects.get(user=staff_user)
    assert staff.totp_enabled
    client.post(reverse("backoffice:admins"), {"action": "reset_totp", "staff_id": staff.pk, "reason": "Dispositivo perso"})
    staff.refresh_from_db()
    assert not staff.totp_enabled


def test_merchants_view_manual_create(client, staff_user):
    _authed_staff_client(client, staff_user)
    resp = client.post(reverse("backoffice:merchants"), {
        "action": "create", "phone_number": "+393000000040", "business_name": "Bar Manuale",
        "category": "bar", "address": "Via Test 9", "reason": "Onboarding telefonico",
    })
    assert resp.status_code == 302

    from apps.merchant.models import MerchantProfile

    mp = MerchantProfile.objects.get(business_name="Bar Manuale")
    assert mp.onboarding_status == "pending"
    assert AdminAuditLog.objects.filter(action="merchant_create").exists()


def test_users_view_search_and_toggle_active(client, staff_user, user_factory):
    _authed_staff_client(client, staff_user)
    target = user_factory("+393000000060")

    resp = client.get(reverse("backoffice:users"), {"q": "0060"})
    assert resp.status_code == 200
    assert target.profile.nickname in resp.content.decode()

    resp = client.post(reverse("backoffice:users"), {
        "action": "toggle_active", "profile_id": target.profile.id, "new_status": "none", "reason": "Richiesta utente",
    })
    assert resp.status_code == 302
    target.refresh_from_db()
    assert target.is_active is False
    assert AdminAuditLog.objects.filter(action="app_user_toggle_active").exists()


def test_users_view_create_client_and_merchant(client, staff_user):
    _authed_staff_client(client, staff_user)

    resp = client.post(reverse("backoffice:users"), {
        "action": "create_client", "phone_number": "+393000000070", "reason": "Richiesta telefonica",
    })
    assert resp.status_code == 302
    client_user = User.objects.get(phone_number="+393000000070")
    assert client_user.profile.nickname.startswith("wid_")
    assert AdminAuditLog.objects.filter(action="app_user_create_client").exists()

    resp = client.post(reverse("backoffice:users"), {
        "action": "create_merchant", "phone_number": "+393000000071", "business_name": "Bar Nuovo",
        "category": "bar", "address": "Via Test 1", "reason": "Onboarding telefonico",
    })
    assert resp.status_code == 302
    from apps.merchant.models import MerchantProfile

    assert MerchantProfile.objects.filter(business_name="Bar Nuovo").exists()
    assert AdminAuditLog.objects.filter(action="app_user_create_merchant").exists()


def test_users_view_reset_access_blacklists_refresh_tokens(client, staff_user, user_factory):
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
    from rest_framework_simplejwt.tokens import RefreshToken

    _authed_staff_client(client, staff_user)
    target = user_factory("+393000000072")
    refresh = RefreshToken.for_user(target)
    outstanding = OutstandingToken.objects.get(jti=refresh["jti"])
    assert not BlacklistedToken.objects.filter(token=outstanding).exists()

    resp = client.post(reverse("backoffice:users"), {
        "action": "reset_access", "profile_id": target.profile.id, "reason": "Richiesta utente",
    })
    assert resp.status_code == 302
    assert BlacklistedToken.objects.filter(token=outstanding).exists()
    assert AdminAuditLog.objects.filter(action="app_user_reset_access").exists()


def test_users_view_shows_social_provider(client, staff_user):
    from apps.users.models import SocialAccount

    _authed_staff_client(client, staff_user)
    social_user = User.objects.create(phone_number=None, auth_provider="google")
    Profile.objects.create(user=social_user, nickname="wid_social")
    SocialAccount.objects.create(user=social_user, provider="google", provider_uid="g-1")

    resp = client.get(reverse("backoffice:users"), {"q": "wid_social"})
    assert resp.status_code == 200
    assert "google" in resp.content.decode()
    assert "***" in resp.content.decode()  # telefono assente -> mascherato comunque


def test_merchants_view_update_profile(client, staff_user):
    from django.contrib.gis.geos import Point

    from apps.merchant.models import MerchantProfile

    _authed_staff_client(client, staff_user)
    owner = User.objects.create(phone_number="+393000000041")
    mp = MerchantProfile.objects.create(
        user=owner, business_name="Vecchio nome", category="bar", address="Via Vecchia",
        location=Point(8.2, 44.9, srid=4326),
    )
    resp = client.post(reverse("backoffice:merchants"), {
        "action": "update_profile", "merchant_id": mp.id, "business_name": "Nuovo nome",
        "category": "restaurant", "address": "Via Nuova", "phone": "", "reason": "Correzione anagrafica",
    })
    assert resp.status_code == 302
    mp.refresh_from_db()
    assert mp.business_name == "Nuovo nome" and mp.category == "restaurant"
