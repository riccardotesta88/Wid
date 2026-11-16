"""python manage.py load_tags_draft — carica i tag di BOZZA (solo sviluppo/demo)."""
import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.utils.text import slugify

from apps.users.models import Tag, TagCategory, TagMacro


class Command(BaseCommand):
    help = "Carica l'elenco di tag di bozza (non definitivo) per sviluppo e demo."

    def handle(self, *args, **options):
        data = json.loads((Path(__file__).resolve().parents[2] / "fixtures" / "tags_bozza.json").read_text())
        created = 0
        for macro_slug, categories in data["categorie"].items():
            macro = TagMacro.objects.get(slug=macro_slug)
            for cat_slug, names in categories.items():
                category, _ = TagCategory.objects.get_or_create(
                    slug=f"{macro_slug}-{cat_slug}", defaults={"macro": macro, "name": cat_slug.capitalize()}
                )
                for name in names:
                    _, was_created = Tag.objects.get_or_create(slug=slugify(name), defaults={"category": category, "name": name})
                    created += int(was_created)
        self.stdout.write(self.style.SUCCESS(f"Tag di bozza caricati: {created} nuovi"))
