from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("fees", "0002_session_feetype_is_one_time_studentfee_session"),
    ]

    operations = [
        migrations.AlterField(
            model_name="payment",
            name="receipt_no",
            field=models.CharField(db_index=True, editable=False, max_length=20),
        ),
    ]
