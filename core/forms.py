from django import forms
from django.contrib.auth.forms import PasswordChangeForm
from django.core.files.uploadedfile import UploadedFile

from .models import SchoolProfile


class DateInput(forms.DateInput):
    """HTML5 date picker that also pre-fills correctly when editing."""

    input_type = "date"

    def __init__(self, **kwargs):
        kwargs.setdefault("format", "%Y-%m-%d")
        super().__init__(**kwargs)


class BootstrapMixin:
    """Adds Bootstrap 5 CSS classes to every widget of a form."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                css = "form-check-input"
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                css = "form-select"
            else:
                css = "form-control"
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} {css}".strip()


class SchoolProfileForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = SchoolProfile
        fields = ["name", "tagline", "address", "phone", "email", "principal_name", "currency", "logo"]
        labels = {
            "name": "School name",
            "phone": "School phone",
            "principal_name": "Principal's name",
            "currency": "Currency symbol",
        }
        widgets = {"address": forms.Textarea(attrs={"rows": 2})}

    def clean_logo(self):
        logo = self.cleaned_data.get("logo")
        if isinstance(logo, UploadedFile) and logo.size > 2 * 1024 * 1024:
            raise forms.ValidationError("Logo is too big. Please upload an image under 2 MB.")
        return logo


class StyledPasswordChangeForm(BootstrapMixin, PasswordChangeForm):
    """Django's change-password form with the app's look and clearer labels."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = "Current password"
        self.fields["new_password1"].label = "New password"
        self.fields["new_password2"].label = "Confirm new password"

