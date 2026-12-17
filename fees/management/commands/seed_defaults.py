from decimal import Decimal

from django.core.management.base import BaseCommand

from fees.models import FeeType, Session

# (name, is_fine, is_one_time)
DEFAULT_FEE_TYPES = [
    ("Admission Fee", False, True),
    ("Annual Fund", False, False),
    ("Paper Fund", False, False),
    ("Board Registration Fee", False, True),
    ("Board Exams Fee", False, False),
    ("Fine", True, False),
]


class Command(BaseCommand):
    help = "Create the default fee types and the current session (safe to run more than once)."

    def handle(self, *args, **options):
        created = 0
        for name, is_fine, is_one_time in DEFAULT_FEE_TYPES:
            fee_type, was_created = FeeType.objects.get_or_create(
                name=name,
                defaults={
                    "default_amount": Decimal("0"),
                    "is_fine": is_fine,
                    "is_one_time": is_one_time,
                },
            )
            created += was_created
            if is_one_time and not fee_type.is_one_time:
                fee_type.is_one_time = True
                fee_type.save(update_fields=["is_one_time"])
        session = Session.get_current()  # also moves old fees into their year's session
        self.stdout.write(
            self.style.SUCCESS(f"Fee types ready ({created} new). Current session: {session}.")
        )
