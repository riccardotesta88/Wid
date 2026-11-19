from django.urls import path
from .models_and_views import RegisterDeviceTokenView, MQTTStatusView, TelegramWebhookView

app_name = "notifications"

urlpatterns = [
    path("device/register/", RegisterDeviceTokenView.as_view(), name="register_device"),
    path("mqtt/status/",     MQTTStatusView.as_view(),           name="mqtt_status"),
    path("telegram/webhook/<str:secret>/", TelegramWebhookView.as_view(), name="telegram_webhook"),
]
