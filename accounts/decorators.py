from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect


def _deny(request, message):
    messages.error(request, message)
    return redirect("dashboard")


def superuser_required(view_func):
    """Login required, and only a superuser (Administrator) may enter.

    Anyone else is sent to the dashboard with an error message.
    """

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not request.user.is_superuser:
            return _deny(request, "Is page ki ijazat sirf Administrator ko hai.")
        return view_func(request, *args, **kwargs)

    return wrapper


def perm_required(*perms):
    """Login required, and the user must hold every permission in `perms`
    (e.g. "fees.add_payment"). Superusers always pass (Django's has_perms).

    Do NOT put this on the dashboard view: failures redirect to the
    dashboard, so that would loop forever.
    """

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not request.user.has_perms(perms):
                return _deny(request, "Aap ko is page ki ijazat nahi hai.")
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator
