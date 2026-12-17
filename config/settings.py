import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- desktop exe data folder
# When run as the packaged desktop app (launcher.py sets SCHOOL_DATA_DIR), the
# database, media uploads and collected static files live OUTSIDE the exe, in a
# normal folder in the user's home directory, so they survive reinstalls/updates.
DATA_DIR = Path(os.environ.get("SCHOOL_DATA_DIR", BASE_DIR))
DATA_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- core
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "change-me-in-production")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "*" if DEBUG else "").split(",")
    if h.strip()
]
CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if o.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",
    "academics",
    "students",
    "fees",
    "exams",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.school",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ---------------------------------------------------------------- i18n
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Karachi"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------- files
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = DATA_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = DATA_DIR / "media"
BACKUP_DIR = DATA_DIR / "backups"  # Backup & Restore page saves its zip files here

DESKTOP_APP = os.environ.get("SCHOOL_DESKTOP_APP") == "1"

if DESKTOP_APP:
    # Serve static files from inside the exe itself (no separate web server).
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
    STORAGES = {
        "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------- auth
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"

# ---------------------------------------------------------------- version
# Single source of truth: the VERSION file in the project root (e.g. 1.0.0).
try:
    APP_VERSION = (BASE_DIR / "VERSION").read_text(encoding="utf-8").strip() or "1.0.0"
except OSError:
    APP_VERSION = "1.0.0"

# ---------------------------------------------------------------- school
SCHOOL_NAME = os.environ.get("SCHOOL_NAME", "My School")
SCHOOL_ADDRESS = os.environ.get("SCHOOL_ADDRESS", "")
CURRENCY = os.environ.get("SCHOOL_CURRENCY", "Rs")
# A student passes a subject (and the exam) at or above this percentage.
PASS_PERCENTAGE = 40

if not DEBUG:
    SESSION_COOKIE_SECURE = os.environ.get("DJANGO_HTTPS", "0") == "1"
    CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE

# ---------------------------------------------------------------- Android / Termux
# Phone shared storage (/storage/emulated/0) does not support file locking, which
# makes photo uploads fail with "OSError: [Errno 38] Function not implemented".
# These wrappers ignore that error. Harmless on normal servers.
from django.core.files import locks as _locks  # noqa: E402


def _ignore_lock_errors(func, default):
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except OSError:
            return default
    return wrapper


_locks.lock = _ignore_lock_errors(_locks.lock, True)
_locks.unlock = _ignore_lock_errors(_locks.unlock, True)
