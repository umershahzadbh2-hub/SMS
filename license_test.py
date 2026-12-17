#!/usr/bin/env python3
"""
Termux-friendly test for the license-lock system -- no Windows needed.

This tests the pure-Python parts: computing a fingerprint for THIS device
(your phone, inside Termux), signing a license for it, and verifying it
through your real desktop_app/license_lock.py. It does NOT test the actual
Windows .exe -- that part still needs an actual Windows PC.

Run this from inside your project folder (the one that contains the
desktop_app folder), and pass the path to your private_key.pem:

    python license_test.py "/storage/emulated/0/Books/Operating System/private_key.pem"
"""
import base64
import json
import os
import shutil
import sys
import tempfile

if len(sys.argv) != 2:
    print('Usage: python license_test.py "/path/to/private_key.pem"')
    sys.exit(1)

PRIVATE_KEY_PATH = sys.argv[1]
if not os.path.isfile(PRIVATE_KEY_PATH):
    print(f"Can't find private_key.pem at: {PRIVATE_KEY_PATH}")
    sys.exit(1)

# Use a throwaway folder as the "data dir" for this test only, so it never
# touches any real SchoolManagementData folder.
TEST_DATA_DIR = os.path.join(tempfile.gettempdir(), "license_test_data")
shutil.rmtree(TEST_DATA_DIR, ignore_errors=True)
os.makedirs(TEST_DATA_DIR, exist_ok=True)
os.environ["SCHOOL_DATA_DIR"] = TEST_DATA_DIR

sys.path.insert(0, os.path.join(os.getcwd(), "desktop_app"))
try:
    import license_lock  # noqa: E402
except ImportError:
    print("Could not import desktop_app/license_lock.py.")
    print("Make sure you run this command from inside the project folder")
    print("that directly contains the 'desktop_app' folder.")
    sys.exit(1)

from cryptography.hazmat.primitives import serialization  # noqa: E402

print("=" * 55)
print("STEP 1: No license file yet -- this should say NOT licensed")
print("=" * 55)
ok, msg = license_lock.check_license()
print("Licensed:", ok)
print(msg)
if ok:
    print("\n!! Unexpected: it should not be licensed yet. Stopping.")
    sys.exit(1)

fingerprint = license_lock.get_fingerprint()
print("\nFingerprint computed for this phone/Termux session:", fingerprint)

print("\n" + "=" * 55)
print("STEP 2: Issuing a license for this fingerprint")
print("=" * 55)
key = serialization.load_pem_private_key(open(PRIVATE_KEY_PATH, "rb").read(), password=None)
data = json.dumps({"fingerprint": fingerprint, "expiry": None}, separators=(",", ":")).encode()
signature = key.sign(data)
license_path = os.path.join(TEST_DATA_DIR, "license.lic")
with open(license_path, "w", encoding="utf-8") as f:
    json.dump({"data": data.decode(), "sig": base64.b64encode(signature).decode()}, f)
print("Wrote a test license.lic to:", license_path)

print("\n" + "=" * 55)
print("STEP 3: Checking again -- this should now say LICENSED")
print("=" * 55)
ok, msg = license_lock.check_license()
print("Licensed:", ok)
if ok:
    print(">>> SUCCESS -- the license-lock logic works correctly. <<<")
else:
    print(">>> FAILED:", msg)

print("\n" + "=" * 55)
print("STEP 4: Tampering check -- a license for a DIFFERENT fingerprint")
print("         should be REJECTED")
print("=" * 55)
bad_data = json.dumps({"fingerprint": "0" * 32, "expiry": None}, separators=(",", ":")).encode()
bad_sig = key.sign(bad_data)
with open(license_path, "w", encoding="utf-8") as f:
    json.dump({"data": bad_data.decode(), "sig": base64.b64encode(bad_sig).decode()}, f)
ok, msg = license_lock.check_license()
print("Licensed (should be False):", ok)
print(msg)

shutil.rmtree(TEST_DATA_DIR, ignore_errors=True)
print("\nDone -- test data cleaned up. Your real SchoolManagementData folder was not touched.")
