"""
wid — Merchant Portal: staff del locale (owner/cashier) per l'accesso web.

Il titolare (MerchantProfile.user) ha sempre un MerchantStaff con ruolo "owner",
creato automaticamente all'onboarding (apps.merchant_portal.services.ensure_owner_staff).
I cassieri sono account separati (identità via OTP, come gli utenti consumer)
associati al locale con ruolo "cashier": vedono solo QR e offerte lampo.
"""
import uuid

from django.conf import settings
from django.db import models


class MerchantStaff(models.Model):
    ROLE_CHOICES = [("owner", "Titolare"), ("cashier", "Cassiere")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.ForeignKey("merchant.MerchantProfile", on_delete=models.CASCADE, related_name="staff")
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="merchant_staff")
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default="cashier")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "merchant_staff"
        verbose_name_plural = "Merchant staff"

    def __str__(self):
        return f"{self.get_role_display()} · {self.merchant.business_name}"

    @property
    def is_owner(self) -> bool:
        return self.role == "owner"
