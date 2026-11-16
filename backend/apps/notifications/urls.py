from django.urls import path
from .models_and_views import RegisterDeviceTokenView, MQTTStatusView

app_name = "notifications"

urlpatterns = [
    path("device/register/", RegisterDeviceTokenView.as_view(), name="register_device"),
    path("mqtt/status/",     MQTTStatusView.as_view(),           name="mqtt_status"),
]
