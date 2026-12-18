from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.auth.forms import SetPasswordForm, UserCreationForm

from core.forms import BootstrapMixin

from .permissions import allowed_permissions, build_matrix

User = get_user_model()

USER_FIELDS = ("username", "first_name", "last_name", "email", "is_active", "is_staff", "groups")

LABELS = {
    "username": "Username",
    "first_name": "First name",
    "last_name": "Last name",
    "email": "Email",
    "is_active": "Active (can log in)",
    "is_staff": "Admin panel access (/admin/)",
    "groups": "Groups (roles)",
}


class UserCreateForm(BootstrapMixin, UserCreationForm):
    """New user with password (Django's password validators run on it).

    is_superuser is deliberately NOT a field: superusers are made only in /admin/.
    """

    class Meta:
        model = User
        fields = USER_FIELDS
        labels = LABELS
        widgets = {"groups": forms.CheckboxSelectMultiple}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].label = "Password"
        self.fields["password2"].label = "Confirm password"
        self.fields["email"].required = False
        self.fields["groups"].required = False
        self.fields["is_active"].initial = True
        # Show the password fields right after the name/email fields.
        order = ["username", "first_name", "last_name", "email", "password1", "password2",
                 "is_active", "is_staff", "groups"]
        self.order_fields(order)


class UserEditForm(BootstrapMixin, forms.ModelForm):
    """Same as the create form without the password.

    For a superuser the 'Active' and 'Admin panel' boxes are locked, so this
    form can never switch an Administrator off.
    """

    class Meta:
        model = User
        fields = USER_FIELDS
        labels = LABELS
        widgets = {"groups": forms.CheckboxSelectMultiple}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["groups"].required = False
        if self.instance.pk and self.instance.is_superuser:
            for name in ("is_active", "is_staff"):
                self.fields[name].disabled = True
                self.fields[name].help_text = "Locked for an Administrator."


class UserSetPasswordForm(BootstrapMixin, SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_password1"].label = "New password"
        self.fields["new_password2"].label = "Confirm new password"


class GroupForm(BootstrapMixin, forms.ModelForm):
    """Group name + permissions (ticked in the View/Add/Change/Delete table).

    Only permissions of the apps shown on the page can be sent in. Permissions a
    group already has from hidden apps (set in /admin/) are kept when saving.
    """

    permissions = forms.ModelMultipleChoiceField(queryset=Permission.objects.none(), required=False)

    class Meta:
        model = Group
        fields = ("name",)
        labels = {"name": "Group name"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["permissions"].queryset = allowed_permissions()
        self.fields["name"].widget.attrs.setdefault("placeholder", "e.g. Accountant")

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        clash = Group.objects.filter(name__iexact=name).exclude(pk=self.instance.pk)
        if clash.exists():
            raise forms.ValidationError("A group with this name already exists.")
        return name

    @property
    def selected_ids(self):
        if self.is_bound:
            ids = set()
            for value in self.data.getlist("permissions"):
                try:
                    ids.add(int(value))
                except (TypeError, ValueError):
                    pass
            return ids
        if self.instance.pk:
            return set(self.instance.permissions.values_list("pk", flat=True))
        return set()

    @property
    def matrix(self):
        return build_matrix(self.selected_ids)

    def save(self, commit=True):
        group = super().save(commit=True)
        chosen = list(self.cleaned_data["permissions"])
        kept = list(group.permissions.exclude(pk__in=allowed_permissions().values("pk")))
        group.permissions.set(chosen + kept)
        return group
