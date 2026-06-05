from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="UserProfile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("google_sub", models.CharField(blank=True, max_length=255, null=True, unique=True)),
                ("google_email_verified", models.BooleanField(default=False)),
                ("email", models.EmailField(blank=True, max_length=254)),
                ("name", models.CharField(blank=True, max_length=255)),
                ("avatar_url", models.URLField(blank=True)),
                ("tech_stacks", models.JSONField(blank=True, default=list)),
                ("project_experiences", models.JSONField(blank=True, default=list)),
                ("desired_roles", models.JSONField(blank=True, default=list)),
                ("desired_companies", models.JSONField(blank=True, default=list)),
                ("desired_industries", models.JSONField(blank=True, default=list)),
                ("career_level", models.CharField(blank=True, max_length=100)),
                ("preferred_process_types", models.JSONField(blank=True, default=list)),
                ("portfolio_url", models.URLField(blank=True)),
                ("github_url", models.URLField(blank=True)),
                ("resume_text", models.TextField(blank=True)),
                ("cover_letter_text", models.TextField(blank=True)),
                ("document_storage_consented", models.BooleanField(default=False)),
                ("document_storage_consented_at", models.DateTimeField(blank=True, null=True)),
                ("document_storage_consent_version", models.CharField(blank=True, max_length=100, null=True)),
                ("documents_deleted_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "user",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="profile",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
        ),
    ]
