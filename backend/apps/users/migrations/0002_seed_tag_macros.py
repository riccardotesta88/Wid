"""Seed delle 8 macro-categorie V15 (nome, colore bolla radar, peso UI)."""
from django.db import migrations

MACROS = [
    # slug, nome, colore V15, icona lucide, peso UI (solo ordinamento), ordine
    ("musica", "Musica", "#FF6B9D", "music", "1.50", 1),
    ("cibo_drink", "Cibo & Drink", "#FFB347", "utensils", "1.30", 2),
    ("cultura_arte", "Cultura & Arte", "#7FDBFF", "palette", "1.10", 3),
    ("sport_outdoor", "Sport & Outdoor", "#39D353", "mountain", "1.20", 4),
    ("tech_creativita", "Tech & Creatività", "#00CED1", "cpu", "1.00", 5),
    ("nightlife_sociale", "Nightlife & Sociale", "#FF4757", "party-popper", "0.90", 6),
    ("viaggi_lifestyle", "Viaggi & Lifestyle", "#FFA502", "plane", "1.20", 7),
    ("interessi_locali", "Interessi Locali", "#A29BFE", "map-pin", "1.00", 8),
]


def seed(apps, schema_editor):
    TagMacro = apps.get_model("users", "TagMacro")
    for slug, name, color, icon, weight, order in MACROS:
        TagMacro.objects.update_or_create(
            slug=slug, defaults={"name": name, "color_hex": color, "icon_name": icon, "ui_weight": weight, "sort_order": order}
        )


def unseed(apps, schema_editor):
    apps.get_model("users", "TagMacro").objects.filter(slug__in=[m[0] for m in MACROS]).delete()


class Migration(migrations.Migration):
    dependencies = [("users", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
