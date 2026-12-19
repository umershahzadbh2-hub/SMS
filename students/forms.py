from django import forms
from django.db.models import Q

from academics.models import SchoolClass
from core.forms import BootstrapMixin, DateInput

from .models import Student


class StudentForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Student
        fields = [
            "admission_date",
            "name",
            "father_name",
            "gender",
            "date_of_birth",
            "phone",
            "phone2",
            "phone3",
            "school_class",
            "status",
            "address",
            "photo",
        ]
        labels = {
            "phone": "Parent's phone number",
            "phone2": "Phone number 2 (optional)",
            "phone3": "Phone number 3 (optional)",
        }
        widgets = {
            "phone": forms.TextInput(attrs={"placeholder": "Parent's phone number", "inputmode": "tel"}),
            "phone2": forms.TextInput(attrs={"placeholder": "e.g. mother or relative", "inputmode": "tel"}),
            "phone3": forms.TextInput(attrs={"placeholder": "e.g. WhatsApp or emergency", "inputmode": "tel"}),
            "admission_date": DateInput(),
            "date_of_birth": DateInput(),
            "address": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        condition = Q(is_active=True)
        if self.instance.pk:
            condition |= Q(pk=self.instance.school_class_id)
        self.fields["school_class"].queryset = SchoolClass.objects.filter(condition)
        self.fields["gender"].choices = [("", "Select gender")] + Student.GENDER_CHOICES

    @staticmethod
    def _clean_number(value):
        phone = (value or "").strip()
        allowed = set("0123456789+- ")
        if phone and not set(phone) <= allowed:
            raise forms.ValidationError("Enter a valid phone number.")
        return phone

    def clean_phone(self):
        return self._clean_number(self.cleaned_data["phone"])

    def clean_phone2(self):
        return self._clean_number(self.cleaned_data["phone2"])

    def clean_phone3(self):
        return self._clean_number(self.cleaned_data["phone3"])
