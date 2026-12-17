"""
Desktop launcher for the School Management System.

What this does, in order:
1. Picks a data folder in the user's home directory (outside the exe) to
   hold the database, uploaded photos/logo and collected static files, so
   nothing is lost when the exe is replaced by a newer build.
2. Runs Django's "migrate" so the database/tables exist on first run.
3. Creates a default admin login on first run only, if none exists yet.
4. Collects static files into the data folder (first run / after updates).
5. Starts a production-grade web server (waitress) on 127.0.0.1.
6. Opens the app in its own Google Chrome app window (no address bar or tabs);
   uses the default browser if Chrome is not installed.

This file is the entry point Nuitka compiles into the .exe. It is NOT the
Django app itself -- it just configures and starts it, the same way
manage.py would, but with desktop-friendly defaults.
"""
import os
import sys
import threading
import time
import webbrowser
from pathlib import Path

from license_lock import check_license

# ---------------------------------------------------------------- paths
# When Nuitka --onefile runs the exe, it extracts everything next to this
# file at runtime; sys.argv[0] / __file__ both resolve correctly for that.
APP_DIR = Path(__file__).resolve().parent.parent  # project root (contains manage.py)
sys.path.insert(0, str(APP_DIR))

# Data folder lives in the user's home directory, e.g.
# C:\Users\<name>\SchoolManagementData -- NOT inside the exe.
DATA_DIR = Path.home() / "SchoolManagementData"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- no console window
# The exe is built without a console window (--windows-console-mode=disable), so
# Python has no stdout/stderr. Send everything to a log file instead; it also
# keeps print() and error traces from crashing the app.
LOG_FILE = DATA_DIR / "SchoolManagement.log"
try:
    if LOG_FILE.exists() and LOG_FILE.stat().st_size > 1_000_000:
        LOG_FILE.write_text("", encoding="utf-8")  # keep the log small
    if sys.stdout is None or sys.stderr is None:
        _log = open(LOG_FILE, "a", buffering=1, encoding="utf-8")
        sys.stdout = sys.stdout or _log
        sys.stderr = sys.stderr or _log
except OSError:
    _null = open(os.devnull, "w")
    sys.stdout = sys.stdout or _null
    sys.stderr = sys.stderr or _null


def show_message(text, error=False):
    """Pop-up window on Windows (there is no console to print to). Silent elsewhere."""
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(
            0, text, "School Management System", 0x10 if error else 0x40
        )
    except Exception:
        print(text)


os.environ.setdefault("SCHOOL_DATA_DIR", str(DATA_DIR))
os.environ.setdefault("SCHOOL_DESKTOP_APP", "1")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("DJANGO_DEBUG", "0")
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")

# A per-install random secret key, generated once and then reused, so
# login sessions don't invalidate every time the app restarts.
secret_file = DATA_DIR / "secret.key"
if not secret_file.exists():
    from django.core.management.utils import get_random_secret_key
    secret_file.write_text(get_random_secret_key(), encoding="utf-8")
os.environ.setdefault("DJANGO_SECRET_KEY", secret_file.read_text(encoding="utf-8").strip())

import django  # noqa: E402

django.setup()

from django.core.management import call_command  # noqa: E402

from django.conf import settings as dj_settings  # noqa: E402

HOST = "127.0.0.1"  # this PC (used to open the app and to detect a second launch)
PORT = 8000
URL = f"http://{HOST}:{PORT}/"
LAN_MODE = dj_settings.LAN_MODE
BIND_HOST = "0.0.0.0" if LAN_MODE else HOST  # 0.0.0.0 = also reachable from other PCs
# If another program has port 8000, a single PC can simply use the next free one.
# LAN mode stays on 8000 because other PCs and the firewall rule use that number.
PORTS = [PORT] if LAN_MODE else list(range(PORT, PORT + 11))


