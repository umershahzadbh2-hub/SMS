from django.conf import settings
from django.db.utils import DatabaseError

from .lan import is_local_request, lan_ip
from .models import SchoolProfile


def school(request):
    """School details for every template. Falls back to settings until a profile is saved."""
    try:
        profile = SchoolProfile.objects.first()
    except DatabaseError:  # table not created yet (before migrate)
        profile = None
    is_local = is_local_request(request)
    lan_ip_now = lan_ip() if (settings.LAN_MODE and settings.SHOW_LAN_INFO and is_local) else None
    return {
        "LAN_MODE": settings.LAN_MODE,
        "IS_LOCAL_PC": is_local,
        "LAN_URL": f"http://{lan_ip_now}:8000/" if lan_ip_now else "",
        "SCHOOL_NAME": (profile and profile.name) or settings.SCHOOL_NAME,
        "SCHOOL_ADDRESS": (profile and profile.address) or settings.SCHOOL_ADDRESS,
        "SCHOOL_TAGLINE": profile.tagline if profile else "",
        "SCHOOL_PHONE": profile.phone if profile else "",
        "SCHOOL_EMAIL": profile.email if profile else "",
        "PRINCIPAL_NAME": profile.principal_name if profile else "",
        "SCHOOL_LOGO": profile.logo.url if profile and profile.logo else "",
        "CURRENCY": (profile and profile.currency) or settings.CURRENCY,
        "DESKTOP_APP": settings.DESKTOP_APP,
        "APP_VERSION": settings.APP_VERSION,
    }
