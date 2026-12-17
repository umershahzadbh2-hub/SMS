from datetime import date
from decimal import Decimal

from django.test import TestCase

from academics.models import SchoolClass
from fees.models import FeeType, Payment, ReceiptCounter, StudentFee
from students.models import Student


class ReceiptNumberTests(TestCase):
    def setUp(self):
        self.student = Student.objects.create(
            school_class=SchoolClass.objects.create(name="Class 1"), name="Ali", father_name="Khan", gender="M")
        self.fee_type = FeeType.objects.create(name="Tuition", default_amount=1000)
        self.fee = StudentFee.objects.create(
            student=self.student, fee_type=self.fee_type, amount=Decimal("10000")
        )

    def pay(self, amount="100", day=date(2026, 3, 1)):
        return Payment.objects.create(student_fee=self.fee, amount=Decimal(amount), paid_on=day)

    def test_numbers_increase(self):
        self.assertEqual(self.pay().receipt_no, "RC-2026-00001")
        self.assertEqual(self.pay().receipt_no, "RC-2026-00002")

    def test_deleted_number_is_never_reused(self):
        self.pay()
        last = self.pay()
        self.assertEqual(last.receipt_no, "RC-2026-00002")
        last.delete()
        self.assertEqual(self.pay().receipt_no, "RC-2026-00003")

    def test_each_year_has_own_counter(self):
        self.pay(day=date(2026, 12, 31))
        self.assertEqual(self.pay(day=date(2027, 1, 1)).receipt_no, "RC-2027-00001")
        self.assertEqual(self.pay(day=date(2026, 12, 31)).receipt_no, "RC-2026-00002")

    def test_one_receipt_can_cover_several_payments(self):
        no = Payment(paid_on=date(2026, 3, 1))._next_receipt_no()
        a = Payment.objects.create(student_fee=self.fee, amount=1, paid_on=date(2026, 3, 1), receipt_no=no)
        b = Payment.objects.create(student_fee=self.fee, amount=2, paid_on=date(2026, 3, 1), receipt_no=no)
        self.assertEqual(a.receipt_no, b.receipt_no)
        self.assertEqual(self.pay().receipt_no, "RC-2026-00002")


import io

from django.contrib.auth import get_user_model
from django.urls import reverse


class DefaulterListTests(TestCase):
    def setUp(self):
        get_user_model().objects.create_user("clerk", password="x12345678")
        self.client.login(username="clerk", password="x12345678")
        self.c1 = SchoolClass.objects.create(name="Class 1")
        self.c2 = SchoolClass.objects.create(name="Class 2")
        self.tuition = FeeType.objects.create(name="Tuition", default_amount=1000)
        self.exam = FeeType.objects.create(name="Exam", default_amount=500)

    def student(self, name, klass, status="active"):
        return Student.objects.create(
            school_class=klass, name=name, father_name="Father of " + name,
            gender="M", phone="0300", status=status,
        )

    def fee(self, student, fee_type, amount, paid=0):
        f = StudentFee.objects.create(student=student, fee_type=fee_type, amount=Decimal(amount))
        if paid:
            Payment.objects.create(student_fee=f, amount=Decimal(paid))
        return f

    def test_lists_only_students_who_owe(self):
        ali, sara, omar = self.student("Ali", self.c1), self.student("Sara", self.c1), self.student("Omar", self.c2)
        self.fee(ali, self.tuition, 1000, paid=400)   # owes 600
        self.fee(ali, self.exam, 500)                 # owes 500 -> 1100 total
        self.fee(sara, self.tuition, 1000, paid=1000) # fully paid
        self.fee(omar, self.tuition, 1000)            # owes 1000
        resp = self.client.get(reverse("fee_defaulters"))
        rows = resp.context["rows"]
        self.assertEqual([r["student"].name for r in rows], ["Ali", "Omar"])
        self.assertEqual(rows[0]["balance"], Decimal("1100"))
        self.assertEqual(rows[0]["fee_names"], "Tuition, Exam")
        self.assertEqual(resp.context["total_balance"], Decimal("2100"))

    def test_filters_and_sort(self):
        ali, omar = self.student("Ali", self.c1), self.student("Omar", self.c2)
        self.fee(ali, self.tuition, 300)
        self.fee(omar, self.tuition, 900)
        url = reverse("fee_defaulters")
        by_class = self.client.get(url, {"class": self.c2.pk}).context["rows"]
        self.assertEqual([r["student"].name for r in by_class], ["Omar"])
        by_balance = self.client.get(url, {"sort": "balance"}).context["rows"]
        self.assertEqual([r["student"].name for r in by_balance], ["Omar", "Ali"])

    def test_students_who_left_are_hidden_unless_asked(self):
        gone = self.student("Gone", self.c1, status="left")
        self.fee(gone, self.tuition, 500)
        url = reverse("fee_defaulters")
        self.assertEqual(self.client.get(url).context["rows"], [])
        self.assertEqual(len(self.client.get(url, {"inactive": "1"}).context["rows"]), 1)

    def test_excel_file_has_same_rows_and_total(self):
        ali = self.student("Ali", self.c1)
        self.fee(ali, self.tuition, 1000, paid=250)
        resp = self.client.get(reverse("fee_defaulters_excel"))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("attachment", resp["Content-Disposition"])
        try:
            from openpyxl import load_workbook
        except ImportError:
            self.skipTest("openpyxl is only needed to check the Excel file in tests")
        sheet = load_workbook(io.BytesIO(resp.content)).active
        values = [[c.value for c in row] for row in sheet.iter_rows()]
        self.assertEqual(values[0][2], "Student")
        self.assertEqual(values[1][2], "Ali")
        self.assertEqual(values[1][9], 750)
        self.assertEqual(values[-1][6], "TOTAL")
        self.assertEqual(values[-1][9], 750)

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("fee_defaulters")).status_code, 302)
        self.assertEqual(self.client.get(reverse("fee_defaulters_excel")).status_code, 302)


