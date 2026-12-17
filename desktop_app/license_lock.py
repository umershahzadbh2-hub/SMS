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

    return True, ""
