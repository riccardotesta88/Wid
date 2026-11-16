from django.urls import path
from .models_and_views import (
    MerchantProfileView, NearbyLeadsView, FlashOfferCreateView,
    CouponValidateView, CouponGenerateView,
)

app_name = "merchant"

urlpatterns = [
    path("profile/",         MerchantProfileView.as_view(),  name="merchant_profile"),
    path("leads/",           NearbyLeadsView.as_view(),       name="nearby_leads"),
    path("flash-offer/",     FlashOfferCreateView.as_view(),  name="flash_offer_create"),
    path("coupon/validate/", CouponValidateView.as_view(),    name="coupon_validate"),
    path("coupon/generate/", CouponGenerateView.as_view(),    name="coupon_generate"),
]
