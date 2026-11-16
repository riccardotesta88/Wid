from django.contrib import admin

from .models import Coupon, FlashOffer, MerchantProfile


@admin.register(MerchantProfile)
class MerchantProfileAdmin(admin.ModelAdmin):
    list_display = ["business_name", "category", "tier", "onboarding_status", "post_match_opt_in"]
    list_filter = ["category", "tier", "onboarding_status"]
    filter_horizontal = ["tags"]


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ["merchant", "coupon_category", "offer_type", "offer_value", "status", "commission_amount", "expires_at"]
    list_filter = ["status", "coupon_category", "offer_type"]
    readonly_fields = ["commission_pct", "commission_amount", "redeemed_at", "transaction_value"]


@admin.register(FlashOffer)
class FlashOfferAdmin(admin.ModelAdmin):
    list_display = ["merchant", "title", "offer_type", "offer_value", "is_active", "current_redemptions", "expires_at"]
    list_filter = ["is_active", "offer_type"]
