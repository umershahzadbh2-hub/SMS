from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from academics.models import SchoolClass, Subject
from core.search import word_start
from core.utils import handle_delete, handle_form, paginate, to_int
from students.models import Student

from .forms import ExamForm
from .models import Exam, Result
from .utils import build_cards


def _exam_students(exam):
    """Active students of the exam's class, plus anyone who already has marks."""
    return (
        Student.objects.filter(
            Q(school_class=exam.school_class, status="active") | Q(results__exam=exam)
        )
        .distinct()
        .order_by("name")
    )


@login_required
def exam_list(request):
    class_id = to_int(request.GET.get("class"))
    queryset = (
        Exam.objects.select_related("school_class")
        .annotate(students_marked=Count("results__student", distinct=True))
        .order_by("-start_date", "name")
    )
    if class_id:
        queryset = queryset.filter(school_class_id=class_id)
    queryset = word_start(queryset, "name", request.GET.get("q_exam", ""))
    return render(
        request,
        "exams/exam_list.html",
        {
            "page": paginate(request, queryset),
            "classes": SchoolClass.objects.all(),
            "selected_class": str(class_id) if class_id else "",
        },
    )


@login_required
def exam_create(request):
    initial = {}
    class_id = to_int(request.GET.get("class"))
    if class_id:
        initial["school_class"] = class_id
    return handle_form(
        request,
        ExamForm,
        title="Add Exam",
        cancel_url=reverse("exam_list"),
        success_message="Exam added.",
        initial=initial,
        on_success=lambda obj: redirect("exam_detail", pk=obj.pk),
    )


@login_required
def exam_edit(request, pk):
    exam = get_object_or_404(Exam, pk=pk)
    return handle_form(
        request,
        ExamForm,
        title=f"Edit {exam}",
        cancel_url=reverse("exam_detail", args=[pk]),
        success_message="Exam updated.",
        instance=exam,
        on_success=lambda obj: redirect("exam_detail", pk=obj.pk),
    )


@login_required
def exam_delete(request, pk):
    exam = get_object_or_404(Exam, pk=pk)
    return handle_delete(
        request,
        exam,
        label=f"Exam {exam}",
        back_url=reverse("exam_detail", args=[pk]),
        success_url=reverse("exam_list"),
    )


@login_required
def exam_detail(request, pk):
    exam = get_object_or_404(Exam.objects.select_related("school_class"), pk=pk)
    students = list(_exam_students(exam))
    entered = dict(
        Result.objects.filter(exam=exam).values_list("subject").annotate(n=Count("id"))
    )
    subjects = [
        {"subject": s, "entered": entered.get(s.pk, 0)} for s in exam.school_class.subjects.all()
    ]
    return render(
        request,
        "exams/exam_detail.html",
        {"exam": exam, "students": students, "subjects": subjects},
    )


@login_required
def marks_entry(request, pk, subject_pk):
    exam = get_object_or_404(Exam.objects.select_related("school_class"), pk=pk)
    subject = get_object_or_404(Subject, pk=subject_pk, school_class=exam.school_class)
    students = list(_exam_students(exam))
    existing = {r.student_id: r for r in Result.objects.filter(exam=exam, subject=subject)}

    posted, errors = {}, {}
    if request.method == "POST":
        for student in students:
            raw = request.POST.get(f"marks_{student.pk}", "").strip()
            posted[student.pk] = raw
            if raw == "":
                continue
            try:
                value = Decimal(raw)
            except InvalidOperation:
                errors[student.pk] = "Enter a number"
                continue
            if not value.is_finite() or value < 0 or value > subject.total_marks:
                errors[student.pk] = f"Between 0 and {subject.total_marks}"

        if not errors:
            with transaction.atomic():
                for student in students:
                    raw = posted[student.pk]
                    if raw == "":
                        if student.pk in existing:
                            existing[student.pk].delete()
                        continue
                    Result.objects.update_or_create(
                        exam=exam,
                        student=student,
                        subject=subject,
                        defaults={"obtained_marks": Decimal(raw)},
                    )
            messages.success(request, f"{subject.name} marks saved.")
            return redirect("exam_detail", pk=exam.pk)
        messages.error(request, "Please fix the highlighted marks.")

    rows = []
    for student in students:
        if student.pk in posted:
            value = posted[student.pk]
        elif student.pk in existing:
            value = format(existing[student.pk].obtained_marks.normalize(), "f")
        else:
            value = ""
        rows.append({"student": student, "value": value, "error": errors.get(student.pk)})

    return render(
        request,
        "exams/marks_entry.html",
        {"exam": exam, "subject": subject, "rows": rows},
    )


@login_required
def result_card(request, pk, student_pk):
    exam = get_object_or_404(Exam.objects.select_related("school_class"), pk=pk)
    student = get_object_or_404(Student.objects.select_related("school_class"), pk=student_pk)
    card = build_cards(exam, [student])[0]
    return render(request, "exams/result_card.html", {"card": card, "exam": exam})


@login_required
def exam_cards(request, pk):
    exam = get_object_or_404(Exam.objects.select_related("school_class"), pk=pk)
    students = list(_exam_students(exam).select_related("school_class"))
    return render(
        request,
        "exams/exam_cards.html",
        {"exam": exam, "cards": build_cards(exam, students)},
    )


@login_required
def exam_sheet(request, pk):
    exam = get_object_or_404(Exam.objects.select_related("school_class"), pk=pk)
    students = list(_exam_students(exam))
    return render(
        request,
        "exams/exam_sheet.html",
        {
            "exam": exam,
            "subjects": list(exam.school_class.subjects.all()),
            "cards": build_cards(exam, students),
        },
    )
