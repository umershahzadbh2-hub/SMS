import os
import threading
from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncMonth
from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from academics.models import SchoolClass
from fees.models import Payment, StudentFee
from students.models import Student

from . import backup as backup_tools
from .forms import SchoolProfileForm
from .lan import is_local_request
from .models import SchoolProfile
from .utils import handle_form


def fee_collection_by_month(today, months=6):
    """Money received per month for the last `months` months (zero months included).
    Same source as the Fee Report: Payment.amount grouped by paid_on."""
    starts = []
    year, month = today.year, today.month
    for _ in range(months):
        starts.append(date(year, month, 1))
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    starts.reverse()
    totals = {
        row["m"]: row["t"]
        for row in Payment.objects.filter(paid_on__gte=starts[0])
        .annotate(m=TruncMonth("paid_on"))
        .values("m")
        .annotate(t=Sum("amount"))
    }
    return {
        "labels": [d.strftime("%b %Y") for d in starts],
        "values": [float(totals.get(d, Decimal("0"))) for d in starts],
    }


def pending_fees_by_class():
    """Unpaid balance per class over all sessions (same rule as the Fee Report)."""
    pending = {}
    unpaid = (
        StudentFee.objects.with_paid()
        .filter(paid__lt=F("amount"))
        .values_list("student__school_class_id", "amount", "paid")
    )
    for class_id, amount, paid in unpaid:
        pending[class_id] = pending.get(class_id, Decimal("0")) + (amount - paid)
    names = {c.pk: str(c) for c in SchoolClass.objects.filter(pk__in=pending)}
    rows = sorted(((names[cid], total) for cid, total in pending.items()), key=lambda r: r[0])
    return {"labels": [r[0] for r in rows], "values": [float(r[1]) for r in rows]}


def _backup_reminder():
    """Text for the dashboard if no backup was made for a week, else ''."""
    age = backup_tools.last_backup_age_days()
    if age is None:
        return "No backup has been made yet."
    if age >= 7:
        return f"The last backup is {age} days old."
    return ""


@login_required
def dashboard(request):
    today = timezone.localdate()
    active = Student.objects.filter(status="active")
    stats = active.aggregate(
        total=Count("id"),
        boys=Count("id", filter=Q(gender="M")),
        girls=Count("id", filter=Q(gender="F")),
    )
    classes = SchoolClass.objects.filter(is_active=True).with_counts()

    collected_month = (
        Payment.objects.filter(paid_on__year=today.year, paid_on__month=today.month)
        .aggregate(t=Sum("amount"))["t"]
        or 0
    )
    charged = StudentFee.objects.aggregate(t=Sum("amount"))["t"] or 0
    received = Payment.objects.aggregate(t=Sum("amount"))["t"] or 0

    pending = pending_fees_by_class()
    top = max(pending["values"], default=0)
    pending_rows = [
        {"name": name, "total": total, "pct": round(total * 100 / top)}
        for name, total in zip(pending["labels"], pending["values"])
    ]

    context = {
        "stats": stats,
        "classes": classes,
        "classes_count": classes.count(),
        "collected_month": collected_month,
        "pending_total": charged - received,
        "charged": charged,
        "received": received,
        "recovery": min(100, int(received * 100 / charged)) if charged else 0,
        "recent_students": Student.objects.select_related("school_class").order_by(
            "-created_at"
        )[:6],
        "recent_payments": Payment.objects.select_related(
            "student_fee__student", "student_fee__fee_type"
        ).order_by("-created_at")[:6],
        "today": today,
        "fee_chart": fee_collection_by_month(today),
        "pending_rows": pending_rows,
        "backup_reminder": request.user.is_staff and _backup_reminder(),
    }
    return render(request, "core/dashboard.html", context)


@login_required
def school_profile(request):
    if not request.user.is_staff:
        messages.error(request, "Only staff members can edit the school profile.")
        return redirect("dashboard")
    return handle_form(
        request,
        SchoolProfileForm,
        title="School Profile",
        template_name="core/school_profile.html",
        cancel_url=reverse("dashboard"),
        success_message="School profile saved.",
        instance=SchoolProfile.get_solo(),
        on_success=lambda obj: redirect("school_profile"),
    )


