"""Volume test for the School Management System (Operating Rules 7C).

SAFE BY DESIGN
  * Works only when SCHOOL_DATA_DIR points to a folder whose name contains "test".
    It never touches the real data folder.
  * Every fake entry starts with TEST_ so it can be found and deleted.

HOW TO RUN (from the project folder):
  Windows (PowerShell):
      $env:SCHOOL_DATA_DIR = "C:\\Users\\DELL\\SchoolManagementData_test"
      python tools\\seed_data.py --level 1000
      python tools\\seed_data.py --level 10000
      python tools\\seed_data.py --clean
  Linux / Termux:
      SCHOOL_DATA_DIR=/tmp/school_test python tools/seed_data.py --level 10000

--level N   makes sure there are N TEST_ students (adds only the missing ones),
            then measures the pages and checks the totals.
--clean     removes only the TEST_ entries.
"""
import argparse
import os
import sys
import time
from decimal import Decimal
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

DATA_DIR = os.environ.get("SCHOOL_DATA_DIR", "")
if not DATA_DIR or "test" not in Path(DATA_DIR).name.lower():
    sys.exit(
        "STOP: set SCHOOL_DATA_DIR to a TEST folder (its name must contain 'test'), "
        "for example SCHOOL_DATA_DIR=/tmp/school_test. The real data folder is never used."
    )

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402
from django.test.utils import setup_test_environment  # noqa: E402
from django.urls import reverse  # noqa: E402
from django.utils import timezone  # noqa: E402

from academics.models import SchoolClass  # noqa: E402
from exams.models import Exam, Result  # noqa: E402
from academics.models import Subject  # noqa: E402
from fees.models import FeeType, Payment, Session, StudentFee  # noqa: E402
from students.models import Student  # noqa: E402

PREFIX = "TEST_"
BIG_AMOUNT = Decimal("9999999.00")
CLASSES = 10
SUBJECTS = 5


def marks(i, k):
    """Marks of student i in subject k (0..100), same rule for seeding and for expected totals."""
    return Decimal((i * (k + 3)) % 101)


def plan(i):
    """What student number i looks like. Used for seeding AND for the expected totals."""
    kind = i % 5  # 0: no phone, 1: one, 2: two, 3: three, 4: only the 3rd number
    phones = {
        "phone": f"0300-{i:07d}" if kind in (1, 2, 3) else "",
        "phone2": f"0345-{i:07d}" if kind in (2, 3) else "",
        "phone3": f"0333-{i:07d}" if kind in (3, 4) else "",
    }
    amount = BIG_AMOUNT if i % 50 == 0 else Decimal("1000.00")
    if i % 7 == 0:
        paid = amount
    elif i % 3 == 0:
        paid = Decimal("400.00")
    else:
        paid = Decimal("0")
    return {
        "active": i % 20 != 0,
        "phones": phones,
        "amount": amount,
        "paid": paid,
        "father": f"{PREFIX}Father_BIG" if i % 100 == 0 else f"{PREFIX}Father_{i // 4}",
        "name": (PREFIX + "Long" + "X" * 90 + f" {i}")[:100] if i % 500 == 0 else f"{PREFIX}Student {i}",
    }


def expected(n):
    """Numbers worked out from the seed rule only (never read from the database)."""
    out = {"active": 0, "phone": 0, "phone2": 0, "phone3": 0, "defaulters": 0, "balance": Decimal("0")}
    for i in range(1, n + 1):
        p = plan(i)
        if not p["active"]:
            continue
        out["active"] += 1
        for key in ("phone", "phone2", "phone3"):
            if p["phones"][key]:
                out[key] += 1
        bal = p["amount"] - p["paid"]
        if bal > 0:
            out["defaulters"] += 1
            out["balance"] += bal
    return out


def prepare():
    setup_test_environment()
    if "testserver" not in settings.ALLOWED_HOSTS:
        settings.ALLOWED_HOSTS.append("testserver")
    call_command("migrate", interactive=False, verbosity=0)


