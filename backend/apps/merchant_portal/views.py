"""
wid — Portale merchant (wid.app/merchant). Django templates + HTMX, niente SPA.
Regola d'oro: le view chiamano gli stessi services delle API (apps.merchant.services,
apps.wallet.services, apps.users.services). Nessuna regola di business qui.
"""
import logging
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone

from apps.merchant import services as merchant_services
from apps.merchant.models import FlashOffer, MerchantProfile
from apps.users.services import get_or_create_user, issue_otp, normalize_phone, send_otp_sms, verify_otp
from apps.users.models import User
from apps.wallet.models import MerchantWallet, WalletTransaction

from . import services
from .decorators import merchant_staff_required

logger = logging.getLogger("apps")

OTP_SESSION_KEY = "merchant_portal_otp_phone"
REGISTER_OTP_SESSION_KEY = "merchant_portal_register_otp_phone"
REGISTER_VERIFIED_SESSION_KEY = "merchant_portal_register_verified_phone"


# ─────────────────────────────────────────────────────────────────────────────
# Accesso — OTP del titolare/collaboratore (stessa identità dell'app consumer)
# ─────────────────────────────────────────────────────────────────────────────
def login_request(request):
    if request.user.is_authenticated and services.get_staff_for_user(request.user):
        return redirect("merchant_portal:dashboard")
    if request.method == "POST":
        phone = normalize_phone(request.POST.get("phone_number", ""))
        if not phone:
            messages.error(request, "Inserisci un numero di telefono valido.")
            return render(request, "merchant_portal/login_phone.html")
        code = issue_otp(phone)
        send_otp_sms(phone, code)
        request.session[OTP_SESSION_KEY] = phone
        return redirect("merchant_portal:login_verify")
    return render(request, "merchant_portal/login_phone.html")


def login_verify(request):
    phone = request.session.get(OTP_SESSION_KEY)
    if not phone:
        return redirect("merchant_portal:login")
    if request.method == "POST":
        code = request.POST.get("code", "")
        if not verify_otp(phone, code):
            messages.error(request, "Codice non valido o scaduto.")
            return render(request, "merchant_portal/login_otp.html", {"phone": phone})
        user = User.objects.filter(phone_number=phone).first()
        staff = services.get_staff_for_user(user) if user else None
        if not staff and user and getattr(user, "merchant_profile", None):
            staff = services.ensure_owner_staff(user.merchant_profile)
        if not staff:
            messages.error(request, "Questo numero non è registrato come merchant su wid.")
            return render(request, "merchant_portal/login_otp.html", {"phone": phone})
        user.backend = "django.contrib.auth.backends.ModelBackend"
        login(request, user)
        del request.session[OTP_SESSION_KEY]
        return redirect("merchant_portal:dashboard")
    return render(request, "merchant_portal/login_otp.html", {"phone": phone})


@login_required(login_url="merchant_portal:login")
def logout_view(request):
    logout(request)
    return redirect("merchant_portal:login")


# ─────────────────────────────────────────────────────────────────────────────
# Registrazione — auto-onboarding del locale (OTP + anagrafica), stato 'pending'
# ─────────────────────────────────────────────────────────────────────────────
def register_request(request):
    if request.method == "POST":
        phone = normalize_phone(request.POST.get("phone_number", ""))
        if not phone:
            messages.error(request, "Inserisci un numero di telefono valido.")
            return render(request, "merchant_portal/register_phone.html")
        existing = User.objects.filter(phone_number=phone).first()
        if existing and getattr(existing, "merchant_profile", None):
            messages.error(request, "Questo numero è già registrato. Accedi dalla pagina di login.")
            return render(request, "merchant_portal/register_phone.html")
        code = issue_otp(phone)
        send_otp_sms(phone, code)
        request.session[REGISTER_OTP_SESSION_KEY] = phone
        return redirect("merchant_portal:register_verify")
    return render(request, "merchant_portal/register_phone.html")


def register_verify(request):
    phone = request.session.get(REGISTER_OTP_SESSION_KEY)
    if not phone:
        return redirect("merchant_portal:register")
    if request.method == "POST":
        code = request.POST.get("code", "")
        if not verify_otp(phone, code):
            messages.error(request, "Codice non valido o scaduto.")
            return render(request, "merchant_portal/register_otp.html", {"phone": phone})
        del request.session[REGISTER_OTP_SESSION_KEY]
        request.session[REGISTER_VERIFIED_SESSION_KEY] = phone
        return redirect("merchant_portal:register_details")
    return render(request, "merchant_portal/register_otp.html", {"phone": phone})


