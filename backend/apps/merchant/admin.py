from django.contrib import admin
from .models import MerchantProfile, Coupon, FlashOffer


@admin.register(MerchantProfile)
class MerchantProfileAdmin(admin.ModelAdmin):
    list_display = ["business_name", "category", "is_visible_on_radar", "geofence_radius_meters"]
    list_filter = ["category", "is_visible_on_radar"]
    filter_horizontal = ["tags"]


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ["merchant", "user", "discount_percentage", "status", "expires_at"]
    list_filter = ["status"]
    readonly_fields = ["commission_applied", "redeemed_at"]


@admin.register(FlashOffer)
class FlashOfferAdmin(admin.ModelAdmin):
    list_display = ["merchant", "title", "discount_percentage",
                    "is_active", "current_redemptions", "max_redemptions", "expires_at"]
    list_filter = ["is_active"]
