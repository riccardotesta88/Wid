"""Fixture condivise per i test wid."""
from datetime import date, timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from apps.users.models import Profile, Tag, TagCategory, TagMacro, User


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def tags(db):
    macro = TagMacro.objects.get(slug="musica")
    cat = TagCategory.objects.create(macro=macro, slug="musica-test", name="Test")
    food = TagCategory.objects.create(macro=TagMacro.objects.get(slug="cibo_drink"), slug="cibo-test", name="Test")
    out = [Tag.objects.create(category=cat, slug=f"t{i}", name=f"Tag{i}") for i in range(6)]
    out += [Tag.objects.create(category=food, slug=f"f{i}", name=f"Food{i}") for i in range(4)]
    return out


def make_user(phone, tag_list=(), intent="dating", radar="active", adult=True, merchant=False):
    user = User.objects.create_user(phone_number=phone, is_merchant=merchant)
    profile = Profile.objects.create(
        user=user,
        nickname=f"n{phone[-4:]}",
        birth_date=date.today() - timedelta(days=365 * 25) if adult else date.today() - timedelta(days=365 * 16),
        age_verified_at=timezone.now() if adult else None,
        intent_mode=intent,
        radar_mode=radar,
    )
    if tag_list:
        profile.tags.set(tag_list)
    return user


@pytest.fixture
def user_factory(db):
    return make_user


@pytest.fixture
def client_for():
    def _make(user):
        c = APIClient()
        c.force_authenticate(user)
        return c

    return _make
