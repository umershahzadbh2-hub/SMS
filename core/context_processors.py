from django.conf import settings
from django.db.utils import DatabaseError

from .models import SchoolProfile


def school(request):
    """School details for every template. Falls back to settings until a profile is saved."""
    try:
        profile = SchoolProfile.objects.first()
    except DatabaseError:  # table not created yet (before migrate)
        profile = None
    return {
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
