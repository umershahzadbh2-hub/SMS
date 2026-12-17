"""Backup and restore of the whole school record (database + uploaded photos).

A backup is ONE zip file:
    manifest.json   - marks it as a School Management backup
    db.sqlite3      - a consistent copy of the database
    media/...       - school logo and student photos

Restore copies the database back INTO the running database (sqlite's own
backup API), so no file has to be replaced while the app is open. This also
works on Windows.
"""
import json
import re
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.utils import timezone

APP_MARK = "school-management-backup"
MAX_BACKUPS = 3  # older backups are deleted automatically
NAME_RE = re.compile(r"^school_backup_[0-9A-Za-z_\-]+\.zip$")


class BackupError(Exception):
    """A problem that can be shown to the user as it is."""


def backup_dir():
    path = Path(settings.BACKUP_DIR)
    path.mkdir(parents=True, exist_ok=True)
    return path


def backup_path(name):
    """Path of a saved backup by file name. Refuses anything but our own names."""
    if not NAME_RE.match(name or ""):
        raise BackupError("Invalid backup name.")
    path = backup_dir() / name
    if not path.is_file():
        raise BackupError("That backup file was not found.")
    return path


def list_backups():
    """Saved backups, newest first."""
    rows = []
    for path in backup_dir().glob("school_backup_*.zip"):
        if not NAME_RE.match(path.name):
            continue
        stat = path.stat()
        rows.append(
            {
                "name": path.name,
                "size": stat.st_size,
                "created": datetime.fromtimestamp(stat.st_mtime, timezone.get_current_timezone()),
            }
        )
    rows.sort(key=lambda r: r["created"], reverse=True)
    return rows


def last_backup_age_days():
    """Days since the newest backup, or None if there is none."""
    rows = list_backups()
    if not rows:
        return None
    return (timezone.now() - rows[0]["created"]).days


def _copy_live_db_to(target_file):
    """Consistent copy of the live database (safe while the app is running)."""
    connection.ensure_connection()
    dest = sqlite3.connect(str(target_file))
    try:
        connection.connection.backup(dest)
    finally:
        dest.close()


def prune_backups(keep=()):
    """Delete the oldest backups so that only MAX_BACKUPS stay. Names in `keep`
    are never deleted."""
    rows = list_backups()
    extra = len(rows) - MAX_BACKUPS
    for row in reversed(rows):  # oldest first
        if extra <= 0:
            break
        if row["name"] not in keep:
            (backup_dir() / row["name"]).unlink(missing_ok=True)
            extra -= 1


def create_backup(label="", keep=()):
    """Make a new backup zip in the backups folder. Returns its file name."""
    stamp = timezone.localtime().strftime("%Y-%m-%d_%H-%M-%S")
    suffix = f"_{label}" if label else ""
    final = backup_dir() / f"school_backup_{stamp}{suffix}.zip"
    n = 1
    while final.exists():  # two backups in the same second
        n += 1
        final = backup_dir() / f"school_backup_{stamp}{suffix}_{n}.zip"
    partial = final.with_suffix(".zip.part")
    media = Path(settings.MEDIA_ROOT)
    try:
        with tempfile.TemporaryDirectory(dir=backup_dir()) as tmp:
            db_copy = Path(tmp) / "db.sqlite3"
            _copy_live_db_to(db_copy)
            with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr(
                    "manifest.json",
                    json.dumps(
                        {"app": APP_MARK, "format": 1, "created": timezone.now().isoformat()}
                    ),
                )
                zf.write(db_copy, "db.sqlite3")
                if media.is_dir():
                    for f in media.rglob("*"):
                        if f.is_file():
                            zf.write(f, "media/" + f.relative_to(media).as_posix())
        partial.replace(final)
    finally:
        if partial.exists():
            partial.unlink()
    prune_backups(keep={final.name, *keep})
    return final.name


def _safe_member(name):
    return not (name.startswith(("/", "\\")) or ".." in Path(name).parts or ":" in name)


def check_backup(zip_path, work_dir):
    """Check a zip is a usable backup. Returns the path of the extracted database."""
    zip_path = Path(zip_path)
    if not zipfile.is_zipfile(zip_path):
        raise BackupError("This is not a backup file (not a zip).")
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        if "manifest.json" not in names or "db.sqlite3" not in names:
            raise BackupError("This zip is not a School Management backup.")
        try:
            if json.loads(zf.read("manifest.json")).get("app") != APP_MARK:
                raise ValueError
        except ValueError:
            raise BackupError("This zip is not a School Management backup.")
        if not all(_safe_member(n) for n in names):
            raise BackupError("This backup file looks unsafe and was not used.")
        zf.extract("db.sqlite3", work_dir)
    db_file = Path(work_dir) / "db.sqlite3"
    try:
        src = sqlite3.connect(f"file:{db_file.as_posix()}?mode=ro", uri=True)
        try:
            if src.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise BackupError("The database inside this backup is damaged.")
            tables = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "django_migrations" not in tables or "students_student" not in tables:
                raise BackupError("This backup does not contain the school data.")
            applied = set(src.execute("SELECT app, name FROM django_migrations"))
        finally:
            src.close()
    except sqlite3.DatabaseError:
        raise BackupError("The database inside this backup cannot be read.")
    known = set(MigrationLoader(None, ignore_no_migrations=True).disk_migrations)
    known_apps = {app for app, _ in known}
    if any(app in known_apps and (app, name) not in known for app, name in applied):
        raise BackupError(
            "This backup was made by a newer version of the program. Update the program first."
        )
    return db_file


def restore_backup(zip_path):
    """Replace ALL current data with the backup. Returns the name of the safety
    backup of the data that was replaced."""
    with tempfile.TemporaryDirectory(dir=backup_dir()) as tmp:
        db_file = check_backup(zip_path, tmp)
        # safety copy so a wrong restore can be undone; keep the file being restored
        safety = create_backup("before-restore", keep={Path(zip_path).name})

        src = sqlite3.connect(str(db_file))
        try:
            connection.ensure_connection()
            src.backup(connection.connection)
        finally:
            src.close()

        media = Path(settings.MEDIA_ROOT)
        staged = Path(tmp) / "media"
        staged.mkdir()
        with zipfile.ZipFile(zip_path) as zf:
            for name in zf.namelist():
                if name.startswith("media/") and not name.endswith("/"):
                    target = staged / name[len("media/"):]
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(name) as fin, open(target, "wb") as fout:
                        shutil.copyfileobj(fin, fout)
        shutil.rmtree(media, ignore_errors=True)
        media.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(staged, media, dirs_exist_ok=True)

    # A backup from an older version gets the newer tables added.
    call_command("migrate", interactive=False, verbosity=0)
    prune_backups(keep={safety})
    return safety
