"""
wid — Back-office (ops.wid.app). Django templates + HTMX. Regola d'oro: le view
chiamano gli stessi services delle API (apps.users, apps.merchant, apps.wallet).
Ogni azione è registrata in AdminAuditLog con motivazione obbligatoria.
Privacy: telefono sempre mascherato, genere/"cerco" mai esposti, KPI aggregati.
"""
import logging
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.merchant import services as merchant_services
from apps.merchant.models import MerchantProfile
from apps.radar.models import MatchingConfig
from apps.users import services as user_services
from apps.users.models import Profile, Report
from apps.wallet import services as wallet_services

from . import services, tunnel
from .decorators import TOTP_SESSION_KEY, staff_required
from .models import AdminAuditLog, GdprRequest, StaffProfile

logger = logging.getLogger("apps")

MODERATION_ROLES = ("superadmin", "moderator")
MERCHANT_ROLES = ("superadmin", "account_manager")
FINANCE_ROLES = ("superadmin", "administration")
GDPR_ROLES = ("superadmin", "gdpr_support")
TAG_ROLES = ("superadmin",)


# ─────────────────────────────────────────────────────────────────────────────
# Accesso — telefono + password (account di staff, non OTP) + 2FA TOTP
# ─────────────────────────────────────────────────────────────────────────────
def login_view(request):
    if request.method == "POST":
        phone = user_services.normalize_phone(request.POST.get("phone_number", ""))
        password = request.POST.get("password", "")
        user = authenticate(request, username=phone, password=password)
        staff = getattr(user, "staff_profile", None) if user else None
        if not user or not staff or not staff.is_active:
            messages.error(request, "Credenziali non valide o account non abilitato al back-office.")
            return render(request, "backoffice/login.html")
        login(request, user)
        request.session.pop(TOTP_SESSION_KEY, None)
        return redirect("backoffice:totp_setup" if not staff.totp_enabled else "backoffice:totp_verify")
    return render(request, "backoffice/login.html")


def logout_view(request):
    logout(request)
    return redirect("backoffice:login")


def totp_setup(request):
    staff = getattr(request.user, "staff_profile", None) if request.user.is_authenticated else None
    if not staff:
        return redirect("backoffice:login")
    if staff.totp_enabled:
        return redirect("backoffice:totp_verify")
    uri = request.session.get("totp_provision_uri") or services.provision_totp(staff)
    request.session["totp_provision_uri"] = uri
    qr_base64 = merchant_services.qr_png_base64(uri)
    if request.method == "POST":
        if services.confirm_totp(staff, request.POST.get("code", "")):
            request.session.pop("totp_provision_uri", None)
            request.session[TOTP_SESSION_KEY] = True
            messages.success(request, "2FA attivata.")
            return redirect("backoffice:dashboard")
        messages.error(request, "Codice non valido.")
    return render(request, "backoffice/totp_setup.html", {"uri": uri, "qr_base64": qr_base64})


def totp_verify(request):
    staff = getattr(request.user, "staff_profile", None) if request.user.is_authenticated else None
    if not staff:
        return redirect("backoffice:login")
    if not staff.totp_enabled:
        return redirect("backoffice:totp_setup")
    if request.method == "POST":
        if services.verify_totp(staff, request.POST.get("code", "")):
            request.session[TOTP_SESSION_KEY] = True
            return redirect("backoffice:dashboard")
        messages.error(request, "Codice non valido.")
    return render(request, "backoffice/totp_verify.html")


