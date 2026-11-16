from django.urls import path

from . import views

app_name = "merchant"

urlpatterns = [
    path("profile/", views.MerchantProfileView.as_view(), name="merchant_profile"),
    path("leads/", views.NearbyLeadsView.as_view(), name="nearby_leads"),
    path("flash-offer/", views.FlashOfferCreateView.as_view(), name="flash_offer_create"),
    path("coupon/validate/", views.CouponValidateView.as_view(), name="coupon_validate"),
    path("coupon/generate/", views.CouponGenerateView.as_view(), name="coupon_generate"),
]
