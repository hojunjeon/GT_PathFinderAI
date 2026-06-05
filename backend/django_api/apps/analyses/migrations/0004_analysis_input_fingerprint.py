from django.conf import settings
from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("analyses", "0003_remove_snapshot_original_text"),
    ]

    operations = [
        migrations.AddField(
            model_name="analysis",
            name="input_fingerprint",
            field=models.CharField(blank=True, db_index=True, max_length=64, null=True),
        ),
        migrations.AddConstraint(
            model_name="analysis",
            constraint=models.UniqueConstraint(
                condition=Q(input_fingerprint__isnull=False),
                fields=("user", "input_fingerprint"),
                name="unique_analysis_input_fingerprint_per_user",
            ),
        ),
    ]
