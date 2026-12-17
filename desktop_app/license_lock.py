"""
Single-machine license lock.

How it works
------------
1. Every time the app starts, a "fingerprint" is computed from hardware
   identifiers that normally do not change for a given PC (BIOS/product
   UUID + disk serial + a MAC-derived id), then hashed down to a short code.
2. A signed license file (license.lic) must exist in the data folder,
   containing that exact fingerprint (and optionally an expiry date),
   signed with the developer's PRIVATE Ed25519 key.
3. This file only holds the PUBLIC key, which can only VERIFY a
   signature, never CREATE one. So even if someone extracts this file
   from the compiled exe, they cannot forge a new license.lic for a
   different machine -- only whoever holds private_key.pem
   (see generate_license_tool.py, which must NOT be shipped with the
   exe) can issue a valid license.

If no valid license is found, the app refuses to start and shows this
machine's fingerprint, so the user can send it to you for a license.
"""
import base64
import datetime
import hashlib
import hmac
import json
import os
import platform
import subprocess
import uuid
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

# Paste the public key printed by `generate_license_tool.py --init-keys`
# here before building the exe with Nuitka. Safe to leave inside the exe.
PUBLIC_KEY_B64 = "DqIVQVThfovkirRatsusNg+VpYpnNaf5ilHFidAboEg="


def _run(cmd):
    """Run a short-lived shell command and return its stdout, or "" on failure."""
    try:
        out = subprocess.check_output(
            cmd, shell=True, stderr=subprocess.DEVNULL, timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return out.decode(errors="ignore").strip()
    except Exception:
        return ""


def _windows_ids():
    product_uuid = _run("wmic csproduct get uuid")
    disk_serial = _run("wmic diskdrive get serialnumber")
    return product_uuid, disk_serial


def get_fingerprint():
    """A short, stable id for this specific PC."""
    parts = [platform.node(), str(uuid.getnode())]  # hostname + MAC-derived id
    if platform.system() == "Windows":
        parts.extend(_windows_ids())
    raw = "|".join(p for p in parts if p)
    return hashlib.sha256(raw.encode()).hexdigest()[:32].upper()


def _license_path():
    data_dir = Path(os.environ.get("SCHOOL_DATA_DIR", str(Path.home() / "SchoolManagementData")))
    return data_dir / "license.lic"


def _clock_was_set_back(fp, signature):
    """True if the PC date is older than the last date this license was used."""
    data_dir = _license_path().parent
    state = data_dir / ".lastseen"
    database = data_dir / "db.sqlite3"
    key = (fp + PUBLIC_KEY_B64).encode()
    license_id = hashlib.sha256(signature).hexdigest()
    today = datetime.date.today()

    def used_on(path):
        return datetime.date.fromtimestamp(path.stat().st_mtime) if path.exists() else today

    def save(day):
        text = f"{license_id}|{day.isoformat()}"
        mac = hmac.new(key, text.encode(), hashlib.sha256).hexdigest()
        state.write_text(f"{text}|{mac}", encoding="utf-8")

    if state.exists():
        try:
            saved_id, day, mac = state.read_text(encoding="utf-8").split("|")
            good = hmac.new(key, f"{saved_id}|{day}".encode(), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(mac, good):
                return True
            last = datetime.date.fromisoformat(day)
        except ValueError:
            return True
        if saved_id != license_id:
            # A new license from the provider resets the record.
            if database.exists():
                os.utime(database)
            save(today)
            return False
        last = max(last, used_on(database))
    else:
        last = used_on(database)

    # One day of slack for time zone changes.
    if today < last - datetime.timedelta(days=1):
        return True
    save(max(last, today))
    return False


def check_license():
    """Returns (ok: bool, message: str). message is only meant to be shown
    to the user when ok is False."""
    fp = get_fingerprint()
    path = _license_path()

    if not path.exists():
        return False, (
            "This copy is not licensed for this computer yet.\n\n"
            f"Machine ID:\n{fp}\n\n"
            "Please send this Machine ID to the software provider to "
            "receive a license.lic file, then place that file in:\n"
            f"{path.parent}"
        )

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        data = payload["data"].encode()
        sig = base64.b64decode(payload["sig"])
        public_key = Ed25519PublicKey.from_public_bytes(base64.b64decode(PUBLIC_KEY_B64))
        public_key.verify(sig, data)  # raises InvalidSignature if tampered/forged
        info = json.loads(data.decode())
    except (InvalidSignature, Exception):
        return False, (
            "The license file is invalid or corrupted.\n\n"
            "Please contact the software provider for a new license.lic."
        )

    if info.get("fingerprint") != fp:
        return False, (
            "This license file was issued for a different computer.\n\n"
            f"Machine ID:\n{fp}\n\n"
            "Please request a license.lic for this Machine ID."
        )

    expiry = info.get("expiry")
    if expiry and datetime.date.today().isoformat() > expiry:
        return False, f"This license expired on {expiry}.\nPlease contact the software provider to renew."

    if expiry and _clock_was_set_back(fp, sig):
        return False, (
            "The computer date appears to have been set back.\n\n"
            "Please correct the date and open the software again. If the date is "
            "already correct, contact the software provider for a new license.lic."
        )

    return True, ""
