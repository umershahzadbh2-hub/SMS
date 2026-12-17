from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from academics.models import SchoolClass
from core.search import student_search
from core.utils import handle_delete, handle_form, paginate, to_int
from exams.models import Exam
from fees.models import StudentFee

from .forms import StudentForm
from .models import Student


@login_required
def student_list(request):
    queryset = Student.objects.select_related("school_class")
    class_id = to_int(request.GET.get("class"))
    gender = request.GET.get("gender", "")
    status = request.GET.get("status", "active")

    queryset = student_search(queryset, request.GET)
    if class_id:
        queryset = queryset.filter(school_class_id=class_id)
    if gender in ("M", "F"):
        queryset = queryset.filter(gender=gender)
    if status in dict(Student.STATUS_CHOICES):
        queryset = queryset.filter(status=status)

    counts = queryset.aggregate(
        total=Count("id"),
        boys=Count("id", filter=Q(gender="M")),
        girls=Count("id", filter=Q(gender="F")),
    )
    return render(
        request,
        "students/student_list.html",
        {
            "page": paginate(request, queryset),
            "counts": counts,
            "classes": SchoolClass.objects.all(),
            "selected_class": str(class_id) if class_id else "",
            "gender": gender,
            "status": status,
            "status_choices": Student.STATUS_CHOICES,
        },
    )


@login_required
def student_create(request):
    initial = {}
    class_id = to_int(request.GET.get("class"))
    if class_id:
        initial["school_class"] = class_id
    return handle_form(
        request,
        StudentForm,
        title="New Admission",
        template_name="students/student_form.html",
        cancel_url=reverse("student_list"),
        success_message="Admission completed successfully.",
        initial=initial,
        on_success=lambda obj: redirect("student_detail", pk=obj.pk),
    )


@login_required
def student_edit(request, pk):
    student = get_object_or_404(Student, pk=pk)
    return handle_form(
        request,
        StudentForm,
        title=f"Edit {student.name}",
        template_name="students/student_form.html",
        cancel_url=reverse("student_detail", args=[pk]),
        success_message="Student updated.",
        instance=student,
        on_success=lambda obj: redirect("student_detail", pk=obj.pk),
    )


@login_required
def student_delete(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if not request.user.is_superuser:
        messages.error(request, "Only the main admin can delete a student.")
        return redirect("student_detail", pk=pk)
    if StudentFee.objects.filter(student=student, payments__isnull=False).exists():
        messages.error(
            request,
            "This student has payment records and cannot be deleted. "
            "Edit the student and set Status to 'Left school' instead.",
        )
        return redirect("student_detail", pk=pk)
    return handle_delete(
        request,
        student,
        label=f"Student {student.name}",
        back_url=reverse("student_detail", args=[pk]),
        success_url=reverse("student_list"),
    )


@login_required
def student_detail(request, pk):
    student = get_object_or_404(Student.objects.select_related("school_class"), pk=pk)
    fees = list(
        StudentFee.objects.with_paid()
        .filter(student=student)
        .select_related("fee_type")
        .order_by("-created_at")
    )
    fee_totals = {
        "amount": sum(f.amount for f in fees),
        "paid": sum(f.paid_amount for f in fees),
    }
    fee_totals["balance"] = fee_totals["amount"] - fee_totals["paid"]
    exams = (
        Exam.objects.filter(Q(results__student=student))
        .select_related("school_class")
        .distinct()
        .order_by("-start_date")
    )
    return render(
        request,
        "students/student_detail.html",
        {"student": student, "fees": fees, "fee_totals": fee_totals, "exams": exams},
    )
