from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("jobs", "0001_initial"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="jobposting",
            name="company_name",
        ),
        migrations.RemoveField(
            model_name="jobposting",
            name="job_title",
        ),
        migrations.RemoveField(
            model_name="jobposting",
            name="source_url",
        ),
    ]
