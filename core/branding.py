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


def make_desktop_shortcut(exe_path, name, data_dir):
    """Create a Desktop shortcut (with the exe's own icon) to the installed exe.

    Windows only. Runs when the exe path is new (first run, or the exe was moved),
    so a shortcut the client deliberately deleted is not forced back every time.
    """
    import os
    import re
    import subprocess
    import sys

    if os.name != "nt" or not exe_path:
        return
    exe_path = os.path.abspath(exe_path)
    if not exe_path.lower().endswith(".exe") or "onefile_" in exe_path.lower():
        return  # not the real exe (temp-extracted copy), skip

    marker = data_dir / "shortcut.path"
    if marker.exists() and marker.read_text(encoding="utf-8").strip() == exe_path:
        return

    label = re.sub(r'[\\/:*?"<>|]', "", name or "").strip() or "School Management"
    esc = lambda v: v.replace("'", "''")
    script = (
        "$d=[Environment]::GetFolderPath('Desktop');"
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d '%s.lnk'));"
        "$s.TargetPath='%s';$s.WorkingDirectory='%s';$s.IconLocation='%s,0';"
        "$s.Description='%s';$s.Save()"
    ) % (esc(label), esc(exe_path), esc(os.path.dirname(exe_path)), esc(exe_path), esc(label))
    result = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True,
        timeout=30,
        creationflags=0x08000000,  # no console window
    )
    if result.returncode == 0:
        marker.write_text(exe_path, encoding="utf-8")
    else:
        print("Desktop shortcut failed:", result.stderr.decode(errors="ignore")[:300])
