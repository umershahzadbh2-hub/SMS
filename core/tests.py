from decimal import Decimal

from django.test import SimpleTestCase, TestCase, override_settings
from django.contrib.auth import get_user_model

from core.templatetags.ui_tags import amount_in_words


class AmountInWordsTests(SimpleTestCase):
    def test_basic_numbers(self):
        cases = {
            0: "Zero",
            1: "One",
            19: "Nineteen",
            20: "Twenty",
            21: "Twenty One",
            100: "One Hundred",
            101: "One Hundred One",
            1000: "One Thousand",
            1250: "One Thousand Two Hundred Fifty",
            99999: "Ninety Nine Thousand Nine Hundred Ninety Nine",
        }
        for number, words in cases.items():
            self.assertEqual(amount_in_words(number), words)

    def test_indian_grouping(self):
        self.assertEqual(amount_in_words(100000), "One Lakh")
        self.assertEqual(amount_in_words(125000), "One Lakh Twenty Five Thousand")
        self.assertEqual(amount_in_words(10000000), "One Crore")
        self.assertEqual(
            amount_in_words(999999999),
            "Ninety Nine Crore Ninety Nine Lakh Ninety Nine Thousand Nine Hundred Ninety Nine",
        )

    def test_decimal_and_string_input(self):
        self.assertEqual(amount_in_words(Decimal("1250.00")), "One Thousand Two Hundred Fifty")
        self.assertEqual(amount_in_words("1250"), "One Thousand Two Hundred Fifty")
        self.assertEqual(amount_in_words(Decimal("1250.50")), "One Thousand Two Hundred Fifty and Fifty Paise")

    def test_invalid_or_out_of_range_is_empty(self):
        for bad in (None, "", "abc", -5, 1000000000):
            self.assertEqual(amount_in_words(bad), "")


from datetime import date  # noqa: E402

from django.test import TestCase  # noqa: E402

from academics.models import SchoolClass  # noqa: E402
from core.views import fee_collection_by_month, pending_fees_by_class  # noqa: E402
from fees.models import FeeType, Payment, Session, StudentFee  # noqa: E402
from students.models import Student  # noqa: E402


class DashboardChartQueryTests(TestCase):
    def setUp(self):
        self.c5 = SchoolClass.objects.create(name="Class 5", section="A")
        self.c6 = SchoolClass.objects.create(name="Class 6")
        self.s5 = Student.objects.create(name="Ali", father_name="F", gender="M", school_class=self.c5)
        self.s6 = Student.objects.create(name="Sara", father_name="F", gender="F", school_class=self.c6)
        self.ft = FeeType.objects.create(name="Tuition")
        self.session = Session.objects.create(year=2026, is_current=True)

    def fee(self, student, amount):
        return StudentFee.objects.create(student=student, fee_type=self.ft, session=self.session, amount=Decimal(amount))

    def test_empty_database(self):
        chart = fee_collection_by_month(date(2026, 12, 16))
        self.assertEqual(chart["labels"], ["Jul 2026", "Aug 2026", "Sep 2026", "Oct 2026", "Nov 2026", "Dec 2026"])
        self.assertEqual(chart["values"], [0.0] * 6)
        self.assertEqual(pending_fees_by_class(), {"labels": [], "values": []})

    def test_months_cross_year_boundary(self):
        self.assertEqual(
            fee_collection_by_month(date(2027, 2, 10))["labels"],
            ["Sep 2026", "Oct 2026", "Nov 2026", "Dec 2026", "Jan 2027", "Feb 2027"],
        )

    def test_collection_per_month_matches_payments(self):
        fee = self.fee(self.s5, "5000")
        Payment.objects.create(student_fee=fee, amount=Decimal("1000"), paid_on=date(2026, 12, 1))
        Payment.objects.create(student_fee=fee, amount=Decimal("500.50"), paid_on=date(2026, 12, 15))
        Payment.objects.create(student_fee=fee, amount=Decimal("700"), paid_on=date(2026, 10, 3))
        Payment.objects.create(student_fee=fee, amount=Decimal("9999"), paid_on=date(2026, 5, 3))  # outside window
        chart = fee_collection_by_month(date(2026, 12, 16))
        self.assertEqual(chart["values"], [0.0, 0.0, 0.0, 700.0, 0.0, 1500.5])

    def test_pending_by_class_matches_balances(self):
        paid_fee = self.fee(self.s5, "1000")
        Payment.objects.create(student_fee=paid_fee, amount=Decimal("1000"))      # fully paid: not pending
        part_fee = self.fee(self.s5, "2000")
        Payment.objects.create(student_fee=part_fee, amount=Decimal("500"))       # 1500 pending
        self.fee(self.s6, "800")                                                  # 800 pending
        chart = pending_fees_by_class()
        self.assertEqual(dict(zip(chart["labels"], chart["values"])), {"Class 5 (A)": 1500.0, "Class 6": 800.0})


class ShutdownViewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("tester", password="pass12345")

    def test_login_required(self):
        response = self.client.post("/shutdown/")
        self.assertEqual(response.status_code, 302)

    @override_settings(DESKTOP_APP=False)
    def test_not_available_outside_desktop_exe(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post("/shutdown/").status_code, 404)

    @override_settings(DESKTOP_APP=False)
    def test_get_not_allowed(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/shutdown/").status_code, 405)


class PasswordChangeTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("tester", password="OldPass#2468")

    def test_login_required(self):
        self.assertEqual(self.client.get("/accounts/password/").status_code, 302)

    def test_page_opens(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get("/accounts/password/"), "Change password")

    def test_change_works_and_user_stays_logged_in(self):
        self.client.force_login(self.user)
        response = self.client.post(
            "/accounts/password/",
            {"old_password": "OldPass#2468", "new_password1": "NewPass#9753x", "new_password2": "NewPass#9753x"},
        )
        self.assertRedirects(response, "/")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NewPass#9753x"))

    def test_wrong_current_password_is_rejected(self):
        self.client.force_login(self.user)
        response = self.client.post(
            "/accounts/password/",
            {"old_password": "wrong", "new_password1": "NewPass#9753x", "new_password2": "NewPass#9753x"},
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("OldPass#2468"))



class LanModeTests(TestCase):
    """LAN mode: other PCs can use the app but must not stop the main PC's server."""

    def setUp(self):
        self.user = get_user_model().objects.create_user("lan_tester", password="pass12345")
        self.client.force_login(self.user)

    @override_settings(DESKTOP_APP=True, LAN_MODE=True, ALLOWED_HOSTS=["*"])
    def test_other_pc_cannot_shutdown(self):
        response = self.client.post("/shutdown/", REMOTE_ADDR="192.168.1.20")
        self.assertEqual(response.status_code, 403)

    @override_settings(DESKTOP_APP=True, LAN_MODE=True, ALLOWED_HOSTS=["*"])
    def test_other_pc_does_not_see_exit_button(self):
        response = self.client.get("/", REMOTE_ADDR="192.168.1.20")
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Exit application")

    @override_settings(DESKTOP_APP=True, LAN_MODE=True, ALLOWED_HOSTS=["*"])
    def test_main_pc_sees_exit_button(self):
        response = self.client.get("/", REMOTE_ADDR="127.0.0.1")
        self.assertContains(response, "Exit application")