def seed(n):
    session = Session.get_current()
    classes = [SchoolClass.objects.get_or_create(name=f"{PREFIX}Class {k + 1}")[0] for k in range(CLASSES)]
    subjects = [
        [Subject.objects.get_or_create(school_class=c, name=f"{PREFIX}Sub{j + 1}", defaults={"total_marks": 100})[0]
         for j in range(SUBJECTS)] for c in classes
    ]
    exams = [Exam.objects.get_or_create(name=f"{PREFIX}Exam", school_class=c)[0] for c in classes]
    fee_type, _ = FeeType.objects.get_or_create(name=f"{PREFIX}Tuition", defaults={"default_amount": 1000})
    have = Student.objects.filter(name__startswith=PREFIX).count()
    today = timezone.localdate()
    t = time.perf_counter()
    for start in range(have + 1, n + 1, 5000):
        stop = min(start + 5000, n + 1)
        students = []
        for i in range(start, stop):
            p = plan(i)
            students.append(Student(
                admission_no=f"{PREFIX}{i:07d}", name=p["name"], father_name=p["father"], gender="M" if i % 2 else "F",
                school_class=classes[i % CLASSES], status="active" if p["active"] else "left", **p["phones"],
            ))
        Student.objects.bulk_create(students)
        made = list(Student.objects.filter(admission_no__in=[s.admission_no for s in students]).order_by("admission_no"))
        fees = [StudentFee(student=s, fee_type=fee_type, session=session, amount=plan(start + k)["amount"])
                for k, s in enumerate(made)]
        StudentFee.objects.bulk_create(fees)
        made_fees = list(StudentFee.objects.filter(student__in=made).order_by("student__admission_no"))
        pays = []
        for k, f in enumerate(made_fees):
            paid = plan(start + k)["paid"]
            if paid > 0:
                pays.append(Payment(student_fee=f, receipt_no=f"{PREFIX}R{start + k}"[:20], amount=paid, paid_on=today))
        Payment.objects.bulk_create(pays)
        results = []
        for k, st in enumerate(made):
            i = start + k
            for j in range(SUBJECTS):
                results.append(Result(exam=exams[i % CLASSES], student=st, subject=subjects[i % CLASSES][j],
                                      obtained_marks=marks(i, j)))
        Result.objects.bulk_create(results, batch_size=5000)
    return round(time.perf_counter() - t, 2), have


def clean():
    Payment.objects.filter(student_fee__student__name__startswith=PREFIX).delete()
    StudentFee.objects.filter(student__name__startswith=PREFIX).delete()
    Student.objects.filter(name__startswith=PREFIX).delete()  # their results go with them
    Exam.objects.filter(name__startswith=PREFIX).delete()
    FeeType.objects.filter(name__startswith=PREFIX).delete()
    SchoolClass.objects.filter(name__startswith=PREFIX).delete()
    print("Removed TEST_ entries.")


def timed(fn):
    t = time.perf_counter()
    result = fn()
    return result, round(time.perf_counter() - t, 3)