@login_required
@require_POST
def shutdown_app(request):
    """Stop the desktop exe (it has no console window to close). Desktop build only."""
    if not settings.DESKTOP_APP:
        raise Http404
    if not is_local_request(request):  # LAN mode: other PCs must not stop the main PC's server
        return HttpResponseForbidden("Only the main PC can close the application.")
    threading.Timer(0.7, os._exit, args=(0,)).start()
    return HttpResponse(
        "<!doctype html><meta charset='utf-8'><title>Stopped</title>"
        "<body style='font-family:system-ui,sans-serif;text-align:center;padding:4rem 1rem;color:#1f2a3d'>"
        "<h2>The application has been stopped.</h2>"
        "<p>You can close this tab. Double-click the program icon to start it again.</p></body>"
    )


# ---------------------------------------------------------------- backup & restore
def _staff_only(request):
    """True if allowed. Otherwise queues an error message and returns False."""
    if request.user.is_staff:
        return True
    messages.error(request, "Only staff members can use Backup & Restore.")
    return False


@login_required
def backup_page(request):
    if not _staff_only(request):
        return redirect("dashboard")
    age = backup_tools.last_backup_age_days()
    return render(
        request,
        "core/backup.html",
        {
            "backups": backup_tools.list_backups(),
            "backup_dir": backup_tools.backup_dir(),
            "age_days": age,
            "can_restore": request.user.is_superuser,
        },
    )


@login_required
@require_POST
def backup_create(request):
    if not _staff_only(request):
        return redirect("dashboard")
    try:
        name = backup_tools.create_backup()
    except (OSError, backup_tools.BackupError) as exc:
        messages.error(request, f"Backup failed: {exc}")
    else:
        messages.success(
            request,
            f"Backup saved: {name}. Download it and keep a copy on a USB drive or another PC.",
        )
    return redirect("backup")


@login_required
def backup_download(request, name):
    if not _staff_only(request):
        return redirect("dashboard")
    try:
        path = backup_tools.backup_path(name)
    except backup_tools.BackupError:
        raise Http404
    return FileResponse(open(path, "rb"), as_attachment=True, filename=path.name)


@login_required
@require_POST
def backup_delete(request, name):
    if not _staff_only(request):
        return redirect("dashboard")
    try:
        backup_tools.backup_path(name).unlink()
    except (OSError, backup_tools.BackupError) as exc:
        messages.error(request, f"Could not delete: {exc}")
    else:
        messages.success(request, f"Deleted backup {name}.")
    return redirect("backup")


@login_required
@require_POST
def backup_restore(request):
    if not request.user.is_superuser:
        messages.error(request, "Only the main admin (superuser) can restore a backup.")
        return redirect("backup" if request.user.is_staff else "dashboard")
    if request.POST.get("confirm", "").strip() != "RESTORE":
        messages.error(request, "Restore was not done. Type RESTORE in capital letters to confirm.")
        return redirect("backup")
    saved = request.POST.get("saved", "")
    upload = request.FILES.get("file")
    if bool(saved) == bool(upload):
        messages.error(request, "Choose a saved backup OR upload a backup file (not both, not none).")
        return redirect("backup")
    try:
        if upload:
            tmp = backup_tools.backup_dir() / "_uploaded.tmp"
            try:
                with open(tmp, "wb") as out:
                    for chunk in upload.chunks():
                        out.write(chunk)
                safety = backup_tools.restore_backup(tmp)
            finally:
                tmp.unlink(missing_ok=True)
        else:
            safety = backup_tools.restore_backup(backup_tools.backup_path(saved))
    except (OSError, backup_tools.BackupError) as exc:
        messages.error(request, f"Restore was not done. {exc}")
        return redirect("backup")
    logout(request)  # the restored data has its own users and passwords
    return render(request, "core/backup_done.html", {"safety": safety})
