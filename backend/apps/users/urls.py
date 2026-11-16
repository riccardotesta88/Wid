from django.urls import path
from . import views

app_name = "users"

urlpatterns = [
    # Autenticazione OTP
    path("auth/otp/request/", views.OTPRequestView.as_view(),  name="otp_request"),
    path("auth/otp/verify/",  views.OTPVerifyView.as_view(),   name="otp_verify"),

    # Profilo
    path("me/",               views.MeView.as_view(),          name="me"),
    path("me/photo/",         views.ProfilePhotoView.as_view(), name="me_photo"),
    path("me/delete/",        views.DeleteAccountView.as_view(), name="delete_account"),

    # Tags
    path("tags/",             views.TagListView.as_view(),      name="tag_list"),

    # Radar
    path("radar/toggle/",     views.RadarToggleView.as_view(), name="radar_toggle"),
]
