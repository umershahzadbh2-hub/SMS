"""Server-side safety rules for deleting / deactivating users.

The buttons in the templates are only a convenience; every rule here is
checked again in the views, so a hand-typed URL cannot bypass it.
"""

from django.contrib.auth import get_user_model

User = get_user_model()


def is_last_active_superuser(user):
    """True if `user` is an active Administrator and no other active one exists."""
    if not (user.is_superuser and user.is_active):
        return False
    return not User.objects.filter(is_superuser=True, is_active=True).exclude(pk=user.pk).exists()


def linked_records(user):
    """Records in other tables that point at `user`, as [(name, count), ...].

    Found automatically from the model relations, so a model added later that
    links to User is covered without changing this code. Django's own
    group/permission link tables are hidden relations and are not counted.
    """
    found = []
    for rel in user._meta.related_objects:
        count = rel.related_model._base_manager.filter(**{rel.field.name: user}).count()
        if count:
            found.append((str(rel.related_model._meta.verbose_name_plural), count))
    return found


def delete_block_reason(request_user, user):
    """Why `user` must not be deleted, or None when deleting is allowed."""
    if user.pk == request_user.pk:
        return "You cannot delete your own account."
    if is_last_active_superuser(user):
        return "The last active Administrator cannot be deleted."
    linked = linked_records(user)
    if linked:
        details = ", ".join(f"{count} {name}" for name, count in linked)
        return (
            f"{user.username} cannot be deleted because other records are linked to this user "
            f"({details}). Deactivate the user instead."
        )
    return None


def deactivate_block_reason(request_user, user):
    """Why `user` must not be deactivated, or None when it is allowed."""
    if user.pk == request_user.pk:
        return "You cannot deactivate your own account."
    if is_last_active_superuser(user):
        return "The last active Administrator cannot be deactivated."
    return None
