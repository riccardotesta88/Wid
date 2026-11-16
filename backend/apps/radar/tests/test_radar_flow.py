from datetime import timedelta

import pytest
from django.utils import timezone

from apps.radar import registry
from apps.radar.models import RadarSession
from apps.users.models import Block

pytestmark = pytest.mark.django_db


def _handshake(client, uuids, rssi=None):
    return client.post("/api/v1/radar/handshake/", {"detected_uuids": uuids, "rssi_map": rssi or {}}, format="json")


@pytest.fixture
def pair(user_factory, tags):
    a = user_factory("+391000000001", tags[:4])
    b = user_factory("+391000000002", tags[:3] + [tags[4]])  # 3/5 = 0.60
    uuid_b, _ = registry.rotate_uuid(b.id)
    registry.rotate_uuid(a.id)
    return a, b, uuid_b


def test_match_when_affinity_and_intent_ok(pair, client_for):
    a, b, uuid_b = pair
    r = _handshake(client_for(a), [uuid_b])
    assert r.status_code == 200 and len(r.data["matches"]) == 1
    s = RadarSession.objects.get()
    assert s.affinity_score == 0.6 and s.intent == "dating"
    assert (s.expires_at - s.created_at) <= timedelta(seconds=61)


def test_different_intent_is_silent(pair, client_for):
    a, b, uuid_b = pair
    b.profile.intent_mode = "networking"
    b.profile.save()
    assert _handshake(client_for(a), [uuid_b]).data["matches"] == []


def test_block_filters_before_everything(pair, client_for):
    a, b, uuid_b = pair
    Block.objects.create(blocker=b, blocked=a)
    assert _handshake(client_for(a), [uuid_b]).data["matches"] == []


def test_low_affinity_is_silent(user_factory, tags, client_for):
    a = user_factory("+391000000003", tags[:4])
    b = user_factory("+391000000004", tags[3:7])
    uuid_b, _ = registry.rotate_uuid(b.id)
    assert _handshake(client_for(a), [uuid_b]).data["matches"] == []


def test_dating_prefs_filter_only_with_mutual_consent(pair, client_for):
    a, b, uuid_b = pair
    now = timezone.now()
    for p, g, s in ((a.profile, "M", "F"), (b.profile, "M", "F")):  # entrambi cercano donne, entrambi uomini
        p.gender, p.seeking, p.dating_prefs_consent_at = g, s, now
        p.save()
    assert _handshake(client_for(a), [uuid_b]).data["matches"] == []
    b.profile.dating_prefs_consent_at = None  # senza consenso di B il filtro non si applica
    b.profile.save()
    assert len(_handshake(client_for(a), [uuid_b]).data["matches"]) == 1


def test_monitored_user_range_reduced(pair, client_for):
    a, b, uuid_b = pair
    b.profile.ban_status = "monitored"
    b.profile.save()
    # -80 dBm ≈ 6.9 m (dentro 15 m) ; -95 dBm ≈ 27.5 m (fuori 15 m)
    assert _handshake(client_for(a), [uuid_b], {uuid_b: -95}).data["matches"] == []
    assert len(_handshake(client_for(a), [uuid_b], {uuid_b: -80}).data["matches"]) == 1


def test_expired_uuid_is_ignored(pair, client_for):
    a, b, uuid_b = pair
    registry.forget_user(b.id)
    assert _handshake(client_for(a), [uuid_b]).data["matches"] == []


def test_tap_flow_requires_the_other_user(pair, client_for):
    a, b, uuid_b = pair
    _handshake(client_for(a), [uuid_b])
    s = RadarSession.objects.get()
    tag = s.shared_tag_ids[0]
    url = f"/api/v1/radar/session/{s.id}/tap/"
    assert client_for(a).post(url, {"tag_id": tag}, format="json").data["status"] == "waiting"
    assert client_for(a).post(url, {"tag_id": tag}, format="json").data["status"] == "waiting"  # bug storico: niente auto-match
    r = client_for(b).post(url, {"tag_id": tag}, format="json")
    assert r.data["status"] == "matched" and r.data["chat_session_id"]


def test_tap_after_timeout_gives_no_rejection(pair, client_for):
    a, b, uuid_b = pair
    _handshake(client_for(a), [uuid_b])
    s = RadarSession.objects.get()
    RadarSession.objects.filter(id=s.id).update(expires_at=timezone.now() - timedelta(seconds=1))
    r = client_for(b).post(f"/api/v1/radar/session/{s.id}/tap/", {"tag_id": s.shared_tag_ids[0]}, format="json")
    assert r.status_code == 410 and r.data == {"status": "expired"}


def test_same_tag_tap_limit(pair, client_for):
    a, b, uuid_b = pair
    _handshake(client_for(a), [uuid_b])
    s = RadarSession.objects.get()
    tag = s.shared_tag_ids[0]
    for _ in range(3):
        registry.register_tag_tap(a.id, tag)
    r = client_for(a).post(f"/api/v1/radar/session/{s.id}/tap/", {"tag_id": tag}, format="json")
    assert r.status_code == 429


def test_gps_position_only_with_radar_on_and_volatile(user_factory, client_for):
    u = user_factory("+391000000009", radar="off")
    assert client_for(u).post("/api/v1/radar/position/", {"lat": 44.9, "lon": 8.2}, format="json").status_code == 409
    u.profile.radar_mode = "passive"
    u.profile.save()
    assert client_for(u).post("/api/v1/radar/position/", {"lat": 44.9, "lon": 8.2}, format="json").status_code == 200
    assert registry.get_position(u.id)["lat"] == 44.9
    client_for(u).post("/api/v1/users/radar/mode/", {"mode": "off"}, format="json")
    assert registry.get_position(u.id) is None  # revoca: cancellazione immediata
