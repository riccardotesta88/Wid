import pytest
from django.test import override_settings
from django.urls import reverse

from apps.notifications.models_and_views import TelegramLink
from apps.notifications.otp_channels import send_otp_via_telegram

pytestmark = pytest.mark.django_db


def test_send_otp_via_telegram_without_link_returns_false():
    assert send_otp_via_telegram("+393000000099", "123456") is False


@override_settings(TELEGRAM_BOT_TOKEN="test-token", TELEGRAM_WEBHOOK_SECRET="secret123")
def test_webhook_rejects_wrong_secret(client):
    resp = client.post(
        reverse("api_v1:notifications:telegram_webhook", args=["wrong"]),
        data={"message": {"chat": {"id": 42}, "contact": {"phone_number": "+393000000099"}}},
        content_type="application/json",
    )
    assert resp.status_code == 404
    assert not TelegramLink.objects.filter(phone_number="+393000000099").exists()


@override_settings(TELEGRAM_BOT_TOKEN="test-token", TELEGRAM_WEBHOOK_SECRET="secret123")
def test_webhook_links_phone_on_contact_share(client, monkeypatch):
    monkeypatch.setattr("apps.notifications.models_and_views._telegram_send_raw", lambda *a, **k: True)
    resp = client.post(
        reverse("api_v1:notifications:telegram_webhook", args=["secret123"]),
        data={"message": {"chat": {"id": 42}, "contact": {"phone_number": "+393000000099"}}},
        content_type="application/json",
    )
    assert resp.status_code == 200
    link = TelegramLink.objects.get(phone_number="+393000000099")
    assert link.chat_id == 42
    assert send_otp_via_telegram("+393000000099", "123456") is True
