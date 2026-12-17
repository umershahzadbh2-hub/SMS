from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core import backup as backup_tools
from core.search import student_search
from core.utils import handle_delete, handle_form, paginate, to_int
from students.models import Student

from .forms import SchoolClassForm, SubjectForm
from .models import SchoolClass, Subject


@login_required
def class_list(request):
    classes = list(SchoolClass.objects.with_counts())
    totals = {
        "total": sum(c.total for c in classes),
        "boys": sum(c.boys for c in classes),
        "girls": sum(c.girls for c in classes),
    }
    return render(request, "academics/class_list.html", {"classes": classes, "totals": totals})


@login_required
def class_create(request):
    return handle_form(
        request,
        SchoolClassForm,
        title="Add Class",
        cancel_url=reverse("class_list"),
        success_message="Class added.",
        on_success=lambda obj: redirect("class_detail", pk=obj.pk),
    )


@login_required
def class_edit(request, pk):
    school_class = get_object_or_404(SchoolClass, pk=pk)
    return handle_form(
        request,
        SchoolClassForm,
        title=f"Edit {school_class}",
        cancel_url=reverse("class_detail", args=[pk]),
        success_message="Class updated.",
        instance=school_class,
        on_success=lambda obj: redirect("class_detail", pk=obj.pk),
    )


@login_required
def class_delete(request, pk):
    school_class = get_object_or_404(SchoolClass, pk=pk)
    if request.method == "POST" and school_class.students.exists():
        messages.error(
            request, "This class has students. Move or remove them before deleting the class."
        )
        return redirect("class_detail", pk=pk)
    return handle_delete(
        request,
        school_class,
        label=f"Class {school_class}",
        back_url=reverse("class_detail", args=[pk]),
        success_url=reverse("class_list"),
    )


@login_required
def class_detail(request, pk):
    school_class = get_object_or_404(SchoolClass, pk=pk)

    if request.method == "POST":
        subject_form = SubjectForm(request.POST)
        if subject_form.is_valid():
            name = subject_form.cleaned_data["name"].strip()
            if Subject.objects.filter(school_class=school_class, name__iexact=name).exists():
                subject_form.add_error("name", "This subject already exists in the class.")
            else:
                subject = subject_form.save(commit=False)
                subject.school_class = school_class
                subject.name = name
                subject.save()
                messages.success(request, "Subject added.")
                return redirect("class_detail", pk=pk)
    else:
        subject_form = SubjectForm(initial={"total_marks": 100})

    gender = request.GET.get("gender", "")
    base = school_class.students.filter(status="active")
    counts = {
        "total": base.count(),
        "boys": base.filter(gender="M").count(),
        "girls": base.filter(gender="F").count(),
    }
    students = base.order_by("name")
    if gender in ("M", "F"):
        students = students.filter(gender=gender)
    students = student_search(students, request.GET)

    return render(
        request,
        "academics/class_detail.html",
        {
            "school_class": school_class,
            "counts": counts,
            "gender": gender,
            "page": paginate(request, students, per_page=30),
            "subjects": school_class.subjects.all(),
            "subject_form": subject_form,
        },
    )


@login_required
def subject_delete(request, pk):
    subject = get_object_or_404(Subject, pk=pk)
    class_url = reverse("class_detail", args=[subject.school_class_id])
    return handle_delete(
        request,
        subject,
        label=f"Subject {subject.name}",
        back_url=class_url,
        success_url=class_url,
    )


@login_required
def promote_students(request):
    """Year-end promotion: move the students of one class to the next class
    (or mark them "passed out"). Students left unticked stay where they are."""
    if not request.user.is_staff:
        messages.error(request, "Only staff members can promote students.")
        return redirect("class_list")

    classes = list(SchoolClass.objects.with_counts())
    from_id = to_int(request.POST.get("from") or request.GET.get("from"))
    to_raw = request.POST.get("to") or request.GET.get("to") or ""
    finish = to_raw == "passed"
    to_id = None if finish else to_int(to_raw)
    source = next((c for c in classes if c.pk == from_id), None)
    target = next((c for c in classes if c.pk == to_id and c.is_active), None)
    students = list(
        Student.objects.filter(school_class=source, status="active").order_by("name")
        if source else []
    )

    if request.method == "POST":
        problem = None
        if not source:
            problem = "Choose the class to promote from."
        elif not finish and not target:
            problem = "Choose the class to promote to, or 'Finished school'."
        elif target and target.pk == source.pk:
            problem = "'From' and 'To' class cannot be the same."
        else:
            allowed = {s.pk for s in students}
            ids = [i for i in (to_int(x) for x in request.POST.getlist("students")) if i in allowed]
            if not ids:
                problem = "No student is selected."
        if problem:
            messages.error(request, problem)
        else:
            try:
                saved = backup_tools.create_backup("before-promotion")
            except (OSError, backup_tools.BackupError) as exc:
                messages.error(request, f"Nothing was changed. The safety backup failed: {exc}")
            else:
                with transaction.atomic():
                    moved = Student.objects.filter(
                        pk__in=ids, school_class=source, status="active"
                    )
                    if finish:
                        count = moved.update(status="passed")
                    else:
                        count = moved.update(school_class=target)
                stayed = len(students) - count
                where = "marked as passed out" if finish else f"moved to {target}"
                messages.success(
                    request,
                    f"{count} student{'s' if count != 1 else ''} of {source} {where}."
                    f"{f' {stayed} stayed in {source}.' if stayed else ''} "
                    f"Safety backup saved first: {saved} (Backup & Restore).",
                )
                return redirect(f"{reverse('promote_students')}?from={source.pk}&to={to_raw}")
    return render(
        request,
        "academics/promote.html",
        {
            "classes": classes,
            "source": source,
            "target": target,
            "finish": finish,
            "students": students,
            "target_count": target.total if target else 0,
            "selected_to": to_raw,
        },
    )
