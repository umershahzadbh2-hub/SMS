from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import ProtectedError
from django.shortcuts import redirect, render
from django.utils.dateparse import parse_date


def to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def safe_date(value):
    try:
        return parse_date(value or "")
    except ValueError:
        return None


def paginate(request, queryset, per_page=20):
    return Paginator(queryset, per_page).get_page(request.GET.get("page"))


def handle_form(
    request,
    form_class,
    *,
    title,
    cancel_url,
    success_message,
    on_success,
    instance=None,
    initial=None,
    template_name="form_page.html",
):
    """Generic create/edit view. `on_success(obj)` must return a redirect."""
    if request.method == "POST":
        form = form_class(request.POST, request.FILES, instance=instance)
        if form.is_valid():
            obj = form.save()
            messages.success(request, success_message)
            return on_success(obj)
    else:
        form = form_class(instance=instance, initial=initial)
    return render(
        request,
        template_name,
        {"form": form, "title": title, "cancel_url": cancel_url},
    )


def handle_delete(request, obj, *, label, back_url, success_url):
    """Generic confirm-and-delete view that survives PROTECTed relations."""
    if request.method == "POST":
        try:
            obj.delete()
        except ProtectedError:
            messages.error(
                request,
                f"{label} cannot be deleted because other records depend on it.",
            )
            return redirect(back_url)
        messages.success(request, f"{label} deleted.")
        return redirect(success_url)
    return render(
        request,
        "confirm_delete.html",
        {"label": label, "cancel_url": back_url},
    )
