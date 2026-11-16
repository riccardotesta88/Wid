"""
wid — Wallet Views: saldo, ricarica (Stripe PaymentIntent), webhook idempotente.
TODO(M12): migrazione a Stripe Connect Express (account per merchant).
"""
import logging
from decimal import Decimal, InvalidOperation

import stripe
from django.conf import settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.merchant.views import IsMerchant

from .models import MerchantWallet
from .services import credit_deposit

logger = logging.getLogger("apps")


class WalletDetailView(APIView):
    """GET /api/v1/wallet/"""

    permission_classes = [IsMerchant]

    def get(self, request):
        wallet = MerchantWallet.objects.filter(merchant=request.user).first()
        if not wallet:
            return Response({"error": "Wallet non trovato."}, status=status.HTTP_404_NOT_FOUND)
        txs = [
            {
                "type": tx.transaction_type,
                "amount": str(tx.amount),
                "balance_after": str(tx.balance_after),
                "coupon_id": str(tx.coupon_id) if tx.coupon_id else None,
                "created_at": tx.created_at.isoformat(),
            }
            for tx in wallet.transactions.all()[:10]
        ]
        return Response({
            "balance": str(wallet.balance),
            "is_active": wallet.is_active,
            "is_blocked": not wallet.is_active,          # compatibilità app merchant
            "low_balance": wallet.is_low_balance,
            "low_balance_threshold_eur": settings.WALLET_LOW_BALANCE_ALERT_EUR,
            "total_deposited": str(wallet.total_deposited),
            "total_commissions_paid": str(wallet.total_commissions_paid),
            "recent_transactions": txs,
        })


class CreateDepositIntentView(APIView):
    """POST /api/v1/wallet/deposit/  Body: {"amount_eur": 100} — minimo per tier (€100 / Gold €200)."""

    permission_classes = [IsMerchant]

    def post(self, request):
        try:
            amount = Decimal(str(request.data.get("amount_eur", 0))).quantize(Decimal("0.01"))
        except InvalidOperation:
            return Response({"error": "Importo non valido."}, status=400)
        mp = getattr(request.user, "merchant_profile", None)
        tier = mp.tier if mp else "bronze"
        minimum = settings.MERCHANT_TIERS[tier]["wallet_min"]
        if amount < minimum:
            return Response({"error": f"Ricarica minima per il tier {tier}: €{minimum}"}, status=400)
        try:
            intent = stripe.PaymentIntent.create(
                api_key=settings.STRIPE_SECRET_KEY,
                amount=int(amount * 100),
                currency="eur",
                metadata={"user_id": str(request.user.id), "wallet_deposit": "true"},
            )
        except stripe.error.StripeError as exc:
            logger.error("Stripe error: %s", type(exc).__name__)
            return Response({"error": "Errore Stripe."}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({"client_secret": intent.client_secret, "payment_intent_id": intent.id, "amount_eur": str(amount)})


class StripeWebhookView(APIView):
    """POST /api/v1/wallet/webhook/stripe/ — firma verificata, accredito idempotente."""

    permission_classes = []
    authentication_classes = []
    throttle_classes = []

    def post(self, request):
        try:
            event = stripe.Webhook.construct_event(
                request.body, request.META.get("HTTP_STRIPE_SIGNATURE", ""), settings.STRIPE_WEBHOOK_SECRET
            )
        except (ValueError, stripe.error.SignatureVerificationError):
            return Response({"error": "Invalid signature."}, status=status.HTTP_400_BAD_REQUEST)

        if event["type"] == "payment_intent.succeeded":
            intent = event["data"]["object"]
            meta = intent.get("metadata") or {}
            if meta.get("wallet_deposit") == "true" and meta.get("user_id"):
                amount = (Decimal(intent["amount_received"] if "amount_received" in intent else intent["amount"]) / 100)
                credit_deposit(meta["user_id"], amount.quantize(Decimal("0.01")), intent["id"])
        return Response({"status": "ok"})
