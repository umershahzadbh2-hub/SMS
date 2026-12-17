from django.db import migrations, models


def seed_counters(apps, schema_editor):
    """Start each year's counter at the highest receipt number already used."""
    Payment = apps.get_model("fees", "Payment")
    ReceiptCounter = apps.get_model("fees", "ReceiptCounter")
    highest = {}
    for no in Payment.objects.values_list("receipt_no", flat=True):
        try:
            _, year, number = no.split("-")
            year, number = int(year), int(number)
        except (ValueError, AttributeError):
            continue
        highest[year] = max(highest.get(year, 0), number)
    for year, number in highest.items():
        ReceiptCounter.objects.update_or_create(year=year, defaults={"last_number": number})


class Migration(migrations.Migration):

    dependencies = [
        ("fees", "0003_receipt_no_not_unique"),
    ]

    operations = [
        migrations.CreateModel(
            name="ReceiptCounter",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("year", models.PositiveSmallIntegerField(unique=True)),
                ("last_number", models.PositiveIntegerField(default=0)),
            ],
        ),
        migrations.RunPython(seed_counters, migrations.RunPython.noop),
    ]
