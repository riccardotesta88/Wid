from django.urls import path
from .models_and_views import WalletDetailView, CreateDepositIntentView, StripeWebhookView

app_name = "wallet"

urlpatterns = [
    path("",                 WalletDetailView.as_view(),       name="wallet_detail"),
    path("deposit/",         CreateDepositIntentView.as_view(), name="create_deposit"),
    path("webhook/stripe/",  StripeWebhookView.as_view(),       name="stripe_webhook"),
]
