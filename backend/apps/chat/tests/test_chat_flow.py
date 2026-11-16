from datetime import timedelta

import pytest
from django.utils import timezone

from apps.chat import services
from apps.chat.models import ChatSession, EncounterHistory
from apps.radar.models import RadarSession

pytestmark = pytest.mark.django_db


@pytest.fixture
def session(user_factory, tags):
    a = user_factory("+392000000001", tags[:4])
    b = user_factory("+392000000002", tags[:4])
    rs = RadarSession.objects.create(
        user_a=a, user_b=b, intent="dating", affinity_score=1.0,
        shared_tag_ids=[str(t.id) for t in tags[:4]], status="matched", expires_at=timezone.now(),
    )
    return services.open_session(rs), a, b


def test_message_limits_and_score(session, client_for):
    s, a, b = session
    url = f"/api/v1/chat/session/{s.id}/send/"
    assert client_for(a).post(url, {"content": "x" * 161}, format="json").status_code == 400
    r = client_for(a).post(url, {"content": "ciao"}, format="json")  # < 10 car: non vale per lo score
    assert r.status_code == 200 and r.data["connection_score"] == 0
    r = client_for(a).post(url, {"content": "ciao, come va stasera?"}, format="json")
    assert r.data["connection_score"] == 2


def test_audio_event_and_layer_progression(session, client_for):
    s, a, b = session
    c = client_for(a)
    url = f"/api/v1/chat/session/{s.id}/event/"
    assert c.post(url, {"type": "audio", "seconds": 25}, format="json").status_code == 400
    c.post(url, {"type": "audio", "seconds": 2}, format="json")      # troppo corto: non vale
    r = c.post(url, {"type": "audio", "seconds": 5}, format="json")
    assert r.data["connection_score"] == 3 and r.data["unlock_level"] == 1
    r = c.post(f"/api/v1/chat/session/{s.id}/ble-update/", {"minutes": 17}, format="json")
    assert r.data["connection_score"] == 20 and r.data["unlock_level"] == 2 and r.data["layer_changed"]


def test_layer4_needs_mutual_consent(session, client_for):
    s, a, b = session
    client_for(a).post(f"/api/v1/chat/session/{s.id}/ble-update/", {"minutes": 60}, format="json")
    r = client_for(a).post(f"/api/v1/chat/session/{s.id}/layer4-consent/")
    assert r.data == {"unlock_level": 3, "mutual": False}
    r = client_for(b).post(f"/api/v1/chat/session/{s.id}/layer4-consent/")
    assert r.data == {"unlock_level": 4, "mutual": True}


def test_encounter_created_only_when_both_wrote(session, client_for):
    s, a, b = session
    client_for(a).post(f"/api/v1/chat/session/{s.id}/send/", {"content": "prima volta qui?"}, format="json")
    assert EncounterHistory.objects.count() == 0
    client_for(b).post(f"/api/v1/chat/session/{s.id}/send/", {"content": "sì, e tu?"}, format="json")
    assert EncounterHistory.objects.count() == 2
    r = client_for(a).get("/api/v1/chat/encounters/")
    assert r.data["count"] == 1 and r.data["encounters"][0]["nickname"] == b.profile.nickname


def test_other_user_info_depends_on_layer(session, client_for):
    s, a, b = session
    b.profile.bio = "amo il Barolo"
    b.profile.save()
    data = client_for(a).get(f"/api/v1/chat/session/{s.id}/").data["other_user"]
    assert "bio" not in data and data["blur_sigma"] == 24
    client_for(a).post(f"/api/v1/chat/session/{s.id}/ble-update/", {"minutes": 25}, format="json")
    data = client_for(a).get(f"/api/v1/chat/session/{s.id}/").data["other_user"]
    assert data["bio"] == "amo il Barolo" and "age" not in data


def test_wipe_removes_history_and_is_irreversible(session, client_for):
    s, a, b = session
    client_for(a).post(f"/api/v1/chat/session/{s.id}/send/", {"content": "messaggio valido"}, format="json")
    client_for(b).post(f"/api/v1/chat/session/{s.id}/send/", {"content": "messaggio valido"}, format="json")
    assert client_for(b).delete(f"/api/v1/chat/session/{s.id}/wipe/").status_code == 200
    s.refresh_from_db()
    assert s.status == "wiped" and EncounterHistory.objects.count() == 0
    assert client_for(a).post(f"/api/v1/chat/session/{s.id}/send/", {"content": "ci sei ancora?"}, format="json").status_code == 404


def test_rolling_timeout_archives_then_purges(session):
    s, a, b = session
    ChatSession.objects.filter(id=s.id).update(expires_at=timezone.now() - timedelta(minutes=1))
    assert services.expire_inactive_sessions() == 1
    s.refresh_from_db()
    assert s.status == "archived" and s.archive_expires_at > timezone.now()
    ChatSession.objects.filter(id=s.id).update(archive_expires_at=timezone.now() - timedelta(minutes=1))
    assert services.purge_expired_archives() == 1


def test_block_closes_active_session(session, client_for):
    s, a, b = session
    client_for(a).post("/api/v1/users/block/", {"user_id": str(b.id)}, format="json")
    s.refresh_from_db()
    assert s.status == "closed"
