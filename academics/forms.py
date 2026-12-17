from django import forms

from core.forms import BootstrapMixin

from .models import SchoolClass, Subject


class SchoolClassForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = SchoolClass
        fields = ["name", "section", "is_active"]


class SubjectForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Subject
        fields = ["name", "total_marks"]
        widgets = {"name": forms.TextInput(attrs={"placeholder": "Subject name"})}

    def clean_total_marks(self):
        marks = self.cleaned_data["total_marks"]
        if marks < 1:
            raise forms.ValidationError("Total marks must be at least 1.")
        return marks
