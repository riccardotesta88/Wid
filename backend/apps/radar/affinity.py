"""
AntiTinder — Affinity Engine
Calcola l'indice di affinità tra due profili basandosi sui vettori dei tag.
Design: Jaccard Similarity + peso per categoria
"""

import logging
from typing import List
from uuid import UUID
from apps.users.models import Tag

logger = logging.getLogger("apps")

# Pesi per categoria — alcune affinità valgono di più
CATEGORY_WEIGHTS = {
    "music":   1.5,
    "food":    1.3,
    "sport":   1.2,
    "travel":  1.2,
    "art":     1.1,
    "tech":    1.0,
    "cinema":  1.0,
    "social":  0.9,
    "other":   0.8,
}


def calculate_affinity(tags_a: List[UUID], tags_b: List[UUID]) -> tuple[float, List[UUID]]:
    """
    Calcola l'indice di affinità tra due utenti.

    Args:
        tags_a: Lista UUID dei tag dell'utente A
        tags_b: Lista UUID dei tag dell'utente B

    Returns:
        tuple: (affinity_score float 0-1, shared_tag_ids list)
    """
    set_a = set(str(t) for t in tags_a)
    set_b = set(str(t) for t in tags_b)

    if not set_a or not set_b:
        return 0.0, []

    shared_ids = set_a & set_b
    union_ids = set_a | set_b

    if not shared_ids:
        return 0.0, []

    # Jaccard base
    jaccard = len(shared_ids) / len(union_ids)

    # Boost per tag in categorie ad alto peso
    try:
        shared_tags = Tag.objects.filter(id__in=shared_ids)
        weighted_sum = sum(
            CATEGORY_WEIGHTS.get(tag.category, 1.0)
            for tag in shared_tags
        )
        weight_avg = weighted_sum / len(shared_ids) if shared_ids else 1.0
    except Exception as e:
        logger.warning(f"Affinity weight calculation error: {e}")
        weight_avg = 1.0

    # Score finale (normalizzato tra 0 e 1)
    affinity_score = min(1.0, jaccard * weight_avg)

    logger.debug(
        f"Affinity: {len(shared_ids)} tag comuni / {len(union_ids)} totali "
        f"= Jaccard {jaccard:.2f} * peso {weight_avg:.2f} = {affinity_score:.2f}"
    )

    return round(affinity_score, 4), [UUID(sid) for sid in shared_ids]


def get_top_shared_tags(shared_tag_ids: List[UUID], limit: int = 5) -> list:
    """
    Restituisce i tag condivisi più significativi da mostrare nella nuvola UI.
    Ordinati per peso categoria decrescente.
    """
    tags = Tag.objects.filter(id__in=shared_tag_ids)
    sorted_tags = sorted(
        tags,
        key=lambda t: CATEGORY_WEIGHTS.get(t.category, 1.0),
        reverse=True
    )
    return [
        {
            "id": str(t.id),
            "name": t.name,
            "display_name": t.display_name,
            "emoji": t.emoji,
            "category": t.category,
        }
        for t in sorted_tags[:limit]
    ]
