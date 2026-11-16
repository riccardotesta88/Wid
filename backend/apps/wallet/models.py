"""
wid — Wallet prepagato del merchant (Piano V16 §5)

Alert sotto €15. A €0: locale nascosto, coupon e CPC sospesi (is_active=False).
"""
import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models


class MerchantWallet(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wallet")
    balance = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    total_deposited = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    total_commissions_paid = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "merchant_wallets"

    def __str__(self):
        return f"Wallet({self.merchant_id}, €{self.balance})"

    @property
    def is_active(self) -> bool:
        return self.balance > Decimal("0.00")

    @property
    def is_low_balance(self) -> bool:
        return self.balance < Decimal(str(settings.WALLET_LOW_BALANCE_ALERT_EUR))


class WalletTransaction(models.Model):
    TYPE_CHOICES = [("deposit", "Deposito"), ("commission", "Commissione"), ("refund", "Rimborso")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    wallet = models.ForeignKey(MerchantWallet, on_delete=models.CASCADE, related_name="transactions")
    transaction_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    balance_before = models.DecimalField(max_digits=10, decimal_places=2)
    balance_after = models.DecimalField(max_digits=10, decimal_places=2)
    coupon_id = models.UUIDField(null=True, blank=True)
    coupon_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    # unique: un PaymentIntent Stripe accredita il wallet una sola volta (webhook idempotente)
    stripe_payment_intent_id = models.CharField(max_length=200, null=True, blank=True, unique=True)
    notes = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "wallet_transactions"
        ordering = ["-created_at"]
