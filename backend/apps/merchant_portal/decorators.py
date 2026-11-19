"""wid — Decoratori di accesso per il portale merchant (sessione web, non JWT)."""
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect

from .services import get_staff_for_user


def merchant_staff_required(view_func=None, *, owner_only=False):
    def decorator(fn):
        @wraps(fn)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path(), login_url="merchant_portal:login")
            staff = get_staff_for_user(request.user)
            if not staff or (owner_only and not staff.is_owner):
                return redirect("merchant_portal:login")
            request.merchant_staff = staff
            request.merchant = staff.merchant
            return fn(request, *args, **kwargs)
        return wrapped

    if view_func is not None:
        return decorator(view_func)
    return decorator
