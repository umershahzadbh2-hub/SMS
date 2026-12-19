from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from academics.models import SchoolClass, Subject
from exams.models import Exam, Result
from students.models import Student


class ResultSheetFatherNameTests(TestCase):
    def setUp(self):
        get_user_model().objects.create_user("clerk", password="x12345678")
        self.client.login(username="clerk", password="x12345678")
        self.klass = SchoolClass.objects.create(name="Class 1")
        self.maths = Subject.objects.create(school_class=self.klass, name="Maths", total_marks=100)
        self.urdu = Subject.objects.create(school_class=self.klass, name="Urdu", total_marks=100)
        self.exam = Exam.objects.create(name="Final", school_class=self.klass)
        self.ali = self.student("Ali", "Ahmed Khan")
        self.sara = self.student("Sara", "Bashir Ahmad")

    def student(self, name, father):
        return Student.objects.create(school_class=self.klass, name=name, father_name=father, gender="M")

    def sheet(self):
        return self.client.get(reverse("exam_sheet", args=[self.exam.pk]))

    def test_sheet_has_father_column_after_student(self):
        html = self.sheet().content.decode()
        self.assertIn('<th class="text-start">Student</th><th class="text-start">Father</th>', html)

    def test_every_student_row_shows_father_name(self):
        html = self.sheet().content.decode()
        self.assertIn('<td class="text-start">Ahmed Khan</td>', html)
        self.assertIn('<td class="text-start">Bashir Ahmad</td>', html)

    def test_father_name_stays_with_the_right_student_and_marks(self):
        Result.objects.create(exam=self.exam, student=self.ali, subject=self.maths, obtained_marks=Decimal("80"))
        Result.objects.create(exam=self.exam, student=self.ali, subject=self.urdu, obtained_marks=Decimal("70"))
        html = self.sheet().content.decode()
        row = html[html.index(">Ali</a>"):]
        row = row[: row.index("</tr>")]
        self.assertIn("Ahmed Khan", row)
        self.assertNotIn("Bashir Ahmad", row)
        self.assertIn("150", row)  # marks columns still follow the father column

    def test_father_name_is_escaped(self):
        self.student("Zed", "<script>alert(1)</script>")
        html = self.sheet().content.decode()
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)

    def test_student_with_empty_father_name_does_not_break_sheet(self):
        self.student("Noor", "")
        self.assertEqual(self.sheet().status_code, 200)

    def test_sheet_needs_login(self):
        self.client.logout()
        resp = self.sheet()
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login", resp["Location"])

    def test_empty_class_still_shows_no_students_message(self):
        Student.objects.all().delete()
        self.assertIn("No students", self.sheet().content.decode())