# ─────────────────────────────────────────────────────────────────────────────
# Cruscotto
# ─────────────────────────────────────────────────────────────────────────────
@staff_required
def dashboard(request):
    context = {
        "staff": request.staff_profile,
        "kpis": services.aggregate_platform_kpis(),
        "gdpr_overdue": GdprRequest.objects.filter(status__in=["pending", "in_progress"], due_at__lt=timezone.now()).count(),
        "open_reports": Report.objects.filter(status="open").count(),
        "merchants_pending": MerchantProfile.objects.filter(onboarding_status="pending").count(),
        "recent_actions": AdminAuditLog.objects.select_related("actor")[:15],
    }
    return render(request, "backoffice/dashboard.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# Moderazione — motivazione obbligatoria, mai rimossa in automatico
# ─────────────────────────────────────────────────────────────────────────────
@staff_required(roles=MODERATION_ROLES)
def moderation_queue(request):
    if request.method == "POST":
        profile = get_object_or_404(Profile, id=request.POST.get("profile_id"))
        new_status = request.POST.get("new_status")
        reason = request.POST.get("reason", "")
        try:
            services.log_action(
                request.user, f"moderation_{new_status}", reason,
                target_type="profile", target_id=profile.id, previous_status=profile.ban_status,
            )
            user_services.admin_set_ban_status(profile, new_status)
            messages.success(request, "Stato aggiornato.")
        except ValueError as e:
            messages.error(request, str(e))
        return redirect("backoffice:moderation")
    context = {
        "staff": request.staff_profile,
        "flagged_profiles": [
            {"profile": p, "phone_masked": services.mask_phone(p.user.phone_number)}
            for p in Profile.objects.exclude(ban_status="none").select_related("user").order_by("-updated_at")[:50]
        ],
        "open_reports": Report.objects.filter(status="open").select_related("reporter", "reported")[:50],
        "ban_statuses": Profile.BAN_STATUS,
    }
    return render(request, "backoffice/moderation.html", context)


@staff_required(roles=MODERATION_ROLES)
def users_view(request):
    """Gestione utenti app: directory ricercabile, registrazione manuale, reset accesso."""
    if request.method == "POST":
        action = request.POST.get("action")
        reason = request.POST.get("reason", "")
        try:
            if action == "create_client":
                phone = request.POST.get("phone_number", "")
                if not phone:
                    raise ValueError("Numero di telefono obbligatorio.")
                user, created = user_services.get_or_create_user(phone)
                if not created:
                    raise ValueError("Esiste già un utente con questo numero.")
                services.log_action(request.user, "app_user_create_client", reason, target_type="user", target_id=user.id)
                messages.success(request, "Utente cliente creato.")
                return redirect("backoffice:users")

            if action == "create_merchant":
                from apps.users.services import get_or_create_user

                phone = request.POST.get("phone_number", "")
                user, _ = get_or_create_user(phone)
                mp = merchant_services.register_merchant(
                    user,
                    business_name=request.POST.get("business_name", ""),
                    category=request.POST.get("category", ""),
                    address=request.POST.get("address", ""),
                    phone=phone,
                )
                services.log_action(request.user, "app_user_create_merchant", reason, target_type="merchant", target_id=mp.id)
                messages.success(request, "Utente merchant creato, anagrafica in attesa di approvazione.")
                return redirect("backoffice:users")

            profile = get_object_or_404(Profile, id=request.POST.get("profile_id"))
            if action == "toggle_active":
                user = profile.user
                user.is_active = not user.is_active
                user.save(update_fields=["is_active"])
            elif action == "set_ban_status":
                user_services.admin_set_ban_status(profile, request.POST.get("new_status", ""))
            elif action == "reset_access":
                revoked = user_services.revoke_all_sessions(profile.user)
                messages.success(request, f"Accesso resettato: {revoked} sessione/i invalidate. Rifarà OTP/social al prossimo refresh.")
                services.log_action(request.user, "app_user_reset_access", reason, target_type="user", target_id=profile.user_id)
                return redirect("backoffice:users")
            else:
                raise ValueError("Azione non riconosciuta.")
            services.log_action(
                request.user, f"app_user_{action}", reason, target_type="user", target_id=profile.user_id,
            )
            messages.success(request, "Operazione completata.")
        except ValueError as e:
            messages.error(request, str(e))
        return redirect("backoffice:users")

    query = request.GET.get("q", "").strip()
    profiles_qs = Profile.objects.select_related("user").prefetch_related("user__social_accounts")
    if query:
        digits = "".join(ch for ch in query if ch.isdigit())
        filters = Q(nickname__icontains=query) | Q(user__id__startswith=query.replace("-", ""))
        if digits:
            filters |= Q(user__phone_number__icontains=digits)
        profiles_qs = profiles_qs.filter(filters)
    rows = []
    for p in profiles_qs.order_by("-created_at")[:100]:
        providers = sorted({sa.provider for sa in p.user.social_accounts.all()})
        if not providers:
            providers = [p.user.get_auth_provider_display()]
        rows.append({
            "profile": p,
            "uid": str(p.user_id)[:8],
            "phone_masked": services.mask_phone(p.user.phone_number),
            "providers": providers,
            "is_active": p.user.is_active,
        })
    context = {
        "staff": request.staff_profile,
        "rows": rows,
        "query": query,
        "ban_statuses": Profile.BAN_STATUS,
        "categories": MerchantProfile.CATEGORY_CHOICES,
    }
    return render(request, "backoffice/users.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# Merchant — approvazione onboarding, tier, promozione 0%
# ─────────────────────────────────────────────────────────────────────────────
@staff_required(roles=MERCHANT_ROLES)
def merchant_approval(request):
    if request.method == "POST":
        action = request.POST.get("action")
        reason = request.POST.get("reason", "")
        try:
            if action == "create":
                from apps.users.services import get_or_create_user

                user, _ = get_or_create_user(request.POST.get("phone_number", ""))
                mp = merchant_services.register_merchant(
                    user,
                    business_name=request.POST.get("business_name", ""),
                    category=request.POST.get("category", ""),
                    address=request.POST.get("address", ""),
                    description=request.POST.get("description", ""),
                    phone=request.POST.get("phone_number", ""),
                )
                services.log_action(request.user, "merchant_create", reason, target_type="merchant", target_id=mp.id)
                messages.success(request, "Anagrafica creata, in attesa di approvazione.")
                return redirect("backoffice:merchants")

            mp = get_object_or_404(MerchantProfile, id=request.POST.get("merchant_id"))
            if action == "approve":
                merchant_services.approve_merchant(mp)
            elif action == "suspend":
                merchant_services.suspend_merchant(mp)
            elif action == "set_tier":
                merchant_services.set_tier(mp, request.POST.get("tier", ""))
            elif action == "zero_commission_30d":
                merchant_services.grant_zero_commission(mp, timezone.now() + timedelta(days=30))
            elif action == "update_profile":
                merchant_services.update_merchant_profile(
                    mp,
                    business_name=request.POST.get("business_name", ""),
                    category=request.POST.get("category", ""),
                    address=request.POST.get("address", ""),
                    description=request.POST.get("description", ""),
                    phone=request.POST.get("phone", ""),
                )
            else:
                raise ValueError("Azione non riconosciuta.")
            services.log_action(request.user, f"merchant_{action}", reason, target_type="merchant", target_id=mp.id)
            messages.success(request, "Operazione completata.")
        except ValueError as e:
            messages.error(request, str(e))
        return redirect("backoffice:merchants")
    context = {
        "staff": request.staff_profile,
        "merchants": MerchantProfile.objects.select_related("user").order_by("onboarding_status", "business_name"),
        "tiers": MerchantProfile.TIERS,
        "categories": MerchantProfile.CATEGORY_CHOICES,
    }
    return render(request, "backoffice/merchants.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# Rimborsi
# ─────────────────────────────────────────────────────────────────────────────
@staff_required(roles=FINANCE_ROLES)
def refunds(request):
    if request.method == "POST":
        mp = get_object_or_404(MerchantProfile, id=request.POST.get("merchant_id"))
        reason = request.POST.get("reason", "")
        try:
            amount = Decimal(request.POST.get("amount", "0"))
            if amount <= 0:
                raise InvalidOperation
        except InvalidOperation:
            messages.error(request, "Importo non valido.")
            return redirect("backoffice:refunds")
        result = wallet_services.admin_refund(mp.user, amount, notes=reason)
        if result["success"]:
            services.log_action(request.user, "wallet_refund", reason, target_type="merchant", target_id=mp.id, amount=str(amount))
            messages.success(request, f"Rimborsati €{amount}. Nuovo saldo: €{result['new_balance']}.")
        else:
            messages.error(request, result["error"])
        return redirect("backoffice:refunds")
    context = {"staff": request.staff_profile, "merchants": MerchantProfile.objects.select_related("user__wallet")}
    return render(request, "backoffice/refunds.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# GDPR — scadenza 30 giorni, evasione manuale
# ─────────────────────────────────────────────────────────────────────────────
@staff_required(roles=GDPR_ROLES)
def gdpr_requests(request):
    if request.method == "POST":
        req = get_object_or_404(GdprRequest, id=request.POST.get("request_id"))
        reason = request.POST.get("reason", "")
        req.status = "done"
        req.handled_by = request.user
        req.handled_at = timezone.now()
        req.notes = reason
        req.save(update_fields=["status", "handled_by", "handled_at", "notes"])
        services.log_action(request.user, f"gdpr_{req.request_type}_fulfilled", reason, target_type="gdpr_request", target_id=req.id)
        if req.request_type == "erasure":
            user_services.delete_account(req.user)
        messages.success(request, "Richiesta evasa.")
        return redirect("backoffice:gdpr")
    context = {
        "staff": request.staff_profile,
        "requests": GdprRequest.objects.filter(status__in=["pending", "in_progress"]).select_related("user"),
    }
    return render(request, "backoffice/gdpr.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# Tag — gestione dell'albero TagMacro › TagCategory › Tag (D9: lista bozza)
# ─────────────────────────────────────────────────────────────────────────────
@staff_required(roles=TAG_ROLES)
def tags_view(request):
    if request.method == "POST":
        action = request.POST.get("action")
        reason = request.POST.get("reason", "")
        try:
            if action == "create_tag":
                tag = services.create_tag(
                    request.POST.get("category_id"), request.POST.get("name", ""), request.POST.get("emoji", "")
                )
                services.log_action(request.user, "tag_create", reason, target_type="tag", target_id=tag.id, name=tag.name)
                messages.success(request, f"Tag «{tag.name}» creato.")
            elif action == "toggle_tag":
                tag_id = request.POST.get("tag_id")
                if services.toggle_tag(tag_id):
                    services.log_action(request.user, "tag_toggle", reason, target_type="tag", target_id=tag_id)
                    messages.success(request, "Stato del tag aggiornato.")
                else:
                    messages.error(request, "Tag non trovato.")
            else:
                raise ValueError("Azione non riconosciuta.")
        except ValueError as e:
            messages.error(request, str(e))
        return redirect("backoffice:tags")
    context = {"staff": request.staff_profile, "macros": services.tag_tree()}
    return render(request, "backoffice/tags.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# Componenti — stato live e configurazione dei sottosistemi
# ─────────────────────────────────────────────────────────────────────────────
@staff_required
def components_view(request):
    context = {"staff": request.staff_profile, "status": services.component_status()}
    return render(request, "backoffice/components.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# Reportistica utilizzo — sola lettura, dati anonimizzati/aggregati
# ─────────────────────────────────────────────────────────────────────────────
@staff_required
def usage_reports_view(request):
    try:
        days = int(request.GET.get("days", 14))
    except ValueError:
        days = 14
    days = max(1, min(days, 90))
    context = {"staff": request.staff_profile, "report": services.usage_report(days=days), "days": days}
    return render(request, "backoffice/usage_reports.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# Algoritmo matching — parametri runtime (ADR-0010), solo superadmin
# ─────────────────────────────────────────────────────────────────────────────
MATCHING_FIELDS = [
    "affinity_threshold", "tags_min_per_user", "tags_max_per_user",
    "score_weight_ble_minute", "score_weight_text", "score_weight_audio",
    "layer1_threshold", "layer2_threshold", "layer3_threshold", "layer4_threshold",
]


@staff_required(roles=TAG_ROLES)  # superadmin
def matching_config_view(request):
    cfg = MatchingConfig.current()
    if request.method == "POST":
        reason = request.POST.get("reason", "")
        try:
            if not reason.strip():
                raise ValueError("La motivazione è obbligatoria.")
            threshold = Decimal(request.POST.get("affinity_threshold", "0"))
            if not (Decimal("0") < threshold <= Decimal("1")):
                raise ValueError("La soglia di affinità deve essere tra 0 e 1.")
            values = {"affinity_threshold": threshold}
            for field in MATCHING_FIELDS[1:]:
                values[field] = int(request.POST.get(field, 0))
            if values["tags_min_per_user"] < 1 or values["tags_min_per_user"] > values["tags_max_per_user"]:
                raise ValueError("Il minimo tag deve essere ≥ 1 e non superiore al massimo.")
            if values["tags_max_per_user"] > 20:
                raise ValueError("Il massimo tag non può superare 20.")
            if not (values["layer1_threshold"] <= values["layer2_threshold"] <= values["layer3_threshold"] <= values["layer4_threshold"]):
                raise ValueError("Le soglie dei layer devono essere crescenti (L1 ≤ L2 ≤ L3 ≤ L4).")

            before = {f: str(getattr(cfg, f)) for f in MATCHING_FIELDS}
            for field, value in values.items():
                setattr(cfg, field, value)
            cfg.updated_by = request.user
            cfg.save()
            after = {f: str(getattr(cfg, f)) for f in MATCHING_FIELDS}
            services.log_action(
                request.user, "matching_config_update", reason, target_type="matching_config",
                before=before, after=after,
            )
            messages.success(request, "Parametri di matching aggiornati.")
        except (ValueError, InvalidOperation) as e:
            messages.error(request, str(e))
        return redirect("backoffice:matching_config")
    context = {"staff": request.staff_profile, "cfg": cfg}
    return render(request, "backoffice/matching_config.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# Tunnel — esposizione temporanea del server locale per test con le app mobile
# ─────────────────────────────────────────────────────────────────────────────
@staff_required(roles=TAG_ROLES)  # superadmin: avvia/ferma un processo di sistema
def tunnel_view(request):
    if request.method == "POST":
        action = request.POST.get("action")
        reason = request.POST.get("reason", "")
        try:
            if action == "start":
                pid = tunnel.start()
                services.log_action(request.user, "tunnel_start", reason, target_type="tunnel", pid=pid)
                messages.success(request, "Tunnel avviato. L'URL pubblico comparirà a breve.")
            elif action == "stop":
                tunnel.stop()
                services.log_action(request.user, "tunnel_stop", reason, target_type="tunnel")
                messages.success(request, "Tunnel fermato.")
            else:
                raise ValueError("Azione non riconosciuta.")
        except (ValueError, RuntimeError) as e:
            messages.error(request, str(e))
        return redirect("backoffice:tunnel")
    context = {
        "staff": request.staff_profile,
        "tunnel": tunnel.status(),
        "network": services.local_network_info(),
    }
    return render(request, "backoffice/tunnel.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# Costanti bloccate (ADR-0001) — sola lettura
# ─────────────────────────────────────────────────────────────────────────────
@staff_required
def constants_view(request):
    keys = [
        "BLE_RADAR_RANGE_METERS", "BLE_RADAR_RANGE_MONITORED_METERS", "GPS_WAKEUP_RADIUS_METERS",
        "BLE_UUID_ROTATION_MINUTES", "BLE_TAP_TIMEOUT_SECONDS",
        "CHAT_TEXT_MAX_CHARS", "CHAT_AUDIO_MAX_SECONDS",
        "REPUTATION_DELTAS", "REPUTATION_MONITORED_BELOW", "REPUTATION_SUSPENDED_BELOW",
        "REPUTATION_MANUAL_REVIEW_BELOW", "REPORTS_AUTO_SUSPEND_COUNT",
        "MERCHANT_TIERS", "WALLET_LOW_BALANCE_ALERT_EUR", "COUPON_COOLDOWN_DAYS", "MIN_AGE_YEARS",
    ]
    context = {"staff": request.staff_profile, "constants": [(k, getattr(settings, k)) for k in keys]}
    return render(request, "backoffice/constants.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# Amministratori — gestione utenze staff (solo superadmin)
# ─────────────────────────────────────────────────────────────────────────────
@staff_required(roles=TAG_ROLES)  # superadmin
def admins_view(request):
    temp_password = None
    if request.method == "POST":
        action = request.POST.get("action")
        reason = request.POST.get("reason", "")
        try:
            if action == "create":
                staff, temp_password = services.create_staff_account(
                    request.POST.get("phone_number", ""), request.POST.get("role", "")
                )
                services.log_action(request.user, "staff_create", reason, target_type="staff", target_id=staff.pk, role=staff.role)
                messages.success(request, "Account creato. Comunica la password temporanea in modo sicuro: non verrà più mostrata.")
            else:
                staff = get_object_or_404(StaffProfile, pk=request.POST.get("staff_id"))
                if action == "toggle_active":
                    services.toggle_staff_active(staff)
                    services.log_action(request.user, "staff_toggle_active", reason, target_type="staff", target_id=staff.pk, now_active=staff.is_active)
                    messages.success(request, "Stato aggiornato.")
                elif action == "set_role":
                    services.set_staff_role(staff, request.POST.get("role", ""))
                    services.log_action(request.user, "staff_set_role", reason, target_type="staff", target_id=staff.pk, role=staff.role)
                    messages.success(request, "Ruolo aggiornato.")
                elif action == "reset_totp":
                    services.reset_staff_totp(staff)
                    services.log_action(request.user, "staff_reset_totp", reason, target_type="staff", target_id=staff.pk)
                    messages.success(request, "2FA azzerata: verrà richiesta una nuova configurazione al prossimo accesso.")
                else:
                    raise ValueError("Azione non riconosciuta.")
        except ValueError as e:
            messages.error(request, str(e))
        if not temp_password:
            return redirect("backoffice:admins")
    context = {
        "staff": request.staff_profile,
        "admins": [
            {"obj": a, "phone_masked": services.mask_phone(a.user.phone_number)}
            for a in StaffProfile.objects.select_related("user").order_by("role", "created_at")
        ],
        "roles": StaffProfile.ROLE_CHOICES,
        "temp_password": temp_password,
    }
    return render(request, "backoffice/admins.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# Help — spiegazione del funzionamento (Piano V16.1) + presentazione scaricabile
# ─────────────────────────────────────────────────────────────────────────────
@staff_required
def help_view(request):
    return render(request, "backoffice/help.html", {"staff": request.staff_profile})
