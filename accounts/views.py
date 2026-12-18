from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.models import Group
from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.utils import handle_form, paginate, to_int

from .decorators import superuser_required
from .forms import UserCreateForm, UserEditForm, UserSetPasswordForm

User = get_user_model()


@superuser_required
def user_list(request):
    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "all")
    group_id = to_int(request.GET.get("group"))

    queryset = User.objects.prefetch_related(
        Prefetch("groups", queryset=Group.objects.order_by("name"))
    ).order_by("username")

    if q:
        queryset = queryset.filter(
            Q(username__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(email__icontains=q)
        )
    if status == "active":
        queryset = queryset.filter(is_active=True)
    elif status == "inactive":
        queryset = queryset.filter(is_active=False)
    else:
        status = "all"
    if group_id:
        queryset = queryset.filter(groups__id=group_id)

    return render(
        request,
        "accounts/user_list.html",
        {
            "page": paginate(request, queryset),
            "total": queryset.count(),
            "groups": Group.objects.order_by("name"),
            "q": q,
            "status": status,
            "selected_group": str(group_id) if group_id else "",
        },
    )


@superuser_required
def user_create(request):
    return handle_form(
        request,
        UserCreateForm,
        title="New user",
        cancel_url=reverse("user_list"),
        success_message="User created.",
        on_success=lambda user: redirect("user_list"),
        template_name="accounts/user_form.html",
    )


@superuser_required
def user_edit(request, pk):
    user = get_object_or_404(User, pk=pk)
    return handle_form(
        request,
        UserEditForm,
        title=f"Edit user: {user.username}",
        cancel_url=reverse("user_list"),
        success_message="User updated.",
        on_success=lambda obj: redirect("user_list"),
        instance=user,
        template_name="accounts/user_form.html",
    )


@superuser_required
def user_password(request, pk):
    """Administrator sets a new password for any user (no old password needed)."""
    user = get_object_or_404(User, pk=pk)
    form = UserSetPasswordForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        if user == request.user:
            update_session_auth_hash(request, user)  # keep the admin logged in
        messages.success(request, f"Password changed for {user.username}.")
        return redirect("user_list")
    return render(
        request,
        "accounts/user_password.html",
        {"form": form, "target": user, "cancel_url": reverse("user_list")},
    )
