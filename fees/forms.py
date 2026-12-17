from decimal import Decimal

from django import forms

from academics.models import SchoolClass
from core.forms import BootstrapMixin, DateInput
from students.models import Student

from .models import FeeType, Payment, Session, StudentFee


class FeeTypeForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = FeeType
        fields = ["name", "default_amount", "is_fine", "is_one_time", "is_active"]


class AssignFeeForm(BootstrapMixin, forms.Form):
    field_order = ["school_class", "session", "due_date", "student", "remarks"]

    school_class = forms.ModelChoiceField(
        queryset=SchoolClass.objects.filter(is_active=True), label="Class"
    )
    student = forms.ModelChoiceField(
        queryset=Student.objects.filter(status="active").select_related("school_class"),
        required=False,
        empty_label="Whole class (all students)",
    )
    session = forms.ModelChoiceField(
        queryset=Session.objects.all(),
        help_text="Fees are tracked per session (calendar year).",
    )
    due_date = forms.DateField(required=False, widget=DateInput())
    remarks = forms.CharField(
        required=False, max_length=200, help_text="For fines: write the reason here."
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["session"].initial = Session.get_current().pk
        self.fields["student"].label_from_instance = (
            lambda s: f"{s.name} - {s.school_class} ({s.admission_no})"
        )

    def clean(self):
        data = super().clean()
        student, school_class = data.get("student"), data.get("school_class")
        if student and school_class and student.school_class_id != school_class.pk:
            self.add_error("student", "This student is not in the selected class.")
        return data


class StudentFeeForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = StudentFee
        fields = ["amount", "due_date", "remarks"]
        widgets = {"due_date": DateInput()}

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if self.instance.pk and amount < self.instance.paid_amount:
            raise forms.ValidationError(
                "Amount cannot be less than what has already been paid."
            )
        return amount


class PaymentForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["amount", "paid_on", "remarks"]
        widgets = {"paid_on": DateInput()}

    def __init__(self, *args, fee, **kwargs):
        self.fee = fee
        super().__init__(*args, **kwargs)
        self.initial.setdefault("amount", fee.balance)

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount > self.fee.balance:
            raise forms.ValidationError(
                f"Amount is more than the balance due ({self.fee.balance})."
            )
        return amount


class SessionForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Session
        fields = ["year"]
