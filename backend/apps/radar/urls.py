from django.urls import path

from . import views

app_name = "radar"

urlpatterns = [
    path("uuid/rotate/", views.UUIDRotateView.as_view(), name="uuid_rotate"),
    path("position/", views.PositionView.as_view(), name="position"),
    path("handshake/", views.HandshakeView.as_view(), name="handshake"),
    path("session/<uuid:session_id>/tap/", views.TagTapView.as_view(), name="tag_tap"),
]
