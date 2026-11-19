import urllib.error

import pytest
from django.test import override_settings

from apps.notifications.otp_channels import send_otp_via_whatsapp

pytestmark = pytest.mark.django_db


def test_send_otp_via_whatsapp_without_credentials_returns_false():
    assert send_otp_via_whatsapp("+393000000099", "123456") is False


@override_settings(WHATSAPP_ACCESS_TOKEN="test-token", WHATSAPP_PHONE_NUMBER_ID="123456789")
def test_send_otp_via_whatsapp_sends_template_message(monkeypatch):
    captured = {}

    class FakeResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def fake_urlopen(req, timeout=5):
        captured["url"] = req.full_url
        captured["headers"] = dict(req.header_items())
        return FakeResponse()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    assert send_otp_via_whatsapp("+393000000099", "123456") is True
    assert captured["url"].endswith("/123456789/messages")
    assert captured["headers"]["Authorization"] == "Bearer test-token"


@override_settings(WHATSAPP_ACCESS_TOKEN="test-token", WHATSAPP_PHONE_NUMBER_ID="123456789")
def test_send_otp_via_whatsapp_returns_false_on_http_error(monkeypatch):
    def fake_urlopen(req, timeout=5):
        raise urllib.error.HTTPError(req.full_url, 400, "Bad Request", {}, None)

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    assert send_otp_via_whatsapp("+393000000099", "123456") is False
