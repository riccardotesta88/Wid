import uuid

from apps.radar.affinity import calculate_affinity, rank_shared_tags


def test_empty_sets_never_match():
    assert calculate_affinity([], ["a"]).passes_threshold is False
    assert calculate_affinity(["a"], []).jaccard == 0.0


def test_threshold_exact_060_matches():
    r = calculate_affinity(["a", "b", "c", "d"], ["a", "b", "c", "e"])  # 3/5
    assert r.jaccard == 0.6 and r.passes_threshold


def test_just_below_threshold_is_silent():
    r = calculate_affinity(list("abcde"), list("abcdfg"))  # 4/7 = 0.571
    assert not r.passes_threshold


def test_uuid_and_str_equivalent():
    u = uuid.uuid4()
    assert calculate_affinity([u], [str(u)]).jaccard == 1.0


def test_weights_only_order_ui():
    tags = [{"name": "Startup", "ui_weight": 1.0}, {"name": "Techno", "ui_weight": 1.5}, {"name": "Vino", "ui_weight": 1.3}]
    assert [t["name"] for t in rank_shared_tags(tags)] == ["Techno", "Vino", "Startup"]