class VoucherTests(TestCase):
    def setUp(self):
        get_user_model().objects.create_user("clerk2", password="x12345678")
        self.client.login(username="clerk2", password="x12345678")
        self.c1 = SchoolClass.objects.create(name="Class 1")
        self.c2 = SchoolClass.objects.create(name="Class 2")
        self.tuition = FeeType.objects.create(name="Tuition", default_amount=1000)
        self.exam = FeeType.objects.create(name="Exam", default_amount=500)

    def student(self, name, klass, status="active"):
        return Student.objects.create(
            school_class=klass, name=name, father_name="F", gender="M", status=status
        )

    def fee(self, student, fee_type, amount, paid=0):
        f = StudentFee.objects.create(student=student, fee_type=fee_type, amount=Decimal(amount))
        if paid:
            Payment.objects.create(student_fee=f, amount=Decimal(paid))
        return f

    def test_one_voucher_per_student_with_unpaid_fees_only(self):
        ali, sara, omar = self.student("Ali", self.c1), self.student("Sara", self.c1), self.student("Omar", self.c2)
        self.fee(ali, self.tuition, 1000, paid=400)
        self.fee(ali, self.exam, 500)
        self.fee(sara, self.tuition, 1000, paid=1000)  # fully paid: no voucher
        self.fee(omar, self.tuition, 700)
        resp = self.client.get(reverse("fee_vouchers"), {"session": "all"})
        vouchers = resp.context["vouchers"]
        self.assertEqual([v["student"].name for v in vouchers], ["Ali", "Omar"])
        self.assertEqual(vouchers[0]["total"], Decimal("1100"))  # 600 + 500, balance not full amount
        self.assertEqual(resp.context["total_due"], Decimal("1800"))
        self.assertContains(resp, "Student Copy")
        self.assertContains(resp, "School Copy")
        self.assertNotContains(resp, "Bank Copy")

    def test_class_filter_copies_and_single_student(self):
        ali, omar = self.student("Ali", self.c1), self.student("Omar", self.c2)
        self.fee(ali, self.tuition, 300)
        self.fee(omar, self.tuition, 900)
        url = reverse("fee_vouchers")
        only_c2 = self.client.get(url, {"session": "all", "class": self.c2.pk, "copies": 3})
        self.assertEqual([v["student"].name for v in only_c2.context["vouchers"]], ["Omar"])
        self.assertContains(only_c2, "Bank Copy")
        single = self.client.get(url, {"session": "all", "student": ali.pk})
        self.assertEqual([v["student"].name for v in single.context["vouchers"]], ["Ali"])

    def test_students_who_left_get_no_voucher_and_empty_message(self):
        gone = self.student("Gone", self.c1, status="left")
        self.fee(gone, self.tuition, 500)
        resp = self.client.get(reverse("fee_vouchers"), {"session": "all"})
        self.assertEqual(resp.context["vouchers"], [])
        self.assertContains(resp, "nothing to print")

    def test_bad_input_does_not_crash(self):
        resp = self.client.get(reverse("fee_vouchers"), {"copies": "9", "due": "junk", "class": "x"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["copies"], 2)

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("fee_vouchers")).status_code, 302)
