from django.urls import path

from . import views

app_name = "wallet"

urlpatterns = [
    path("", views.WalletDetailView.as_view(), name="wallet_detail"),
    path("deposit/", views.CreateDepositIntentView.as_view(), name="create_deposit"),
    path("webhook/stripe/", views.StripeWebhookView.as_view(), name="stripe_webhook"),
]
