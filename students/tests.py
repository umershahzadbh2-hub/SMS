import io

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from academics.models import SchoolClass
from fees.models import FeeType, StudentFee
from students.forms import StudentForm
from students.models import Student


class StudentPhonesTests(TestCase):
    def setUp(self):
        get_user_model().objects.create_user("clerk", password="x12345678")
        self.client.login(username="clerk", password="x12345678")
        self.klass = SchoolClass.objects.create(name="Class 1")

    def make(self, name="Ali", **extra):
        return Student.objects.create(
            school_class=self.klass, name=name, father_name="Khan", gender="M", **extra
        )

    def form_data(self, **extra):
        data = {
            "admission_date": "2026-12-19", "name": "Zain", "father_name": "Khan",
            "gender": "M", "school_class": self.klass.pk, "status": "active",
        }
        data.update(extra)
        return data

    # --- model ---
    def test_old_student_with_one_number_still_works(self):
        s = self.make(phone="0300-1111111")
        self.assertEqual(s.phones, ["0300-1111111"])
        self.assertEqual(s.phones_text, "0300-1111111")
        self.assertEqual((s.phone2, s.phone3), ("", ""))

    def test_phones_skip_empty_and_keep_order(self):
        s = self.make(phone="1", phone3="3")
        self.assertEqual(s.phones, ["1", "3"])
        self.assertEqual(s.phones_text, "1 / 3")

    def test_no_numbers_gives_empty_text(self):
        self.assertEqual(self.make().phones_text, "")

    # --- form ---
    def test_form_saves_three_numbers(self):
        form = StudentForm(self.form_data(phone="0300 1", phone2="+92 311 2", phone3="0321-3"))
        self.assertTrue(form.is_valid(), form.errors)
        s = form.save()
        self.assertEqual((s.phone, s.phone2, s.phone3), ("0300 1", "+92 311 2", "0321-3"))

    def test_extra_numbers_are_optional(self):
        form = StudentForm(self.form_data(phone="0300"))
        self.assertTrue(form.is_valid(), form.errors)

    def test_bad_characters_rejected_in_each_number(self):
        for field in ("phone", "phone2", "phone3"):
            form = StudentForm(self.form_data(**{field: "abc"}))
            self.assertFalse(form.is_valid(), field)
            self.assertIn(field, form.errors)

    def test_script_text_in_number_rejected(self):
        form = StudentForm(self.form_data(phone2="<script>alert(1)</script>"))
        self.assertFalse(form.is_valid())

    def test_number_longer_than_20_rejected(self):
        form = StudentForm(self.form_data(phone3="1" * 21))
        self.assertFalse(form.is_valid())
        self.assertIn("phone3", form.errors)

    def test_create_page_saves_all_three(self):
        resp = self.client.post(
            reverse("student_create"), self.form_data(phone="111", phone2="222", phone3="333")
        )
        self.assertEqual(resp.status_code, 302)
        s = Student.objects.get(name="Zain")
        self.assertEqual((s.phone, s.phone2, s.phone3), ("111", "222", "333"))

    def test_form_page_shows_three_fields(self):
        html = self.client.get(reverse("student_create")).content.decode()
        for name in ("phone", "phone2", "phone3"):
            self.assertIn(f'name="{name}"', html)

    # --- search ---
    def test_search_finds_student_by_any_of_the_three_numbers(self):
        a = self.make("Ali", phone="0300111")
        b = self.make("Bilal", phone="0301000", phone2="0345222")
        c = self.make("Chand", phone="0302000", phone3="0333999")
        url = reverse("student_list")

        def names(q):
            resp = self.client.get(url, {"q_phone": q})
            return sorted(s.name for s in resp.context["page"].object_list)

        self.assertEqual(names("0300"), ["Ali"])
        self.assertEqual(names("0345"), ["Bilal"])
        self.assertEqual(names("0333"), ["Chand"])
        self.assertEqual(names("0399"), [])
        self.assertEqual(names("03"), ["Ali", "Bilal", "Chand"])

    # --- pages ---
    def test_detail_page_shows_extra_numbers_only_when_filled(self):
        s = self.make(phone="0300", phone2="0311222")
        html = self.client.get(reverse("student_detail", args=[s.pk])).content.decode()
        self.assertIn("0311222", html)
        self.assertIn("Phone 2", html)
        self.assertNotIn("Phone 3", html)

    def test_list_page_shows_all_numbers(self):
        self.make(phone="0300", phone2="0311222", phone3="0322333")
        html = self.client.get(reverse("student_list")).content.decode()
        self.assertIn("0300 / 0311222 / 0322333", html)

    def test_edit_keeps_old_number_and_adds_new(self):
        s = self.make(phone="0300")
        resp = self.client.post(
            reverse("student_edit", args=[s.pk]), self.form_data(name="Ali", phone="0300", phone2="0311")
        )
        self.assertEqual(resp.status_code, 302)
        s.refresh_from_db()
        self.assertEqual((s.phone, s.phone2, s.phone3), ("0300", "0311", ""))

    # --- fee defaulters page + Excel ---
    def test_defaulters_page_and_excel_show_all_numbers(self):
        s = self.make(phone="0300", phone2="0311", phone3="0322")
        StudentFee.objects.create(
            student=s, fee_type=FeeType.objects.create(name="Tuition", default_amount=1000), amount=1000
        )
        html = self.client.get(reverse("fee_defaulters")).content.decode()
        self.assertIn("0300 / 0311 / 0322", html)
        try:
            from openpyxl import load_workbook
        except ImportError:
            self.skipTest("openpyxl is only needed to check the Excel file in tests")
        resp = self.client.get(reverse("fee_defaulters_excel"))
        sheet = load_workbook(io.BytesIO(resp.content)).active
        rows = [[c.value for c in row] for row in sheet.iter_rows()]
        phone_col = rows[0].index("Phone")
        self.assertEqual(rows[1][phone_col], "0300 / 0311 / 0322")


class FeePagesPhoneSearchTests(TestCase):
    """The same phone search box is used on the Fees list (it looks through student__phone...)."""

    def setUp(self):
        get_user_model().objects.create_user("clerk", password="x12345678")
        self.client.login(username="clerk", password="x12345678")
        klass = SchoolClass.objects.create(name="Class 1")
        ft = FeeType.objects.create(name="Tuition", default_amount=1000)
        for name, extra in (("Ali", {"phone": "0300"}), ("Bilal", {"phone2": "0345"})):
            s = Student.objects.create(
                school_class=klass, name=name, father_name="Khan", gender="M", **extra
            )
            StudentFee.objects.create(student=s, fee_type=ft, amount=1000)

    def test_fee_list_phone_search_uses_second_number(self):
        from fees.models import Session
        session = Session.objects.first()
        params = {"q_phone": "0345"}
        if session:
            params["session"] = session.pk
        resp = self.client.get(reverse("fee_list"), params)
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()
        self.assertIn("Bilal", html)
        self.assertNotIn("Ali<", html.replace("Bilal", ""))
