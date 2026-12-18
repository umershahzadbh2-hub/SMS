from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.models import Group
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.utils import handle_delete, handle_form, paginate, to_int

from .decorators import superuser_required
from .forms import GroupForm, UserCreateForm, UserEditForm, UserSetPasswordForm
from .safety import deactivate_block_reason, delete_block_reason, is_last_active_superuser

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

    page = paginate(request, queryset)
    # Per-row flags only hide the buttons; user_delete / user_toggle_active re-check on the server.
    for u in page:
        u.is_self = u.pk == request.user.pk
        u.is_protected = u.is_self or is_last_active_superuser(u)

    return render(
        request,
        "accounts/user_list.html",
        {
            "page": page,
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


@superuser_required
def user_delete(request, pk):
    """Confirm page on GET; the actual delete happens only on POST."""
    user = get_object_or_404(User, pk=pk)
    with transaction.atomic():
        reason = delete_block_reason(request.user, user)
        if reason:
            messages.error(request, reason)
            return redirect("user_list")
        return handle_delete(
            request,
            user,
            label=f'user "{user.username}"',
            back_url=reverse("user_list"),
            success_url=reverse("user_list"),
        )


@superuser_required
@require_POST
def user_toggle_active(request, pk):
    """Switch a user between Active and Inactive (POST only)."""
    user = get_object_or_404(User, pk=pk)
    with transaction.atomic():
        if user.is_active:
            reason = deactivate_block_reason(request.user, user)
            if reason:
                messages.error(request, reason)
                return redirect("user_list")
            user.is_active = False
            message = f"{user.username} deactivated. They can no longer log in."
        else:
            user.is_active = True
            message = f"{user.username} activated."
        user.save(update_fields=["is_active"])
    messages.success(request, message)
    return redirect("user_list")


# ---------------------------------------------------------------- Groups (roles)


@superuser_required
def group_list(request):
    groups = Group.objects.annotate(
        user_count=Count("user", distinct=True),
        perm_count=Count("permissions", distinct=True),
    ).order_by("name")
    return render(request, "accounts/group_list.html", {"groups": groups})


@superuser_required
def group_create(request):
    return handle_form(
        request,
        GroupForm,
        title="New group",
        cancel_url=reverse("group_list"),
        success_message="Group created.",
        on_success=lambda group: redirect("group_list"),
        template_name="accounts/group_form.html",
    )


@superuser_required
def group_edit(request, pk):
    group = get_object_or_404(Group, pk=pk)
    return handle_form(
        request,
        GroupForm,
        title=f"Edit group: {group.name}",
        cancel_url=reverse("group_list"),
        success_message="Group updated.",
        on_success=lambda obj: redirect("group_list"),
        instance=group,
        template_name="accounts/group_form.html",
    )


@superuser_required
def group_delete(request, pk):
    """Confirm page (GET) that says how many users are in the group; deletes on POST only."""
    group = get_object_or_404(Group, pk=pk)
    members = group.user_set.order_by("username")
    user_count = members.count()
    if request.method == "POST":
        name = group.name
        group.delete()  # users stay; they only lose this group's permissions
        messages.success(request, f'Group "{name}" deleted.')
        return redirect("group_list")
    return render(
        request,
        "accounts/group_delete.html",
        {
            "group": group,
            "user_count": user_count,
            "members": members[:10],
            "more": max(user_count - 10, 0),
            "cancel_url": reverse("group_list"),
        },
    )
