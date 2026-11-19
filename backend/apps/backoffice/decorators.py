"""wid — Accesso back-office: account staff attivo + 2FA TOTP verificata nella sessione."""
from functools import wraps

from django.shortcuts import redirect

TOTP_SESSION_KEY = "backoffice_2fa_ok"


def staff_required(view_func=None, *, roles=None):
    def decorator(fn):
        @wraps(fn)
        def wrapped(request, *args, **kwargs):
            staff = getattr(request.user, "staff_profile", None) if request.user.is_authenticated else None
            if not request.user.is_authenticated or not staff or not staff.is_active:
                return redirect("backoffice:login")
            if not staff.totp_enabled:
                return redirect("backoffice:totp_setup")
            if not request.session.get(TOTP_SESSION_KEY):
                return redirect("backoffice:totp_verify")
            if roles and staff.role not in roles:
                return redirect("backoffice:dashboard")
            request.staff_profile = staff
            return fn(request, *args, **kwargs)
        return wrapped

    if view_func is not None:
        return decorator(view_func)
    return decorator
