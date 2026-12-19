from collections import defaultdict
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, F, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from academics.models import SchoolClass
from core.search import student_search
from core.xlsx import build_xlsx
from core.utils import handle_delete, handle_form, paginate, safe_date, to_int
from students.models import Student

from .forms import AssignFeeForm, FeeTypeForm, PaymentForm, SessionForm, StudentFeeForm
from .models import FeeType, Payment, Session, StudentFee


def locked_post(view):
    """Run a POST inside one transaction: check the balance and save the payment together."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if request.method != "POST":
            return view(request, *args, **kwargs)
        with transaction.atomic():
            return view(request, *args, **kwargs)

    return wrapper


def pick_session(request, default_current):
    """Read ?session= : "all" (or empty) = every session, a number = that session.
    When the parameter is missing, use the current session (or all, if default_current is False)."""
    raw = request.GET.get("session")
    if raw is None:
        return Session.get_current().pk if default_current else None
    return to_int(raw)


@login_required
def fee_list(request):
    queryset = StudentFee.objects.with_paid().select_related(
        "student__school_class", "fee_type"
    )
    class_id = to_int(request.GET.get("class"))
    type_id = to_int(request.GET.get("fee_type"))
    status = request.GET.get("status", "")
    session_id = pick_session(request, default_current=True)

    if session_id:
        queryset = queryset.filter(session_id=session_id)
    queryset = student_search(queryset, request.GET, prefix="student__")
    if class_id:
        queryset = queryset.filter(student__school_class_id=class_id)
    if type_id:
        queryset = queryset.filter(fee_type_id=type_id)
    if status == "pending":
        queryset = queryset.filter(paid=0)
    elif status == "partial":
        queryset = queryset.filter(paid__gt=0, paid__lt=F("amount"))
    elif status == "paid":
        queryset = queryset.filter(paid__gte=F("amount"))
    elif status == "unpaid":
        queryset = queryset.filter(paid__lt=F("amount"))

    # One row per student and session (all of that student's fees together).
    groups = {}
    for fee in queryset.select_related("session").order_by("-created_at", "-id"):
        key = (fee.student_id, fee.session_id)
        group = groups.get(key)
        if group is None:
            group = groups[key] = {
                "student": fee.student,
                "session": fee.session,
                "fees": [],
                "amount": Decimal("0"),
                "paid": Decimal("0"),
            }
        group["fees"].append(fee)
        group["amount"] += fee.amount
        group["paid"] += fee.paid_amount
    rows = list(groups.values())
    for g in rows:
        g["balance"] = g["amount"] - g["paid"]
        g["status"] = (
            "paid" if g["balance"] <= 0 else ("partial" if g["paid"] > 0 else "pending")
        )
    total_amount = sum((g["amount"] for g in rows), Decimal("0"))
    total_paid = sum((g["paid"] for g in rows), Decimal("0"))

    return render(
        request,
        "fees/fee_list.html",
        {
            "page": paginate(request, rows),
            "classes": SchoolClass.objects.all(),
            "fee_types": FeeType.objects.all(),
            "sessions": Session.objects.all(),
            "selected_session": str(session_id) if session_id else "all",
            "selected_class": str(class_id) if class_id else "",
            "selected_type": str(type_id) if type_id else "",
            "status": status,
            "totals": {
                "amount": total_amount,
                "paid": total_paid,
                "balance": total_amount - total_paid,
            },
        },
    )


@login_required
def student_fees(request, student_id):
    """All fees of one student in one session, together."""
    student = get_object_or_404(Student.objects.select_related("school_class"), pk=student_id)
    sessions = list(Session.objects.filter(fees__student=student).distinct())
    wanted = to_int(request.GET.get("session"))
    selected = (
        next((x for x in sessions if x.pk == wanted), None)
        or next((x for x in sessions if x.is_current), None)
        or (sessions[0] if sessions else None)
    )
    fees = []
    if selected:
        fees = list(
            StudentFee.objects.with_paid()
            .filter(student=student, session=selected)
            .select_related("fee_type")
            .order_by("fee_type__name")
        )
    amount = sum((f.amount for f in fees), Decimal("0"))
    paid = sum((f.paid_amount for f in fees), Decimal("0"))
    return render(
        request,
        "fees/student_fees.html",
        {
            "student": student,
            "sessions": sessions,
            "selected": selected,
            "fees": fees,
            "totals": {"amount": amount, "paid": paid, "balance": amount - paid},
        },
    )


@login_required
def fee_assign(request):
    fee_types = list(FeeType.objects.filter(is_active=True))

    def default_rows():
        return [{"fee_type": ft, "amount": "", "error": None} for ft in fee_types]

    initial = {}
    student_id = to_int(request.GET.get("student"))
    if student_id:
        student = Student.objects.filter(pk=student_id).first()
        if student:
            initial = {"school_class": student.school_class_id, "student": student.pk}

    if request.method == "POST":
        form = AssignFeeForm(request.POST)
        rows, chosen = [], []
        for ft in fee_types:
            # A fee is assigned when an amount is entered; empty or 0 means "not this fee".
            row = {
                "fee_type": ft,
                "amount": request.POST.get(f"amount_{ft.pk}", "").strip(),
                "error": None,
            }
            rows.append(row)
            if not row["amount"]:
                continue
            try:
                amount = Decimal(row["amount"])
            except InvalidOperation:
                row["error"] = "Invalid amount"
                continue
            if not amount.is_finite() or amount < 0 or amount >= Decimal("100000000"):
                row["error"] = "Invalid amount"
                continue
            if amount == 0:
                continue
            chosen.append((ft, amount.quantize(Decimal("0.01"))))

        valid = form.is_valid()
        if any(r["error"] for r in rows):
            messages.error(request, "Please fix the amounts marked in red.")
        elif not chosen:
            messages.error(request, "Enter an amount for at least one fee.")

        if valid and chosen and not any(r["error"] for r in rows):
            data = form.cleaned_data
            session = data["session"]
            if data["student"]:
                students = [data["student"]]
            else:
                students = list(
                    Student.objects.filter(school_class=data["school_class"], status="active")
                )
            if not students:
                messages.warning(request, "There are no active students in this class.")
            else:
                new_fees, skipped = [], []
                for fee_type, amount in chosen:
                    already = set()
                    if not fee_type.is_fine:
                        existing_fees = StudentFee.objects.filter(
                            fee_type=fee_type, student__in=students
                        )
                        # One-time fees are checked across all sessions,
                        # every other fee only inside the chosen session.
                        if not fee_type.is_one_time:
                            existing_fees = existing_fees.filter(session=session)
                        already = set(existing_fees.values_list("student_id", flat=True))
                    for s in students:
                        if s.pk in already:
                            skipped.append(fee_type.name)
                            continue
                        new_fees.append(
                            StudentFee(
                                student=s,
                                fee_type=fee_type,
                                session=session,
                                amount=amount,
                                due_date=data["due_date"],
                                remarks=data["remarks"],
                            )
                        )
                StudentFee.objects.bulk_create(new_fees)
                if new_fees:
                    messages.success(
                        request,
                        f"{len(new_fees)} fee(s) assigned to {len(students)} student(s) "
                        f"for session {session}.",
                    )
                if skipped:
                    messages.warning(
                        request,
                        f"{len(skipped)} fee(s) were skipped because the student already "
                        f"has that fee ({', '.join(sorted(set(skipped)))}) "
                        f"in session {session} (one-time fees: in any session).",
                    )
                return redirect("fee_list")
    else:
        form = AssignFeeForm(initial=initial)
        rows = default_rows()

    # Which active student already has which (non-fine) fee, so the page can warn
    # about it as soon as a class / student / session is selected.
    # "session": {session_id: {student_id: {fee_type_id: state}}}
    # "once":    {student_id: {fee_type_id: state}}   (one-time fees, any session)
    student_class = {
        str(s["id"]): s["school_class_id"]
        for s in Student.objects.filter(status="active").values("id", "school_class_id")
    }
    fee_status = {"session": {}, "once": {}}
    existing = (
        StudentFee.objects.with_paid()
        .filter(student__status="active", fee_type__is_fine=False)
        .values("student_id", "fee_type_id", "session_id", "fee_type__is_one_time", "amount", "paid")
    )
    for item in existing:
        if item["paid"] >= item["amount"]:
            state = "paid"
        elif item["paid"] > 0:
            state = "partial"
        else:
            state = "pending"
        if item["fee_type__is_one_time"]:
            bucket = fee_status["once"]
        else:
            bucket = fee_status["session"].setdefault(str(item["session_id"]), {})
        bucket.setdefault(str(item["student_id"]), {})[str(item["fee_type_id"])] = state
    fathers = {
        str(s["id"]): s["father_name"]
        for s in Student.objects.filter(status="active").values("id", "father_name")
    }
    assign_data = {"students": student_class, "fees": fee_status, "fathers": fathers}

    return render(
        request,
        "fees/fee_assign.html",
        {"form": form, "rows": rows, "assign_data": assign_data},
    )


@login_required
@locked_post
def fee_detail(request, pk):
    fee = get_object_or_404(
        StudentFee.objects.select_related("student__school_class", "fee_type"), pk=pk
    )
    if request.method == "POST":
        form = PaymentForm(request.POST, fee=fee)
        if form.is_valid():
            payment = form.save(commit=False)
            payment.student_fee = fee
            payment.save()
            messages.success(request, f"Payment received. Receipt {payment.receipt_no}.")
            return redirect("receipt", pk=payment.pk)
    else:
        form = PaymentForm(fee=fee)
    return render(
        request,
        "fees/fee_detail.html",
        {"fee": fee, "form": form, "payments": fee.payments.all()},
    )


@login_required
def fee_edit(request, pk):
    fee = get_object_or_404(StudentFee, pk=pk)
    return handle_form(
        request,
        StudentFeeForm,
        title=f"Edit {fee.fee_type} - {fee.student.name}",
        cancel_url=reverse("fee_detail", args=[pk]),
        success_message="Fee updated.",
        instance=fee,
        on_success=lambda obj: redirect("fee_detail", pk=obj.pk),
    )


@login_required
def fee_delete(request, pk):
    fee = get_object_or_404(StudentFee, pk=pk)
    if request.method == "POST" and fee.payments.exists():
        messages.error(request, "Payments exist for this fee. Delete the payments first.")
        return redirect("fee_detail", pk=pk)
    return handle_delete(
        request,
        fee,
        label=f"{fee.fee_type} for {fee.student.name}",
        back_url=reverse("fee_detail", args=[pk]),
        success_url=reverse("fee_list"),
    )


@login_required
@locked_post
def student_receive(request, student_id):
    """Receive payment for several fees of one student; ONE combined receipt."""
    student = get_object_or_404(Student.objects.select_related("school_class"), pk=student_id)
    fees = list(
        StudentFee.objects.with_paid()
        .filter(student=student)
        .select_related("fee_type", "session")
        .order_by("-session__year", "fee_type__name")
    )
    fees = [f for f in fees if f.balance > 0]
    rows = [{"fee": f, "amount": "", "error": None} for f in fees]
    paid_on = timezone.localdate()
    remarks = ""
    if request.method == "POST":
        paid_on = safe_date(request.POST.get("paid_on")) or timezone.localdate()
        remarks = request.POST.get("remarks", "").strip()[:200]
        chosen, ok = [], True
        for row in rows:
            fee = row["fee"]
            raw = request.POST.get(f"amount_{fee.pk}", "").strip()
            row["amount"] = raw
            if not raw:
                continue  # nothing typed = this fee is not received now
            try:
                value = Decimal(raw)
            except (InvalidOperation, TypeError):
                row["error"], ok = "Enter a valid amount.", False
                continue
            if value <= 0:
                row["error"], ok = "Amount must be more than 0.", False
            elif value > fee.balance:
                row["error"], ok = f"More than balance ({fee.balance}).", False
            else:
                chosen.append((fee, value))
        if ok and not chosen:
            messages.error(request, "Enter the amount for at least one fee.")
        elif ok:
            with transaction.atomic():
                receipt_no = Payment(paid_on=paid_on)._next_receipt_no()
                first = None
                for fee, value in chosen:
                    pay = Payment(
                        student_fee=fee, amount=value, paid_on=paid_on,
                        remarks=remarks, receipt_no=receipt_no,
                    )
                    pay.save()
                    first = first or pay
            messages.success(request, f"Payment received. Receipt {receipt_no}.")
            return redirect("receipt", pk=first.pk)
    return render(
        request,
        "fees/student_receive.html",
        {"student": student, "rows": rows, "paid_on": paid_on, "remarks": remarks},
    )


@login_required
def receipt(request, pk):
    payment = get_object_or_404(Payment, pk=pk)
    items = list(
        Payment.objects.filter(receipt_no=payment.receipt_no)
        .select_related("student_fee__student__school_class", "student_fee__fee_type", "student_fee__session")
        .order_by("id")
    )
    student = items[0].student_fee.student
    # one receipt = one student; ignore anything odd with same number
    items = [i for i in items if i.student_fee.student_id == student.pk] or [payment]
    fee_ids = {i.student_fee_id for i in items}
    fees = StudentFee.objects.with_paid().filter(pk__in=fee_ids)
    balance = sum((f.balance for f in fees), Decimal("0"))
    return render(
        request,
        "fees/receipt.html",
        {
            "payment": items[0],
            "items": items,
            "student": student,
            "total": sum((i.amount for i in items), Decimal("0")),
            "balance": balance,
            "fully_paid": balance <= 0,
            "back_pk": items[0].student_fee_id,
        },
    )


@login_required
def payment_delete(request, pk):
    payment = get_object_or_404(Payment, pk=pk)
    fee_url = reverse("fee_detail", args=[payment.student_fee_id])
    if not request.user.is_superuser:
        messages.error(request, "Only the main admin can delete a payment.")
        return redirect(fee_url)
    return handle_delete(
        request,
        payment,
        label=f"Payment {payment.receipt_no}",
        back_url=fee_url,
        success_url=fee_url,
    )


@login_required
def fee_type_list(request):
    if request.method == "POST":
        form = FeeTypeForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Fee type added.")
            return redirect("fee_type_list")
    else:
        form = FeeTypeForm()
    return render(
        request,
        "fees/fee_type_list.html",
        {"fee_types": FeeType.objects.all(), "form": form},
    )


@login_required
def fee_type_edit(request, pk):
    fee_type = get_object_or_404(FeeType, pk=pk)
    return handle_form(
        request,
        FeeTypeForm,
        title=f"Edit {fee_type.name}",
        cancel_url=reverse("fee_type_list"),
        success_message="Fee type updated.",
        instance=fee_type,
        on_success=lambda obj: redirect("fee_type_list"),
    )


@login_required
def fee_type_delete(request, pk):
    fee_type = get_object_or_404(FeeType, pk=pk)
    return handle_delete(
        request,
        fee_type,
        label=f"Fee type {fee_type.name}",
        back_url=reverse("fee_type_list"),
        success_url=reverse("fee_type_list"),
    )


@login_required
def fee_report(request):
    today = timezone.localdate()
    start = safe_date(request.GET.get("from")) or today.replace(day=1)
    end = safe_date(request.GET.get("to")) or today
    session_id = pick_session(request, default_current=False)

    payments = Payment.objects.filter(paid_on__range=(start, end)).select_related(
        "student_fee__student__school_class", "student_fee__fee_type"
    )
    if session_id:
        payments = payments.filter(student_fee__session_id=session_id)
    total = payments.aggregate(t=Sum("amount"))["t"] or 0
    by_type = (
        payments.order_by()
        .values("student_fee__fee_type__name")
        .annotate(total=Sum("amount"), count=Count("id"))
        .order_by("-total")
    )
    by_class = (
        payments.order_by()
        .values(
            "student_fee__student__school_class__name",
            "student_fee__student__school_class__section",
        )
        .annotate(total=Sum("amount"), count=Count("id"))
        .order_by("student_fee__student__school_class__name")
    )

    pending = defaultdict(lambda: Decimal("0"))
    unpaid = (
        StudentFee.objects.with_paid()
        .filter(paid__lt=F("amount"))
        .select_related("student__school_class")
    )
    if session_id:
        unpaid = unpaid.filter(session_id=session_id)
    for fee in unpaid:
        pending[fee.student.school_class] += fee.balance
    pending_rows = sorted(pending.items(), key=lambda item: str(item[0]))

    return render(
        request,
        "fees/fee_report.html",
        {
            "today": today,
            "start": start,
            "end": end,
            "sessions": Session.objects.all(),
            "selected_session": str(session_id) if session_id else "all",
            "session_label": Session.objects.filter(pk=session_id).first() if session_id else None,
            "total": total,
            "by_type": by_type,
            "by_class": by_class,
            "pending_rows": pending_rows,
            "pending_total": sum(pending.values(), Decimal("0")),
            "page": paginate(
                request,
                student_search(payments, request.GET, prefix="student_fee__student__"),
                per_page=25,
            ),
        },
    )


@login_required
def session_list(request):
    if request.method == "POST":
        form = SessionForm(request.POST)
        if form.is_valid():
            session = form.save()
            messages.success(request, f"Session {session} added.")
            return redirect("session_list")
    else:
        form = SessionForm()
    Session.get_current()  # makes sure one session exists and is current
    sessions = Session.objects.annotate(fee_count=Count("fees"), charged=Sum("fees__amount"))
    return render(request, "fees/session_list.html", {"sessions": sessions, "form": form})


@login_required
def session_set_current(request, pk):
    session = get_object_or_404(Session, pk=pk)
    if request.method == "POST":
        session.is_current = True
        session.save()
        messages.success(request, f"Session {session} is now the current session.")
    return redirect("session_list")


@login_required
def session_delete(request, pk):
    session = get_object_or_404(Session, pk=pk)
    if request.method == "POST" and (session.is_current or session.fees.exists()):
        messages.error(
            request, "The current session, or a session that has fees, cannot be deleted."
        )
        return redirect("session_list")
    return handle_delete(
        request,
        session,
        label=f"Session {session}",
        back_url=reverse("session_list"),
        success_url=reverse("session_list"),
    )


def defaulter_rows(request):
    """Students who still owe money: one row per student, all chosen sessions together.
    Same rule as the Fee Report: a fee is pending while payments are less than its amount."""
    session_id = pick_session(request, default_current=False)
    class_id = to_int(request.GET.get("class"))
    include_inactive = request.GET.get("inactive") == "1"
    sort = request.GET.get("sort", "class")

    fees = (
        StudentFee.objects.with_paid()
        .filter(paid__lt=F("amount"))
        .select_related("student__school_class", "fee_type")
    )
    if session_id:
        fees = fees.filter(session_id=session_id)
    if class_id:
        fees = fees.filter(student__school_class_id=class_id)
    if not include_inactive:
        fees = fees.filter(student__status="active")

    by_student = {}
    for fee in fees:
        row = by_student.get(fee.student_id)
        if row is None:
            row = by_student[fee.student_id] = {
                "student": fee.student,
                "types": [],
                "amount": Decimal("0"),
                "paid": Decimal("0"),
            }
        if fee.fee_type.name not in row["types"]:
            row["types"].append(fee.fee_type.name)
        row["amount"] += fee.amount
        row["paid"] += fee.paid_amount
    rows = list(by_student.values())
    for row in rows:
        row["balance"] = row["amount"] - row["paid"]
        row["fee_names"] = ", ".join(row["types"])
    if sort == "balance":
        rows.sort(key=lambda r: (-r["balance"], r["student"].name.lower()))
    else:
        rows.sort(key=lambda r: (str(r["student"].school_class), r["student"].name.lower()))
    return rows, {
        "session_id": session_id,
        "class_id": class_id,
        "include_inactive": include_inactive,
        "sort": "balance" if sort == "balance" else "class",
    }


@login_required
def fee_defaulters(request):
    rows, opts = defaulter_rows(request)
    return render(
        request,
        "fees/fee_defaulters.html",
        {
            "today": timezone.localdate(),
            "rows": rows,
            "classes": SchoolClass.objects.all(),
            "sessions": Session.objects.all(),
            "selected_session": str(opts["session_id"]) if opts["session_id"] else "all",
            "session_label": Session.objects.filter(pk=opts["session_id"]).first(),
            "selected_class": str(opts["class_id"]) if opts["class_id"] else "",
            "class_label": SchoolClass.objects.filter(pk=opts["class_id"]).first(),
            "include_inactive": opts["include_inactive"],
            "sort": opts["sort"],
            "total_balance": sum((r["balance"] for r in rows), Decimal("0")),
            "query": request.GET.urlencode(),
        },
    )


@login_required
def fee_defaulters_excel(request):
    rows, opts = defaulter_rows(request)
    headers = [
        "#", "Admission No", "Student", "Father", "Class", "Phone",
        "Pending fees", "Total fees", "Received", "Balance due",
    ]
    data = [
        [
            i, r["student"].admission_no, r["student"].name, r["student"].father_name,
            str(r["student"].school_class), r["student"].phones_text, r["fee_names"],
            r["amount"], r["paid"], r["balance"],
        ]
        for i, r in enumerate(rows, 1)
    ]
    data.append([])
    data.append(["", "", "", "", "", "", "TOTAL",
                 sum((r["amount"] for r in rows), Decimal("0")),
                 sum((r["paid"] for r in rows), Decimal("0")),
                 sum((r["balance"] for r in rows), Decimal("0"))])
    content = build_xlsx("Fee Defaulters", headers, data, [5, 14, 24, 24, 14, 34, 32, 13, 13, 13])
    response = HttpResponse(
        content,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = (
        f'attachment; filename="fee_defaulters_{timezone.localdate():%Y-%m-%d}.xlsx"'
    )
    return response


@login_required
def fee_vouchers(request):
    """Fee vouchers (the slip a student takes home BEFORE paying): one A4 page per
    student with every unpaid fee, printed as 1-3 copies side by side."""
    today = timezone.localdate()
    session_id = pick_session(request, default_current=True)
    class_id = to_int(request.GET.get("class"))
    student_id = to_int(request.GET.get("student"))
    copies = to_int(request.GET.get("copies")) or 2
    copies = copies if copies in (1, 2, 3) else 2
    due_date = safe_date(request.GET.get("due")) or today + timedelta(days=10)
    note = request.GET.get("note", "").strip()[:150]

    fees = (
        StudentFee.objects.with_paid()
        .filter(paid__lt=F("amount"))
        .select_related("student__school_class", "fee_type", "session")
    )
    if session_id:
        fees = fees.filter(session_id=session_id)
    if student_id:
        fees = fees.filter(student_id=student_id)
    else:
        fees = fees.filter(student__status="active")
        if class_id:
            fees = fees.filter(student__school_class_id=class_id)
    fees = fees.order_by("student__school_class__name", "student__school_class__section",
                         "student__name", "student_id", "created_at", "id")

    vouchers = {}
    for fee in fees:
        v = vouchers.setdefault(
            fee.student_id, {"student": fee.student, "items": [], "total": Decimal("0")}
        )
        v["items"].append(fee)
        v["total"] += fee.balance
    vouchers = list(vouchers.values())
    labels = ["Student Copy", "School Copy", "Bank Copy"][:copies]

    return render(
        request,
        "fees/fee_vouchers.html",
        {
            "today": today,
            "vouchers": vouchers,
            "labels": labels,
            "copies": copies,
            "due_date": due_date,
            "note": note,
            "classes": SchoolClass.objects.all(),
            "sessions": Session.objects.all(),
            "selected_session": str(session_id) if session_id else "all",
            "selected_class": str(class_id) if class_id else "",
            "student_id": student_id or "",
            "total_due": sum((v["total"] for v in vouchers), Decimal("0")),
        },
    )
