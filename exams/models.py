from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from academics.models import SchoolClass, Subject
from students.models import Student


class Exam(models.Model):
    name = models.CharField(max_length=100, help_text="e.g. Monthly Test, Mid Term, Final")
    school_class = models.ForeignKey(
        SchoolClass, on_delete=models.CASCADE, related_name="exams", verbose_name="class"
    )
    start_date = models.DateField(default=timezone.localdate)
    end_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_date", "name"]
        unique_together = [("name", "school_class")]

    def __str__(self):
        return f"{self.name} - {self.school_class}"

    def clean(self):
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "End date cannot be before the start date."})


class Result(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="results")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="results")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="results")
    obtained_marks = models.DecimalField(
        max_digits=6, decimal_places=2, validators=[MinValueValidator(0)]
    )

    class Meta:
        unique_together = [("exam", "student", "subject")]

    def __str__(self):
        return f"{self.student.name} - {self.subject.name}: {self.obtained_marks}"
