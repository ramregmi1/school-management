from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("academics", "0002_coordinator")]

    operations = [
        migrations.AddField(
            model_name="program",
            name="archived",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="program",
            name="code",
            field=models.CharField(blank=True, max_length=32, null=True),
        ),
        migrations.AddConstraint(
            model_name="program",
            constraint=models.UniqueConstraint(
                fields=("campus", "code"), name="campus_program_code"
            ),
        ),
        migrations.AddConstraint(
            model_name="program",
            constraint=models.CheckConstraint(
                condition=models.Q(archived=False) | models.Q(active=False),
                name="archived_program_inactive",
            ),
        ),
    ]