def measure(n):
    from django.contrib.auth import get_user_model
    import io
    try:
        from openpyxl import load_workbook  # only needed to read the Excel file back
    except ImportError:
        load_workbook = None

    user, _ = get_user_model().objects.get_or_create(username="TEST_admin", defaults={"is_staff": True, "is_superuser": True})
    c = Client(raise_request_exception=False)
    c.force_login(user)
    exp = expected(n)
    res, problems = {}, []

    def check(ok, text):
        if not ok:
            problems.append(text)

    # main list + last page
    r, res["list_s"] = timed(lambda: c.get(reverse("student_list")))
    check(r.status_code == 200, f"list status {r.status_code}")
    check(r.context["counts"]["total"] == exp["active"], f"list total {r.context['counts']['total']} != {exp['active']}")
    last = r.context["page"].paginator.num_pages
    r2 = c.get(reverse("student_list"), {"page": last})
    check(r2.status_code == 200, "last page failed")

    # phone search in each of the 3 numbers (time = slowest of the three)
    slow = 0
    for key, text in (("phone", "0300"), ("phone2", "0345"), ("phone3", "0333")):
        r, secs = timed(lambda: c.get(reverse("student_list"), {"q_phone": text}))
        slow = max(slow, secs)
        got = r.context["counts"]["total"]
        check(got == exp[key], f"search {text}: {got} != {exp[key]}")
    res["search_s"] = slow
    if n >= 7:
        r, secs = timed(lambda: c.get(reverse("student_list"), {"q_phone": "0345-0000007"}))
        check(r.context["counts"]["total"] == 1, "exact second-number search should find 1 student")

    # fee list search on second number
    r, res["fee_list_search_s"] = timed(lambda: c.get(reverse("fee_list"), {"q_phone": "0345"}))
    check(r.status_code == 200, f"fee list status {r.status_code}")

    # add one entry, edit it, delete it
    klass = SchoolClass.objects.filter(name__startswith=PREFIX).first()
    data = {"admission_date": str(timezone.localdate()), "name": f"{PREFIX}New one", "father_name": f"{PREFIX}F",
            "gender": "M", "school_class": klass.pk, "status": "active",
            "phone": "111", "phone2": "222", "phone3": "333"}
    r, res["add_s"] = timed(lambda: c.post(reverse("student_create"), data))
    new = Student.objects.filter(name=f"{PREFIX}New one").first()
    check(r.status_code == 302 and new is not None, "add student failed")
    if new:
        check((new.phone, new.phone2, new.phone3) == ("111", "222", "333"), "new student numbers not saved")
        data["phone2"] = "999"
        c.post(reverse("student_edit", args=[new.pk]), data)
        new.refresh_from_db()
        check(new.phone2 == "999", "edit failed")
        new.delete()

    # biggest report: fee defaulters page + Excel
    r, res["report_s"] = timed(lambda: c.get(reverse("fee_defaulters")))
    check(r.status_code == 200, f"defaulters status {r.status_code}")
    check(len(r.context["rows"]) == exp["defaulters"], f"defaulter rows {len(r.context['rows'])} != {exp['defaulters']}")
    check(r.context["total_balance"] == exp["balance"], f"report total {r.context['total_balance']} != {exp['balance']}")
    r, res["excel_s"] = timed(lambda: c.get(reverse("fee_defaulters_excel")))
    check(r.status_code == 200, f"excel status {r.status_code}")
    if r.status_code == 200 and load_workbook is None:
        print("NOTE: openpyxl not installed, Excel content not read back (pip install openpyxl).")
    elif r.status_code == 200:
        sheet = load_workbook(io.BytesIO(r.content)).active
        rows = list(sheet.iter_rows(values_only=True))
        check(len(rows) == exp["defaulters"] + 3, f"excel rows {len(rows)}")
        check(Decimal(str(rows[-1][-1])) == exp["balance"], f"excel total {rows[-1][-1]} != {exp['balance']}")

    # result sheet of one class (Father column): every row has its father name, marks add up
    klass = SchoolClass.objects.get(name=f"{PREFIX}Class 2")  # students with i % 10 == 1
    exam = Exam.objects.get(name=f"{PREFIX}Exam", school_class=klass)
    r, res["sheet_s"] = timed(lambda: c.get(reverse("exam_sheet", args=[exam.pk])))
    check(r.status_code == 200, f"result sheet status {r.status_code}")
    if r.status_code == 200:
        ids = [i for i in range(1, n + 1) if i % CLASSES == 1]
        cards = r.context["cards"]
        check(len(cards) == len(ids), f"result sheet rows {len(cards)} != {len(ids)}")
        got = sum((card["obtained"] for card in cards), Decimal("0"))
        want = sum((marks(i, j) for i in ids for j in range(SUBJECTS)), Decimal("0"))
        check(got == want, f"result sheet marks total {got} != {want}")
        html = r.content.decode()
        check(html.count('<td class="text-start">' + PREFIX + "Father_") == len(ids),
              "some result sheet rows have no father name")
        res["sheet_rows"] = len(ids)

    # no duplicates / missing
    total = Student.objects.filter(name__startswith=PREFIX).count()
    check(total == n, f"TEST_ students {total} != {n}")
    check(Student.objects.filter(name__startswith=PREFIX).values("admission_no").distinct().count() == n, "duplicate admission numbers")

    db_path = Path(settings.DATABASES["default"]["NAME"])
    res["db_mb"] = round(db_path.stat().st_size / 1048576, 1)
    return res, problems, exp


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int)
    ap.add_argument("--clean", action="store_true")
    a = ap.parse_args()
    prepare()
    if a.clean:
        clean()
    elif a.level:
        secs, had = seed(a.level)
        print(f"Seeded up to {a.level} TEST_ students (had {had}) in {secs}s")
        res, problems, exp = measure(a.level)
        print("Expected from seed rule:", {k: str(v) for k, v in exp.items()})
        print("Times:", res)
        print("PROBLEMS:" if problems else "All checks OK.", *problems, sep="\n  ")
    else:
        ap.print_help()
