from django.conf import settings
from django.db import models


class UserProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    email = models.EmailField(blank=True)
    name = models.CharField(max_length=255, blank=True)
    avatar_url = models.URLField(blank=True)
    tech_stacks = models.JSONField(default=list, blank=True)
    project_experiences = models.JSONField(default=list, blank=True)
    desired_roles = models.JSONField(default=list, blank=True)
    desired_companies = models.JSONField(default=list, blank=True)
    desired_industries = models.JSONField(default=list, blank=True)
    career_level = models.CharField(max_length=100, blank=True)
    preferred_process_types = models.JSONField(default=list, blank=True)
    portfolio_url = models.URLField(blank=True)
    github_url = models.URLField(blank=True)
    resume_text = models.TextField(blank=True)
    cover_letter_text = models.TextField(blank=True)
    document_storage_consented = models.BooleanField(default=False)
    document_storage_consented_at = models.DateTimeField(blank=True, null=True)
    document_storage_consent_version = models.CharField(max_length=100, blank=True, null=True)
    documents_deleted_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"UserProfile(user_id={self.user_id})"
