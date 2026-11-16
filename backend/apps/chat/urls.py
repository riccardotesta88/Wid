from django.urls import path
from . import views

app_name = "chat"

urlpatterns = [
    path("sessions/",                               views.ActiveSessionsView.as_view(),      name="session_list"),
    path("session/<uuid:session_id>/",              views.ChatSessionDetailView.as_view(),   name="session_detail"),
    path("session/<uuid:session_id>/send/",         views.SendMessageView.as_view(),         name="send_message"),
    path("session/<uuid:session_id>/ble-update/",   views.BLECopresenceUpdateView.as_view(), name="ble_update"),
    path("session/<uuid:session_id>/wipe/",         views.WipeSessionView.as_view(),         name="wipe"),
]