def first_login_password():
    """Password for the first admin login.

    1. "admin_password" from client_branding/config.json, if the developer set one.
    2. LAN mode without one: a random password (other PCs can reach the login page,
       so the well-known default must not be used). Saved in FIRST_LOGIN.txt.
    3. Otherwise the old default, admin123 (single PC).
    """
    import json
    import secrets

    try:
        cfg = json.loads((dj_settings.BASE_DIR / "client_branding" / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cfg = {}
    if cfg.get("admin_password"):
        return str(cfg["admin_password"])
    if LAN_MODE:
        alphabet = "abcdefghjkmnpqrstuvwxyz23456789"  # no look-alike characters
        password = "".join(secrets.choice(alphabet) for _ in range(8))
        (DATA_DIR / "FIRST_LOGIN.txt").write_text(
            f"username: admin\npassword: {password}\n\n"
            "Change the password after logging in, then delete this file.\n",
            encoding="utf-8",
        )
        return password
    return "admin123"


def open_firewall_for_lan():
    """LAN mode: allow other PCs on this network to reach the app (asks Windows once).

    Needs administrator rights, so Windows shows one Yes/No prompt. Only the local
    network (subnet) is allowed in. Tried on up to 3 runs, never stops the app.
    """
    if os.name != "nt" or not LAN_MODE:
        return
    import subprocess

    done = DATA_DIR / "firewall.done"
    tries = DATA_DIR / "firewall.tries"
    if done.exists():
        return
    count = int(tries.read_text() or 0) if tries.exists() else 0
    if count >= 3:
        return
    tries.write_text(str(count + 1))
    show_message(
        "Other PCs need permission to reach this PC.\n\n"
        "Windows will now ask one question. Please click YES."
    )
    rule = (
        f'advfirewall firewall add rule name="School Management LAN" dir=in action=allow '
        f"protocol=TCP localport={PORT} remoteip=localsubnet profile=any"
    )
    script = f"$p = Start-Process netsh -ArgumentList '{rule}' -Verb RunAs -Wait -PassThru; exit $p.ExitCode"
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            timeout=120,
            creationflags=0x08000000,  # no console window
        )
        if result.returncode == 0:
            done.write_text("ok")
    except Exception:
        import traceback

        traceback.print_exc()


def write_lan_address():
    from core.lan import lan_ip

    ip = lan_ip()
    if not ip:
        print("LAN mode is on, but no network address was found. Check the network cable/WiFi.")
        return
    address = f"http://{ip}:{PORT}/"
    (DATA_DIR / "LAN_ADDRESS.txt").write_text(
        f"Other PCs on this network: open this address in a browser:\n{address}\n", encoding="utf-8"
    )
    print(f"LAN mode: other PCs open {address}")


def prepare():
    print("Preparing School Management System...")
    call_command("migrate", interactive=False, verbosity=0)
    call_command("collectstatic", interactive=False, verbosity=0)

    from core.branding import seed_branding

    seed_branding()  # client's name + logo, first run only

    from django.contrib.auth import get_user_model

    User = get_user_model()
    if not User.objects.filter(is_superuser=True).exists():
        password = first_login_password()
        User.objects.create_superuser("admin", "", password)
        print("Created first-time login -> username: admin")
        show_message(
            f"First-time login\n\nUsername: admin\nPassword: {password}\n\n"
            "Please change this password after logging in "
            "(sidebar > Account > Change Password)."
        )


def create_shortcut():
    """Desktop shortcut to this exe (compiled exe only). Never stops the app if it fails."""
    try:
        if "__compiled__" not in globals():
            return  # running from source, not the real exe
        exe = getattr(__compiled__, "original_argv0", None) or sys.argv[0]
        from core.branding import make_desktop_shortcut
        from core.models import SchoolProfile

        profile = SchoolProfile.objects.first()
        make_desktop_shortcut(exe, profile.name if profile else "", DATA_DIR)
    except Exception:
        import traceback

        traceback.print_exc()


def find_chrome():
    """Path of Google Chrome on this PC, or None if it is not installed."""
    import shutil

    found = []
    try:
        import winreg  # Windows only

        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(
                    root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"
                ) as key:
                    found.append(Path(winreg.QueryValue(key, None)))
            except OSError:
                pass
    except ImportError:
        pass
    for env in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            found.append(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe")
    for name in ("chrome", "google-chrome", "chromium"):
        path = shutil.which(name)
        if path:
            found.append(Path(path))
    for path in found:
        if path.is_file():
            return str(path)
    return None


def open_in_browser():
    """Open the app in a Chrome app window; use the default browser if Chrome is missing."""
    import subprocess

    chrome = find_chrome()
    if chrome:
        try:
            # --app = a clean app window: no address bar, no tabs, no bookmarks.
            subprocess.Popen([chrome, f"--app={URL}"])
            return
        except OSError:
            pass
    webbrowser.open(URL)


def open_browser_when_ready():
    import urllib.request

    for _ in range(60):
        try:
            urllib.request.urlopen(URL, timeout=1)
            break
        except Exception:
            time.sleep(0.5)
    open_in_browser()


def is_our_app(port):
    """True if the program answering on this port is this application."""
    import http.client

    conn = http.client.HTTPConnection(HOST, port, timeout=3)
    try:
        conn.request("GET", "/accounts/login/")
        return conn.getresponse().getheader("X-School-App") == "1"
    except (OSError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def port_is_free(port):
    import socket

    with socket.socket() as probe:
        probe.settimeout(0.5)
        if probe.connect_ex((HOST, port)) == 0:
            return False  # something is already answering there
    with socket.socket() as probe:
        if os.name != "nt":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((BIND_HOST, port))
        except OSError:
            return False
    return True


def use_port(port):
    global PORT, URL
    PORT, URL = port, f"http://{HOST}:{port}/"


def main():
    # Double-clicking the icon again just brings the app up in the browser.
    for port in PORTS:
        if not port_is_free(port) and is_our_app(port):
            use_port(port)
            open_in_browser()
            return

    licensed, license_message = check_license()
    if not licensed:
        show_message(license_message, error=True)
        raise SystemExit(1)

    free = next((port for port in PORTS if port_is_free(port)), None)
    if free is None:
        show_message(
            "The application could not start because another program is using "
            f"port {PORT}.\n\nClose that program or restart the computer, then try again.",
            error=True,
        )
        raise SystemExit(1)
    use_port(free)

    try:
        prepare()
        create_shortcut()
        if LAN_MODE:
            open_firewall_for_lan()
            write_lan_address()

        from waitress import serve
        from config.wsgi import application

        threading.Thread(target=open_browser_when_ready, daemon=True).start()

        print(f"School Management System is running at {URL}")
        print("Stop it with the 'Exit application' button in the app sidebar.")
        serve(application, host=BIND_HOST, port=PORT)
    except Exception:
        import traceback

        traceback.print_exc()
        show_message(
            "The application could not start.\n\n"
            f"Details were saved in:\n{LOG_FILE}",
            error=True,
        )
        raise SystemExit(1)


if __name__ == "__main__":
    main()
