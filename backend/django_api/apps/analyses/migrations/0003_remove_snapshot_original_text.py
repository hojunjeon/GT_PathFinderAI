from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("analyses", "0002_alter_answerdraft_options_and_more"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="analysisinputsnapshot",
            name="resume_text",
        ),
        migrations.RemoveField(
            model_name="analysisinputsnapshot",
            name="cover_letter_text",
        ),
    ]
