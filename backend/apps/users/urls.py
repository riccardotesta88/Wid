from django.urls import path

from . import views

app_name = "users"

urlpatterns = [
    # Autenticazione OTP
    path("auth/otp/request/", views.OTPRequestView.as_view(), name="otp_request"),
    path("auth/otp/verify/", views.OTPVerifyView.as_view(), name="otp_verify"),
    path("auth/social/", views.SocialLoginView.as_view(), name="social_login"),
    # Profilo
    path("me/", views.MeView.as_view(), name="me"),
    path("me/photo/", views.ProfilePhotoView.as_view(), name="me_photo"),
    path("me/delete/", views.DeleteAccountView.as_view(), name="delete_account"),
    # Tag (albero a 3 livelli)
    path("tags/", views.TagListView.as_view(), name="tag_list"),
    path("tags/macros/", views.TagMacroListView.as_view(), name="tag_macros"),
    # Radar e intento
    path("radar/mode/", views.RadarModeView.as_view(), name="radar_mode"),
    path("radar/toggle/", views.RadarToggleView.as_view(), name="radar_toggle"),
    path("intent/", views.IntentView.as_view(), name="intent"),
    # Sicurezza community
    path("block/", views.BlockView.as_view(), name="block"),
    path("report/", views.ReportView.as_view(), name="report"),
]
