import shutil
import tempfile
from decimal import Decimal
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings
from django.urls import reverse

from academics.models import SchoolClass, Subject
from core import backup
from exams.models import Exam, Result
from exams.views import _exam_students
from students.models import Student


class PromoteStudentsTests(TransactionTestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.override = override_settings(BACKUP_DIR=self.tmp / "backups", MEDIA_ROOT=self.tmp / "media")
        self.override.enable()
        User = get_user_model()
        self.staff = User.objects.create_user("clerk", password="x12345678", is_staff=True)
        self.plain = User.objects.create_user("plain", password="x12345678")
        self.c1 = SchoolClass.objects.create(name="Class 1")
        self.c2 = SchoolClass.objects.create(name="Class 2")
        self.c3 = SchoolClass.objects.create(name="Class 3")
        self.ali = self.student("Ali", self.c1)
        self.sara = self.student("Sara", self.c1)
        self.omar = self.student("Omar", self.c3)
        self.client.force_login(self.staff)
        self.url = reverse("promote_students")

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def student(self, name, klass, status="active"):
        return Student.objects.create(
            school_class=klass, name=name, father_name="F", gender="M", status=status
        )

    def post(self, **data):
        return self.client.post(self.url, data, follow=True)

    def test_page_lists_students_of_chosen_class(self):
        resp = self.client.get(self.url, {"from": self.c1.pk, "to": self.c2.pk})
        self.assertEqual([s.name for s in resp.context["students"]], ["Ali", "Sara"])

    def test_only_ticked_students_move_and_backup_is_taken_first(self):
        resp = self.post(**{"from": self.c1.pk, "to": self.c2.pk, "students": [self.ali.pk]})
        self.ali.refresh_from_db(); self.sara.refresh_from_db()
        self.assertEqual(self.ali.school_class, self.c2)
        self.assertEqual(self.sara.school_class, self.c1)  # unticked: stays
        self.assertContains(resp, "1 student of Class 1 moved to Class 2")
        self.assertContains(resp, "1 stayed in Class 1")
        names = [b["name"] for b in backup.list_backups()]
        self.assertEqual(len(names), 1)
        self.assertIn("before-promotion", names[0])

    def test_backup_holds_the_data_from_before_the_move(self):
        self.post(**{"from": self.c1.pk, "to": self.c2.pk, "students": [self.ali.pk, self.sara.pk]})
        name = backup.list_backups()[0]["name"]
        backup.restore_backup(backup.backup_path(name))  # undo
        self.ali.refresh_from_db()
        self.assertEqual(self.ali.school_class, self.c1)

    def test_finished_school_marks_passed_out(self):
        self.post(**{"from": self.c3.pk, "to": "passed", "students": [self.omar.pk]})
        self.omar.refresh_from_db()
        self.assertEqual(self.omar.status, "passed")
        self.assertEqual(self.omar.school_class, self.c3)

    def test_bad_requests_change_nothing(self):
        self.post(**{"from": self.c1.pk, "to": self.c1.pk, "students": [self.ali.pk]})   # same class
        self.post(**{"from": self.c1.pk, "to": self.c2.pk})                              # nobody ticked
        self.post(**{"from": self.c1.pk, "to": self.c2.pk, "students": [self.omar.pk]})  # not in that class
        self.post(**{"from": self.c1.pk, "to": ""})                                      # no target
        for s in (self.ali, self.sara, self.omar):
            s.refresh_from_db()
        self.assertEqual([s.school_class for s in (self.ali, self.sara, self.omar)],
                         [self.c1, self.c1, self.c3])
        self.assertEqual(backup.list_backups(), [])

    def test_students_already_gone_are_not_promoted(self):
        left = self.student("Left", self.c1, status="left")
        self.post(**{"from": self.c1.pk, "to": self.c2.pk, "students": [left.pk]})
        left.refresh_from_db()
        self.assertEqual(left.school_class, self.c1)

    def test_only_staff_can_promote(self):
        self.client.force_login(self.plain)
        self.post(**{"from": self.c1.pk, "to": self.c2.pk, "students": [self.ali.pk]})
        self.ali.refresh_from_db()
        self.assertEqual(self.ali.school_class, self.c1)

    def test_old_exam_results_stay_with_the_old_exam(self):
        subject = Subject.objects.create(school_class=self.c1, name="Maths", total_marks=100)
        exam = Exam.objects.create(name="Final", school_class=self.c1)
        Result.objects.create(exam=exam, student=self.ali, subject=subject, obtained_marks=Decimal("80"))
        self.post(**{"from": self.c1.pk, "to": self.c2.pk, "students": [self.ali.pk]})
        self.assertEqual(Result.objects.filter(exam=exam, student=self.ali).count(), 1)
        self.assertIn(self.ali, list(_exam_students(exam)))  # still on last year's result sheet
