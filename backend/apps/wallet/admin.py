from django.contrib import admin
from .models import MerchantWallet, WalletTransaction


@admin.register(MerchantWallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ["merchant", "balance", "is_active", "is_blocked", "total_deposited"]
    list_filter = ["is_active", "is_blocked"]
    readonly_fields = ["total_deposited", "total_commissions_paid"]


@admin.register(WalletTransaction)
class WalletTransactionAdmin(admin.ModelAdmin):
    list_display = ["wallet", "transaction_type", "amount", "balance_after", "created_at"]
    list_filter = ["transaction_type"]
    readonly_fields = ["stripe_payment_intent_id", "coupon_id"]
