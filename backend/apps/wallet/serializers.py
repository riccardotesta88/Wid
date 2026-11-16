"""
AntiTinder — Wallet Serializers
"""

from rest_framework import serializers
from .models import MerchantWallet, WalletTransaction
from django.conf import settings


class WalletTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = WalletTransaction
        fields = [
            "id", "transaction_type", "amount",
            "balance_before", "balance_after",
            "coupon_id", "coupon_value",
            "stripe_payment_intent_id", "notes",
            "created_at",
        ]
        read_only_fields = fields


class WalletDetailSerializer(serializers.ModelSerializer):
    recent_transactions = serializers.SerializerMethodField()
    block_threshold_eur = serializers.SerializerMethodField()

    class Meta:
        model = MerchantWallet
        fields = [
            "id", "balance", "is_active", "is_blocked",
            "block_threshold_eur",
            "total_deposited", "total_commissions_paid",
            "recent_transactions", "updated_at",
        ]
        read_only_fields = fields

    def get_recent_transactions(self, obj):
        txs = obj.transactions.all()[:10]
        return WalletTransactionSerializer(txs, many=True).data

    def get_block_threshold_eur(self, obj):
        return settings.WALLET_BLOCK_THRESHOLD_EUR


class DepositRequestSerializer(serializers.Serializer):
    amount_eur = serializers.FloatField(
        min_value=settings.WALLET_MIN_DEPOSIT_EUR,
    )
