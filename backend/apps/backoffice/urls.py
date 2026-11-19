from django.urls import path

from . import views

app_name = "backoffice"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("2fa/setup/", views.totp_setup, name="totp_setup"),
    path("2fa/verifica/", views.totp_verify, name="totp_verify"),
    path("", views.dashboard, name="dashboard"),
    path("moderazione/", views.moderation_queue, name="moderation"),
    path("utenti/", views.users_view, name="users"),
    path("merchant/", views.merchant_approval, name="merchants"),
    path("rimborsi/", views.refunds, name="refunds"),
    path("gdpr/", views.gdpr_requests, name="gdpr"),
    path("tag/", views.tags_view, name="tags"),
    path("reportistica/", views.usage_reports_view, name="usage_reports"),
    path("algoritmo/", views.matching_config_view, name="matching_config"),
    path("componenti/", views.components_view, name="components"),
    path("tunnel/", views.tunnel_view, name="tunnel"),
    path("costanti/", views.constants_view, name="constants"),
    path("amministratori/", views.admins_view, name="admins"),
    path("help/", views.help_view, name="help"),
]
