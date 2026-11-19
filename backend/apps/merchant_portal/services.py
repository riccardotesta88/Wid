"""
wid — Servizi del portale merchant. Nessuna regola di business duplicata qui:
le view chiamano questi helper e, per le azioni di dominio (coupon, offerte,
wallet), gli stessi services di apps.merchant / apps.wallet usati dalle API.
"""
from django.db import transaction

from apps.merchant.models import MerchantProfile
from apps.users.models import User
from apps.users.services import get_or_create_user

from .models import MerchantStaff


def get_staff_for_user(user: User) -> MerchantStaff | None:
    return MerchantStaff.objects.select_related("merchant").filter(user=user).first()


@transaction.atomic
def ensure_owner_staff(merchant: MerchantProfile) -> MerchantStaff:
    """Il titolare ha sempre accesso owner al proprio locale (idempotente)."""
    staff, _ = MerchantStaff.objects.get_or_create(
        merchant=merchant, user=merchant.user, defaults={"role": "owner"}
    )
    return staff


@transaction.atomic
def invite_cashier(merchant: MerchantProfile, phone_number: str) -> MerchantStaff:
    from apps.users.services import normalize_phone

    phone = normalize_phone(phone_number)
    user, _ = get_or_create_user(phone)
    if user.pk == merchant.user_id:
        raise ValueError("Il titolare ha già accesso come owner.")
    staff, created = MerchantStaff.objects.get_or_create(
        merchant=merchant, user=user, defaults={"role": "cashier"}
    )
    if not created:
        raise ValueError("Questo numero è già un collaboratore del locale.")
    return staff


def remove_cashier(merchant: MerchantProfile, staff_id: str) -> bool:
    deleted, _ = MerchantStaff.objects.filter(id=staff_id, merchant=merchant, role="cashier").delete()
    return deleted > 0
