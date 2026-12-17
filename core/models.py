from django.conf import settings
from django.db import models


class SchoolProfile(models.Model):
    """Single row holding the school's own details (name, address, logo, ...)."""

    name = models.CharField(max_length=120)
    tagline = models.CharField(max_length=150, blank=True, help_text="Short line shown on the login page.")
    address = models.CharField(max_length=255, blank=True)
    phone = models.CharField(max_length=40, blank=True)
    email = models.EmailField(blank=True)
    principal_name = models.CharField(max_length=100, blank=True)
    currency = models.CharField(max_length=10, default="Rs", help_text="Shown before amounts, e.g. Rs")
    logo = models.ImageField(upload_to="school/", blank=True, help_text="Square image works best (PNG/JPG, max 2 MB).")

    class Meta:
        verbose_name = "school profile"
        verbose_name_plural = "school profile"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.pk = 1  # there is only ever one profile
        super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls):
        """The profile, created from the old settings values the first time."""
        profile = cls.objects.first()
        if profile is None:
            profile = cls.objects.create(
                name=settings.SCHOOL_NAME,
                address=settings.SCHOOL_ADDRESS,
                currency=settings.CURRENCY,
            )
        return profile
