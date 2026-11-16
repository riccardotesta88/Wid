from django.urls import path

from . import views

app_name = "chat"

urlpatterns = [
    path("sessions/", views.ActiveSessionsView.as_view(), name="session_list"),
    path("encounters/", views.EncounterHistoryView.as_view(), name="encounters"),
    path("session/<uuid:session_id>/", views.ChatSessionDetailView.as_view(), name="session_detail"),
    path("session/<uuid:session_id>/send/", views.SendMessageView.as_view(), name="send_message"),
    path("session/<uuid:session_id>/event/", views.MessageEventView.as_view(), name="message_event"),
    path("session/<uuid:session_id>/ble-update/", views.BLECopresenceUpdateView.as_view(), name="ble_update"),
    path("session/<uuid:session_id>/layer4-consent/", views.Layer4ConsentView.as_view(), name="layer4_consent"),
    path("session/<uuid:session_id>/close/", views.CloseSessionView.as_view(), name="close"),
    path("session/<uuid:session_id>/wipe/", views.WipeSessionView.as_view(), name="wipe"),
]
