from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="userprofile",
            name="google_sub",
        ),
        migrations.RemoveField(
            model_name="userprofile",
            name="google_email_verified",
        ),
    ]
