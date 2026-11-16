"""
wid — Motore di affinità (logica ibrida V16, ADR-0001).

- La soglia di match usa il Jaccard PURO sui tag: |A ∩ B| / |A ∪ B| >= 0.60.
- I pesi delle macro-categorie (TagMacro.ui_weight) NON toccano la soglia:
  servono solo a ordinare i tag condivisi mostrati nella nuvola UI.

calculate_affinity / rank_shared_tags sono pure (nessuna query) e testabili da sole.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

from django.conf import settings


@dataclass(frozen=True)
class AffinityResult:
    jaccard: float                 # 0..1, arrotondato a 4 decimali
    shared_tag_ids: frozenset[str]
    passes_threshold: bool


def calculate_affinity(tags_a: Iterable[object], tags_b: Iterable[object], threshold: float | None = None) -> AffinityResult:
    if threshold is None:
        threshold = settings.BLE_AFFINITY_THRESHOLD
    set_a = {str(t) for t in tags_a}
    set_b = {str(t) for t in tags_b}
    if not set_a or not set_b:
        return AffinityResult(0.0, frozenset(), False)
    shared = set_a & set_b
    jaccard = len(shared) / len(set_a | set_b)
    # confronto sul valore esatto (non arrotondato) per non creare falsi positivi
    return AffinityResult(round(jaccard, 4), frozenset(shared), jaccard >= threshold)


def rank_shared_tags(tags: Sequence[Mapping[str, object]], limit: int = 5) -> list[Mapping[str, object]]:
    """Ordina per peso macro decrescente, poi per nome. Ogni tag ha 'name' e 'ui_weight'."""
    return sorted(tags, key=lambda t: (-float(t.get("ui_weight", 1) or 1), str(t.get("name", ""))))[:limit]


def get_top_shared_tags(shared_tag_ids: Iterable[object], limit: int = 5) -> list[dict]:
    """Versione API: legge i tag condivisi e restituisce i top N per la nuvola UI."""
    from apps.users.models import Tag

    tags = Tag.objects.filter(id__in=[str(t) for t in shared_tag_ids]).select_related("category__macro")
    payload = [
        {
            "id": str(t.id),
            "slug": t.slug,
            "name": t.name,
            "emoji": t.emoji,
            "macro": t.category.macro.slug,
            "color_hex": t.category.macro.color_hex,
            "ui_weight": float(t.category.macro.ui_weight),
        }
        for t in tags
    ]
    ranked = rank_shared_tags(payload, limit)
    for item in ranked:
        item.pop("ui_weight", None)
    return list(ranked)
