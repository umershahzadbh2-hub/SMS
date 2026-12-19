from django.db import models
from django.utils import timezone

from academics.models import SchoolClass


class Student(models.Model):
    GENDER_CHOICES = [("M", "Boy"), ("F", "Girl")]
    STATUS_CHOICES = [
        ("active", "Active"),
        ("left", "Left school"),
        ("passed", "Passed out"),
    ]

    admission_no = models.CharField(max_length=20, unique=True, editable=False)
    admission_date = models.DateField(default=timezone.localdate)
    name = models.CharField(max_length=100)
    father_name = models.CharField("Father's name", max_length=100)
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES)
    date_of_birth = models.DateField(null=True, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    phone2 = models.CharField("Phone number 2", max_length=20, blank=True)
    phone3 = models.CharField("Phone number 3", max_length=20, blank=True)
    address = models.TextField(blank=True)
    photo = models.ImageField(upload_to="students/", blank=True)
    school_class = models.ForeignKey(
        SchoolClass, on_delete=models.PROTECT, related_name="students"
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="active")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.admission_no})"

    @property
    def phones(self):
        """All filled phone numbers, in order (empty ones are skipped)."""
        return [p for p in (self.phone, self.phone2, self.phone3) if p]

    @property
    def phones_text(self):
        return " / ".join(self.phones)

    def save(self, *args, **kwargs):
        if not self.admission_no:
            self.admission_no = self._next_admission_no()
        super().save(*args, **kwargs)

    def _next_admission_no(self):
        year = (self.admission_date or timezone.localdate()).year
        prefix = f"ADM-{year}-"
        last = (
            Student.objects.filter(admission_no__startswith=prefix)
            .order_by("-admission_no")
            .first()
        )
        number = int(last.admission_no.rsplit("-", 1)[1]) + 1 if last else 1
        return f"{prefix}{number:04d}"
