from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class JobPosting(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="job_postings",
    )
    raw_text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        preview = " ".join((self.raw_text or "").split())[:40]
        return f"JobPosting(user_id={self.user_id}, raw_text={preview!r})"

    def clean(self):
        super().clean()
        if self.raw_text and len(self.raw_text) > settings.MAX_JOB_TEXT_CHARS:
            raise ValidationError(
                {
                    "raw_text": (
                        f"Ensure this field has no more than {settings.MAX_JOB_TEXT_CHARS} characters."
                    )
                }
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)
