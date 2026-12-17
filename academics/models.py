from django.db import models
from django.db.models import Count, Q


class SchoolClassQuerySet(models.QuerySet):
    def with_counts(self):
        """Adds `total`, `boys` and `girls` (active students only)."""
        active = Q(students__status="active")
        return self.annotate(
            total=Count("students", filter=active),
            boys=Count("students", filter=active & Q(students__gender="M")),
            girls=Count("students", filter=active & Q(students__gender="F")),
        )


class SchoolClass(models.Model):
    name = models.CharField(max_length=50, help_text="e.g. Class 1, Nursery, Class 9")
    section = models.CharField(max_length=10, blank=True, help_text="e.g. A, B (optional)")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = SchoolClassQuerySet.as_manager()

    class Meta:
        ordering = ["name", "section"]
        unique_together = [("name", "section")]
        verbose_name = "class"
        verbose_name_plural = "classes"

    def __str__(self):
        return f"{self.name} ({self.section})" if self.section else self.name


class Subject(models.Model):
    school_class = models.ForeignKey(
        SchoolClass, on_delete=models.CASCADE, related_name="subjects"
    )
    name = models.CharField(max_length=80)
    total_marks = models.PositiveIntegerField(default=100)

    class Meta:
        ordering = ["name"]
        unique_together = [("school_class", "name")]

    def __str__(self):
        return f"{self.name} - {self.school_class}"
