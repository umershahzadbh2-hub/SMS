"""Pre-fill the school profile from the bundled client_branding folder (first run only)."""
import json
import shutil

from django.conf import settings


def seed_branding():
    folder = settings.BASE_DIR / "client_branding"
    config_file = folder / "config.json"
    if not config_file.is_file():
        return

    from .models import SchoolProfile

    if SchoolProfile.objects.exists():  # never overwrite what the client already saved
        return

    cfg = json.loads(config_file.read_text(encoding="utf-8"))
    profile = SchoolProfile(
        name=cfg.get("name") or settings.SCHOOL_NAME,
        tagline=cfg.get("tagline", ""),
        address=cfg.get("address", ""),
        phone=cfg.get("phone", ""),
        email=cfg.get("email", ""),
        principal_name=cfg.get("principal_name", ""),
        currency=cfg.get("currency") or settings.CURRENCY,
    )
    logo = folder / "logo.png"
    if logo.is_file():
        target_dir = settings.MEDIA_ROOT / "school"
        target_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(logo, target_dir / "logo.png")
        profile.logo = "school/logo.png"
    profile.save()
