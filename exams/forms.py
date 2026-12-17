from django import forms

from core.forms import BootstrapMixin, DateInput

from .models import Exam


class ExamForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Exam
        fields = ["name", "school_class", "start_date", "end_date"]
        widgets = {"start_date": DateInput(), "end_date": DateInput()}
