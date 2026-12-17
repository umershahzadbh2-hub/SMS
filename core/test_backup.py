import shutil
import tempfile
import zipfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings
from django.urls import reverse

from academics.models import SchoolClass
from core import backup
from students.models import Student


class BackupTests(TransactionTestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.media = self.tmp / "media"
        self.media.mkdir()
        self.override = override_settings(BACKUP_DIR=self.tmp / "backups", MEDIA_ROOT=self.media)
        self.override.enable()
        User = get_user_model()
        self.admin = User.objects.create_superuser("boss", "", "pass12345")
        self.staff = User.objects.create_user("clerk", password="pass12345", is_staff=True)
        self.plain = User.objects.create_user("plain", password="pass12345")
        self.klass = SchoolClass.objects.create(name="Class 1")

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def add_student(self, name):
        return Student.objects.create(
            school_class=self.klass, name=name, father_name="F", gender="M"
        )

    def test_backup_contains_database_and_photos(self):
        (self.media / "logo.png").write_bytes(b"logo")
        name = backup.create_backup()
        with zipfile.ZipFile(backup.backup_path(name)) as zf:
            names = zf.namelist()
        self.assertIn("manifest.json", names)
        self.assertIn("db.sqlite3", names)
        self.assertIn("media/logo.png", names)

    def test_restore_brings_back_old_data_and_photos(self):
        self.add_student("Ali")
        (self.media / "ali.png").write_bytes(b"ali")
        name = backup.create_backup()
        self.add_student("Sara")
        (self.media / "ali.png").unlink()
        (self.media / "new.png").write_bytes(b"new")

        safety = backup.restore_backup(backup.backup_path(name))

        self.assertEqual(list(Student.objects.values_list("name", flat=True)), ["Ali"])
        self.assertTrue((self.media / "ali.png").exists())
        self.assertFalse((self.media / "new.png").exists())
        # the data that was replaced is kept in a safety backup
        self.assertIn("before-restore", safety)
        backup.restore_backup(backup.backup_path(safety))
        self.assertEqual(Student.objects.count(), 2)

    def test_bad_files_are_refused(self):
        bad = self.tmp / "x.zip"
        bad.write_bytes(b"not a zip")
        with self.assertRaises(backup.BackupError):
            backup.restore_backup(bad)
        other = self.tmp / "other.zip"
        with zipfile.ZipFile(other, "w") as zf:
            zf.writestr("hello.txt", "hi")
        with self.assertRaises(backup.BackupError):
            backup.restore_backup(other)

    def test_backup_name_cannot_escape_folder(self):
        for bad in ("../db.sqlite3", "school_backup_x/../../y.zip", "other.zip"):
            with self.assertRaises(backup.BackupError):
                backup.backup_path(bad)

    def test_only_staff_can_open_backup_page(self):
        self.client.force_login(self.plain)
        self.assertRedirects(self.client.get(reverse("backup")), reverse("dashboard"))
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse("backup")).status_code, 200)

    def test_backup_now_button_and_download(self):
        self.client.force_login(self.staff)
        self.client.post(reverse("backup_create"))
        rows = backup.list_backups()
        self.assertEqual(len(rows), 1)
        resp = self.client.get(reverse("backup_download", args=[rows[0]["name"]]))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("attachment", resp["Content-Disposition"])

    def test_restore_needs_superuser_and_typed_confirmation(self):
        self.add_student("Ali")
        name = backup.create_backup()
        self.add_student("Sara")
        # staff (not superuser): refused
        self.client.force_login(self.staff)
        self.client.post(reverse("backup_restore"), {"saved": name, "confirm": "RESTORE"})
        self.assertEqual(Student.objects.count(), 2)
        # superuser without the word: refused
        self.client.force_login(self.admin)
        self.client.post(reverse("backup_restore"), {"saved": name, "confirm": "yes"})
        self.assertEqual(Student.objects.count(), 2)
        # superuser with the word: restored
        resp = self.client.post(reverse("backup_restore"), {"saved": name, "confirm": "RESTORE"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Restore complete")
        self.assertEqual(Student.objects.count(), 1)

    def test_dashboard_reminder(self):
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse("dashboard")), "No backup has been made yet")
        backup.create_backup()
        self.assertNotContains(self.client.get(reverse("dashboard")), "No backup has been made yet")

    def test_only_latest_three_backups_are_kept(self):
        names = [backup.create_backup() for _ in range(5)]
        saved = {r["name"] for r in backup.list_backups()}
        self.assertEqual(len(saved), 3)
        self.assertIn(names[-1], saved)

    def test_restoring_oldest_backup_still_works_with_limit(self):
        self.add_student("Ali")
        (self.media / "ali.png").write_bytes(b"ali")
        oldest = backup.create_backup()
        backup.create_backup()
        backup.create_backup()
        safety = backup.restore_backup(backup.backup_path(oldest))
        self.assertTrue((self.media / "ali.png").exists())
        saved = {r["name"] for r in backup.list_backups()}
        self.assertEqual(len(saved), 3)
        self.assertIn(safety, saved)
