"""
AntiTinder — Wallet App
Wallet prepagato per Merchant, integrazione Stripe, commissione 15%
"""

import uuid
import stripe
import logging
from decimal import Decimal
from django.db import models, transaction
from django.conf import settings as django_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from django.urls import path

stripe.api_key = django_settings.STRIPE_SECRET_KEY
logger = logging.getLogger("apps")


# ─────────────────────────────────────────────────────────────────────────────
# MODELS
# ─────────────────────────────────────────────────────────────────────────────

class MerchantWallet(models.Model):
    """
    Wallet prepagato del merchant.
    Quando scende sotto €15 → blocco visibilità radar.
    Quando raggiunge €0 → coupon disattivati.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.OneToOneField(
        django_settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wallet"
    )

    balance = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    is_active = models.BooleanField(default=True)   # False = saldo azzerato
    is_blocked = models.BooleanField(default=False)  # True = sotto soglia €15

    total_deposited = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    total_commissions_paid = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "merchant_wallets"

    def __str__(self):
        return f"Wallet({self.merchant}, €{self.balance})"

    def check_and_update_status(self):
        """Aggiorna lo stato in base al saldo."""
        block_threshold = Decimal(str(django_settings.WALLET_BLOCK_THRESHOLD_EUR))
        self.is_blocked = self.balance < block_threshold
        self.is_active = self.balance > Decimal("0.00")
        self.save(update_fields=["is_blocked", "is_active"])


class WalletTransaction(models.Model):
    """Log di ogni transazione del wallet (depositi e commissioni)."""
    TYPE_CHOICES = [
        ("deposit",    "Deposito"),
        ("commission", "Commissione piattaforma (15%)"),
        ("refund",     "Rimborso"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    wallet = models.ForeignKey(MerchantWallet, on_delete=models.CASCADE, related_name="transactions")
    transaction_type = models.CharField(max_length=20, choices=TYPE_CHOICES)

    amount = models.DecimalField(max_digits=10, decimal_places=2)
    balance_before = models.DecimalField(max_digits=10, decimal_places=2)
    balance_after = models.DecimalField(max_digits=10, decimal_places=2)

    # Riferimento coupon (per commissioni)
    coupon_id = models.UUIDField(null=True, blank=True)
    coupon_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    # Riferimento Stripe (per depositi)
    stripe_payment_intent_id = models.CharField(max_length=200, blank=True)

    notes = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "wallet_transactions"
        ordering = ["-created_at"]


# ─────────────────────────────────────────────────────────────────────────────
# VIEWS
# ─────────────────────────────────────────────────────────────────────────────

class WalletDetailView(APIView):
    """GET /api/v1/wallet/ — Saldo e stato wallet del merchant."""

    def get(self, request):
        try:
            wallet = request.user.wallet
        except MerchantWallet.DoesNotExist:
            return Response({"error": "Wallet non trovato."}, status=status.HTTP_404_NOT_FOUND)

        transactions = wallet.transactions.all()[:10]
        tx_data = [
            {
                "type": tx.transaction_type,
                "amount": str(tx.amount),
                "balance_after": str(tx.balance_after),
                "coupon_id": str(tx.coupon_id) if tx.coupon_id else None,
                "created_at": tx.created_at.isoformat(),
            }
            for tx in transactions
        ]

        return Response({
            "balance": str(wallet.balance),
            "is_active": wallet.is_active,
            "is_blocked": wallet.is_blocked,
            "block_threshold_eur": django_settings.WALLET_BLOCK_THRESHOLD_EUR,
            "total_deposited": str(wallet.total_deposited),
            "total_commissions_paid": str(wallet.total_commissions_paid),
            "recent_transactions": tx_data,
        })


class CreateDepositIntentView(APIView):
    """
    POST /api/v1/wallet/deposit/
    Crea un Stripe PaymentIntent per ricaricare il wallet.
    Body: { "amount_eur": 100 }  (minimo €100)
    """

    def post(self, request):
        amount_eur = float(request.data.get("amount_eur", 0))

        if amount_eur < django_settings.WALLET_MIN_DEPOSIT_EUR:
            return Response(
                {"error": f"Deposito minimo: €{django_settings.WALLET_MIN_DEPOSIT_EUR}"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            intent = stripe.PaymentIntent.create(
                amount=int(amount_eur * 100),  # Stripe usa centesimi
                currency="eur",
                metadata={
                    "user_id": str(request.user.id),
                    "wallet_deposit": "true",
                },
            )
            return Response({
                "client_secret": intent.client_secret,
                "payment_intent_id": intent.id,
                "amount_eur": amount_eur,
            })
        except stripe.error.StripeError as e:
            logger.error(f"Stripe error: {e}")
            return Response({"error": "Errore Stripe."}, status=status.HTTP_502_BAD_GATEWAY)


class StripeWebhookView(APIView):
    """
    POST /api/v1/wallet/webhook/stripe/
    Riceve eventi Stripe — conferma il deposito quando il pagamento è completato.
    """
    permission_classes = []  # Webhook pubblico (verificato con firma)

    def post(self, request):
        payload = request.body
        sig_header = request.META.get("HTTP_STRIPE_SIGNATURE", "")

        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, django_settings.STRIPE_WEBHOOK_SECRET
            )
        except (ValueError, stripe.error.SignatureVerificationError) as e:
            logger.error(f"Stripe webhook invalid: {e}")
            return Response({"error": "Invalid signature."}, status=status.HTTP_400_BAD_REQUEST)

        if event["type"] == "payment_intent.succeeded":
            intent = event["data"]["object"]
            user_id = intent["metadata"].get("user_id")
            amount_eur = Decimal(str(intent["amount"] / 100))

            self._credit_wallet(user_id, amount_eur, intent["id"])

        return Response({"status": "ok"})

    @transaction.atomic
    def _credit_wallet(self, user_id: str, amount_eur: Decimal, stripe_intent_id: str):
        """Accredita il wallet del merchant."""
        from apps.users.models import User
        try:
            user = User.objects.get(id=user_id)
            wallet, _ = MerchantWallet.objects.get_or_create(merchant=user)

            balance_before = wallet.balance
            wallet.balance += amount_eur
            wallet.total_deposited += amount_eur
            wallet.save()

            WalletTransaction.objects.create(
                wallet=wallet,
                transaction_type="deposit",
                amount=amount_eur,
                balance_before=balance_before,
                balance_after=wallet.balance,
                stripe_payment_intent_id=stripe_intent_id,
            )

            wallet.check_and_update_status()
            logger.info(f"Wallet merchant {user_id} ricaricato di €{amount_eur}")

        except Exception as e:
            logger.error(f"Errore accredito wallet: {e}")


# ─────────────────────────────────────────────────────────────────────────────
# FUNZIONE UTILITY: Applica commissione coupon (chiamata da Merchant app)
# ─────────────────────────────────────────────────────────────────────────────

@transaction.atomic
def apply_coupon_commission(wallet: MerchantWallet, coupon_id: str, receipt_value: Decimal) -> dict:
    """
    Calcola e decurta la commissione del 15% dal wallet del merchant.
    Operazione atomica — nessun rischio di insoluto.
    """
    commission_rate = Decimal(str(django_settings.PLATFORM_COMMISSION_RATE))
    commission = (receipt_value * commission_rate).quantize(Decimal("0.01"))

    if wallet.balance < commission:
        return {"success": False, "error": "Saldo insufficiente."}

    balance_before = wallet.balance
    wallet.balance -= commission
    wallet.total_commissions_paid += commission
    wallet.save()

    WalletTransaction.objects.create(
        wallet=wallet,
        transaction_type="commission",
        amount=-commission,
        balance_before=balance_before,
        balance_after=wallet.balance,
        coupon_id=coupon_id,
        coupon_value=receipt_value,
        notes=f"Commissione 15% su scontrino €{receipt_value}",
    )

    wallet.check_and_update_status()

    return {
        "success": True,
        "commission_charged": str(commission),
        "new_balance": str(wallet.balance),
        "wallet_blocked": wallet.is_blocked,
    }


# ─────────────────────────────────────────────────────────────────────────────
# URLS
# ─────────────────────────────────────────────────────────────────────────────

urlpatterns = [
    path("",                  WalletDetailView.as_view(),        name="wallet_detail"),
    path("deposit/",          CreateDepositIntentView.as_view(),  name="create_deposit"),
    path("webhook/stripe/",   StripeWebhookView.as_view(),        name="stripe_webhook"),
]
