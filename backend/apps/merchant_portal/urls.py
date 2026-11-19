from django.urls import path

from . import views

app_name = "merchant_portal"

urlpatterns = [
    path("login/", views.login_request, name="login"),
    path("login/verifica/", views.login_verify, name="login_verify"),
    path("logout/", views.logout_view, name="logout"),
    path("registrati/", views.register_request, name="register"),
    path("registrati/verifica/", views.register_verify, name="register_verify"),
    path("registrati/dettagli/", views.register_details, name="register_details"),
    path("", views.dashboard, name="dashboard"),
    path("offerte/", views.flash_offers, name="flash_offers"),
    path("offerte/<uuid:offer_id>/disattiva/", views.flash_offer_deactivate, name="flash_offer_deactivate"),
    path("wallet/", views.wallet_view, name="wallet"),
    path("coupon/valida/", views.coupon_validate, name="coupon_validate"),
    path("collaboratori/", views.staff_list, name="staff"),
]
