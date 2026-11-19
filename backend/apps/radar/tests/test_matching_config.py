from decimal import Decimal

import pytest

from apps.radar.models import MatchingConfig

pytestmark = pytest.mark.django_db


def test_current_creates_singleton_with_v16_defaults():
    cfg = MatchingConfig.current()
    assert cfg.pk == 1
    assert cfg.affinity_threshold == Decimal("0.60")
    assert cfg.tags_min_per_user == 3 and cfg.tags_max_per_user == 8
    assert cfg.layer_thresholds() == {1: 0, 2: 20, 3: 60, 4: 60}


def test_save_always_pins_pk_and_refreshes_cache():
    cfg = MatchingConfig.current()
    cfg.affinity_threshold = Decimal("0.70")
    cfg.save()

    assert MatchingConfig.objects.count() == 1
    assert MatchingConfig.current().affinity_threshold == Decimal("0.70")
