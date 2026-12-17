from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models import DecimalField, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from students.models import Student

MONEY = {"max_digits": 10, "decimal_places": 2}


class Session(models.Model):
    """A school session. Sessions are calendar years (2026, 2027, ...)."""

    year = models.PositiveSmallIntegerField(
        unique=True,
        validators=[MinValueValidator(2000), MaxValueValidator(2100)],
        help_text="Calendar year, e.g. 2027",
    )
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ["-year"]

    def __str__(self):
        return str(self.year)

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_current:
            Session.objects.exclude(pk=self.pk).filter(is_current=True).update(is_current=False)

    @classmethod
    def backfill(cls):
        """Put fees that have no session into the session of their creation year."""
        orphans = StudentFee.objects.filter(session__isnull=True)
        if not orphans.exists():
            return
        years = list(orphans.order_by().values_list("created_at__year", flat=True).distinct())
        for year in years:
            session, _ = cls.objects.get_or_create(year=year)
            StudentFee.objects.filter(session__isnull=True, created_at__year=year).update(
                session=session
            )

    @classmethod
    def get_current(cls):
        """The current session; created automatically (this calendar year) if none is set."""
        cls.backfill()
        session = cls.objects.filter(is_current=True).first()
        if session:
            return session
        session, _ = cls.objects.get_or_create(year=timezone.localdate().year)
        session.is_current = True
        session.save()
        return session


class FeeType(models.Model):
    name = models.CharField(max_length=80, unique=True)
    default_amount = models.DecimalField(default=0, validators=[MinValueValidator(0)], **MONEY)
    is_fine = models.BooleanField(
        default=False,
        help_text="Fines can be assigned to a student more than once.",
    )
    is_one_time = models.BooleanField(
        default=False,
        help_text="Charged once in a student's whole school life (e.g. Admission Fee). "
        "Other fees can be assigned again in every session.",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class StudentFeeQuerySet(models.QuerySet):
    def with_paid(self):
        """Adds `paid` = total received against each fee."""
        return self.annotate(
            paid=Coalesce(
                Sum("payments__amount"),
                Value(Decimal("0.00")),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            )
        )


class StudentFee(models.Model):
    """A fee charged to one student (admission fee, fine, ...)."""

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="fees")
    fee_type = models.ForeignKey(FeeType, on_delete=models.PROTECT, related_name="student_fees")
    session = models.ForeignKey(
        Session, null=True, blank=True, on_delete=models.PROTECT, related_name="fees"
    )
    amount = models.DecimalField(validators=[MinValueValidator(Decimal("0.01"))], **MONEY)
    due_date = models.DateField(null=True, blank=True)
    remarks = models.CharField(
        max_length=200, blank=True, help_text="For fines: write the reason here."
    )
    created_at = models.DateTimeField(auto_now_add=True)

    objects = StudentFeeQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.fee_type} - {self.student.name}"

    @property
    def paid_amount(self):
        if hasattr(self, "paid"):
            return self.paid
        return self.payments.aggregate(t=Sum("amount"))["t"] or Decimal("0")

    @property
    def balance(self):
        return self.amount - self.paid_amount

    @property
    def status(self):
        if self.balance <= 0:
            return "paid"
        return "partial" if self.paid_amount > 0 else "pending"


class Payment(models.Model):
    # PROTECT: a fee (or student) that has money received against it cannot be deleted.
    student_fee = models.ForeignKey(StudentFee, on_delete=models.PROTECT, related_name="payments")
    receipt_no = models.CharField(max_length=20, db_index=True, editable=False)
    amount = models.DecimalField(validators=[MinValueValidator(Decimal("0.01"))], **MONEY)
    paid_on = models.DateField(default=timezone.localdate)
    remarks = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-paid_on", "-id"]

    def __str__(self):
        return f"{self.receipt_no} - {self.amount}"

    def save(self, *args, **kwargs):
        if not self.receipt_no:
            self.receipt_no = self._next_receipt_no()
        super().save(*args, **kwargs)

    def _next_receipt_no(self):
        """Give out the next receipt number for the year.

        The number comes from ReceiptCounter, which only ever goes up, so a
        number is never handed out twice, even if a payment is deleted.
        """
        year = (self.paid_on or timezone.localdate()).year
        with transaction.atomic():
            counter, _ = ReceiptCounter.objects.select_for_update().get_or_create(year=year)
            counter.last_number += 1
            counter.save(update_fields=["last_number"])
        return f"RC-{year}-{counter.last_number:05d}"


class ReceiptCounter(models.Model):
    """Last receipt number used in each year. Never goes down."""

    year = models.PositiveSmallIntegerField(unique=True)
    last_number = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.year}: {self.last_number}"
