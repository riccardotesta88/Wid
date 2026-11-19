from datetime import date, timedelta
from unittest.mock import patch

import pytest
from rest_framework.test import APIClient

from apps.users.models import OTPVerification, Profile, Report, SocialAccount, User
from apps.users.services import issue_otp, social_login

pytestmark = pytest.mark.django_db


# ── OTP ────────────────────────────────────────────────────────────────────
def test_otp_is_stored_hashed_and_login_creates_profile():
    code = issue_otp("+393331112233")
    otp = OTPVerification.objects.get()
    assert code not in otp.code_hash and len(otp.code_hash) == 64
    r = APIClient().post("/api/v1/users/auth/otp/verify/", {"phone_number": "+39 333 111 2233", "otp_code": code}, format="json")
    assert r.status_code == 200 and r.data["is_new_user"] is True and "access" in r.data
    user = User.objects.get(phone_number="+393331112233")
    assert not user.has_usable_password()
    assert user.profile.nickname.startswith("wid_")


def test_otp_wrong_code_counts_attempts_and_locks():
    code = issue_otp("+393331112233")
    wrong = "000000" if code != "000000" else "111111"
    c = APIClient()
    for _ in range(5):
        c.post("/api/v1/users/auth/otp/verify/", {"phone_number": "+393331112233", "otp_code": wrong}, format="json")
    r = c.post("/api/v1/users/auth/otp/verify/", {"phone_number": "+393331112233", "otp_code": code}, format="json")
    assert r.status_code == 400  # bloccato dopo 5 tentativi


def test_password_login_endpoint_not_exposed():
    assert APIClient().post("/api/v1/auth/token/", {}).status_code == 404


# ── Profilo ────────────────────────────────────────────────────────────────
def test_tags_must_be_between_3_and_8(user_factory, client_for, tags):
    u = user_factory("+390000000001")
    c = client_for(u)
    assert c.put("/api/v1/users/me/", {"tag_ids": [str(tags[0].id)]}, format="json").status_code == 400
    assert c.put("/api/v1/users/me/", {"tag_ids": [str(t.id) for t in tags[:9]]}, format="json").status_code == 400
    assert c.put("/api/v1/users/me/", {"tag_ids": [str(t.id) for t in tags[:3]]}, format="json").status_code == 200


def test_age_gate_rejects_minors(user_factory, client_for):
    u = user_factory("+390000000002", adult=False, radar="off")
    r = client_for(u).put(
        "/api/v1/users/me/",
        {"birth_date": str(date.today() - timedelta(days=365 * 16)), "age_confirmed": True},
        format="json",
    )
    assert r.status_code == 400


def test_radar_requires_adult_and_tags(user_factory, client_for, tags):
    minor = user_factory("+390000000003", tags[:3], adult=False, radar="off")
    assert client_for(minor).post("/api/v1/users/radar/mode/", {"mode": "passive"}, format="json").status_code == 403
    no_tags = user_factory("+390000000004", radar="off")
    assert client_for(no_tags).post("/api/v1/users/radar/mode/", {"mode": "active"}, format="json").status_code == 400
    ok = user_factory("+390000000005", tags[:3], radar="off")
    r = client_for(ok).post("/api/v1/users/radar/mode/", {"mode": "active"}, format="json")
    assert r.status_code == 200 and r.data["radar_mode"] == "active"


def test_dating_prefs_only_with_consent_and_wiped_on_revoke(user_factory, client_for):
    u = user_factory("+390000000006")
    c = client_for(u)
    c.put("/api/v1/users/me/", {"gender": "F", "seeking": "M"}, format="json")
    u.profile.refresh_from_db()
    assert u.profile.gender == "" and u.profile.seeking == ""  # senza consenso non si salvano
    c.put("/api/v1/users/me/", {"gender": "F", "seeking": "M", "dating_prefs_consent": True}, format="json")
    u.profile.refresh_from_db()
    assert u.profile.gender == "F" and u.profile.dating_prefs_consent_at
    c.put("/api/v1/users/me/", {"dating_prefs_consent": False}, format="json")
    u.profile.refresh_from_db()
    assert u.profile.gender == "" and u.profile.seeking == "" and u.profile.dating_prefs_consent_at is None


# ── Minority Report ────────────────────────────────────────────────────────
def test_block_lowers_reputation(user_factory, client_for):
    a, b = user_factory("+390000000010"), user_factory("+390000000011")
    assert client_for(a).post("/api/v1/users/block/", {"user_id": str(b.id)}, format="json").status_code == 200
    b.profile.refresh_from_db()
    assert b.profile.reputation_score == 98


def test_three_independent_reports_suspend(user_factory, client_for):
    target = user_factory("+390000000020")
    for i in range(3):
        reporter = user_factory(f"+39000000003{i}")
        r = client_for(reporter).post(
            "/api/v1/users/report/", {"user_id": str(target.id), "category": "harassment", "context": "chat"}, format="json"
        )
        assert r.status_code == 201
    target.profile.refresh_from_db()
    assert target.profile.ban_status == "suspended" and target.profile.radar_mode == "off"
    assert Report.objects.filter(reported=target).count() == 3


def test_reputation_threshold_monitored_reduces_range(user_factory):
    from apps.users.services import apply_reputation

    u = user_factory("+390000000040")
    for _ in range(5):
        apply_reputation(u, "report")  # 100 - 25 = 75
    p = Profile.objects.get(user=u)
    assert p.reputation_score == 75 and p.ban_status == "monitored" and p.radar_range_meters == 15


def test_suspension_is_not_lifted_automatically(user_factory):
    from apps.users.services import apply_reputation

    u = user_factory("+390000000050")
    Profile.objects.filter(user=u).update(ban_status="suspended", radar_mode="off")
    apply_reputation(u, "clean_week")
    assert Profile.objects.get(user=u).ban_status == "suspended"


# ── Social login (ADR-0011) ─────────────────────────────────────────────────
def test_social_login_creates_user_without_phone():
    with patch("apps.users.services.verify_google_id_token", return_value={"provider_uid": "g-123", "email": "a@b.it"}):
        user, created = social_login("google", "fake-token")
    assert created is True
    assert user.phone_number is None
    assert user.auth_provider == "google"
    assert not user.has_usable_password()
    assert SocialAccount.objects.filter(provider="google", provider_uid="g-123", user=user).exists()
    assert user.profile.nickname.startswith("wid_")


def test_social_login_same_account_returns_existing_user():
    with patch("apps.users.services.verify_apple_id_token", return_value={"provider_uid": "a-456", "email": ""}):
        user1, created1 = social_login("apple", "tok1")
        user2, created2 = social_login("apple", "tok2")
    assert created1 is True and created2 is False
    assert user1.id == user2.id
    assert SocialAccount.objects.filter(provider="apple", provider_uid="a-456").count() == 1


def test_social_login_unsupported_provider_rejected():
    with pytest.raises(ValueError):
        social_login("twitter", "tok")


def test_social_login_view_returns_tokens():
    with patch("apps.users.services.verify_facebook_token", return_value={"provider_uid": "f-789", "email": ""}):
        r = APIClient().post("/api/v1/users/auth/social/", {"provider": "facebook", "token": "tok"}, format="json")
    assert r.status_code == 200
    assert r.data["is_new_user"] is True and "access" in r.data
    assert User.objects.get(auth_provider="facebook").phone_number is None