def register_details(request):
    phone = request.session.get(REGISTER_VERIFIED_SESSION_KEY)
    if not phone:
        return redirect("merchant_portal:register")
    if request.method == "POST":
        try:
            user, _ = get_or_create_user(phone)
            merchant = merchant_services.register_merchant(
                user,
                business_name=request.POST.get("business_name", ""),
                category=request.POST.get("category", ""),
                address=request.POST.get("address", ""),
                description=request.POST.get("description", ""),
                phone=phone,
            )
        except ValueError as e:
            messages.error(request, str(e))
            return render(request, "merchant_portal/register_details.html", {"categories": MerchantProfile.CATEGORY_CHOICES})
        del request.session[REGISTER_VERIFIED_SESSION_KEY]
        user.backend = "django.contrib.auth.backends.ModelBackend"
        login(request, user)
        messages.success(request, f"Benvenuto! {merchant.business_name} è in attesa di approvazione dallo staff wid.")
        return redirect("merchant_portal:dashboard")
    return render(request, "merchant_portal/register_details.html", {"categories": MerchantProfile.CATEGORY_CHOICES})


# ─────────────────────────────────────────────────────────────────────────────
# Cruscotto
# ─────────────────────────────────────────────────────────────────────────────
@merchant_staff_required
def dashboard(request):
    mp = request.merchant
    wallet = MerchantWallet.objects.filter(merchant=mp.user).first()
    context = {
        "merchant": mp,
        "staff": request.merchant_staff,
        "wallet": wallet,
        "active_offers": mp.flash_offers.filter(is_active=True, expires_at__gt=timezone.now()).order_by("-started_at"),
        "recent_coupons": mp.coupons.order_by("-created_at")[:10],
    }
    return render(request, "merchant_portal/dashboard.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# Offerte lampo
# ─────────────────────────────────────────────────────────────────────────────
@merchant_staff_required
def flash_offers(request):
    mp = request.merchant
    if request.method == "POST":
        try:
            merchant_services.create_flash_offer(mp, request.POST)
            messages.success(request, "Offerta lampo pubblicata.")
        except merchant_services.FlashOfferError as e:
            messages.error(request, str(e))
        return redirect("merchant_portal:flash_offers")
    context = {
        "merchant": mp,
        "staff": request.merchant_staff,
        "offers": mp.flash_offers.order_by("-started_at")[:30],
        "flash_limit": mp.tier_config["flash_per_day"],
        "flash_used_today": merchant_services.flash_offers_today(mp),
    }
    return render(request, "merchant_portal/flash_offers.html", context)


@merchant_staff_required
def flash_offer_deactivate(request, offer_id):
    if request.method == "POST":
        FlashOffer.objects.filter(id=offer_id, merchant=request.merchant).update(is_active=False)
        messages.success(request, "Offerta disattivata.")
    return redirect("merchant_portal:flash_offers")


# ─────────────────────────────────────────────────────────────────────────────
# Wallet
# ─────────────────────────────────────────────────────────────────────────────
@merchant_staff_required(owner_only=True)
def wallet_view(request):
    mp = request.merchant
    wallet = MerchantWallet.objects.filter(merchant=mp.user).first()
    transactions = WalletTransaction.objects.filter(wallet=wallet).order_by("-created_at")[:50] if wallet else []
    context = {"merchant": mp, "staff": request.merchant_staff, "wallet": wallet, "transactions": transactions}
    return render(request, "merchant_portal/wallet.html", context)


# ─────────────────────────────────────────────────────────────────────────────
# Validazione QR coupon (anche da browser — stesso esito green/orange/red dell'app nativa)
# ─────────────────────────────────────────────────────────────────────────────
@merchant_staff_required
def coupon_validate(request):
    result = None
    if request.method == "POST":
        qr_payload = request.POST.get("qr_payload", "")
        coupon_id = merchant_services.parse_qr_payload(qr_payload)
        try:
            receipt = Decimal(request.POST.get("receipt_value", "0"))
            if receipt <= 0 or not coupon_id:
                raise InvalidOperation
        except InvalidOperation:
            result = {"result": "red", "reason": "QR o importo non validi."}
        else:
            result = merchant_services.validate_and_redeem(request.merchant.user, coupon_id, receipt)
    context = {"merchant": request.merchant, "staff": request.merchant_staff, "result": result}
    template = "merchant_portal/_coupon_result.html" if request.htmx else "merchant_portal/coupon_validate.html"
    return render(request, template, context)


# ─────────────────────────────────────────────────────────────────────────────
# Collaboratori (solo owner)
# ─────────────────────────────────────────────────────────────────────────────
@merchant_staff_required(owner_only=True)
def staff_list(request):
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "invite":
            try:
                services.invite_cashier(request.merchant, request.POST.get("phone_number", ""))
                messages.success(request, "Collaboratore aggiunto.")
            except ValueError as e:
                messages.error(request, str(e))
        elif action == "remove":
            services.remove_cashier(request.merchant, request.POST.get("staff_id"))
            messages.success(request, "Collaboratore rimosso.")
        return redirect("merchant_portal:staff")
    context = {
        "merchant": request.merchant,
        "staff": request.merchant_staff,
        "collaborators": request.merchant.staff.select_related("user").all(),
    }
    return render(request, "merchant_portal/staff.html", context)
