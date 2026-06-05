from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


ANALYSIS_STATUS_CHOICES = [
    ("pending", "pending"),
    ("completed", "completed"),
    ("failed", "failed"),
]

GENERATION_METHOD_CHOICES = [
    ("", ""),
    ("ai", "ai"),
]

IMAGE_GENERATION_STATUS_CHOICES = [
    ("not_requested", "not_requested"),
    ("disabled", "disabled"),
    ("completed", "completed"),
    ("failed", "failed"),
]


def normalize_skill_name(value):
    return " ".join(value.strip().split()).casefold()


class Analysis(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="analyses",
    )
    job_posting = models.ForeignKey(
        "jobs.JobPosting",
        on_delete=models.CASCADE,
        related_name="analyses",
    )
    status = models.CharField(max_length=20, choices=ANALYSIS_STATUS_CHOICES, default="pending")
    generation_method = models.CharField(
        max_length=20,
        choices=GENERATION_METHOD_CHOICES,
        blank=True,
        default="",
    )
    summary = models.TextField(blank=True)
    recommendation = models.TextField(blank=True)
    failure_code = models.CharField(max_length=100, blank=True)
    failure_message = models.TextField(blank=True)
    input_fingerprint = models.CharField(max_length=64, blank=True, null=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "input_fingerprint"],
                condition=Q(input_fingerprint__isnull=False),
                name="unique_analysis_input_fingerprint_per_user",
            )
        ]

    def __str__(self):
        return f"Analysis(id={self.id}, user_id={self.user_id}, status={self.status})"


class AnalysisInputSnapshot(models.Model):
    analysis = models.OneToOneField(
        Analysis,
        on_delete=models.CASCADE,
        related_name="input_snapshot",
    )
    tech_stacks = models.JSONField(default=list, blank=True)
    project_experiences = models.JSONField(default=list, blank=True)
    included_resume = models.BooleanField(default=False)
    included_cover_letter = models.BooleanField(default=False)
    desired_roles = models.JSONField(default=list, blank=True)
    desired_companies = models.JSONField(default=list, blank=True)
    desired_industries = models.JSONField(default=list, blank=True)
    career_level = models.CharField(max_length=100, blank=True)
    process_types = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        super().clean()
        if len(self.project_experiences) > settings.MAX_PROJECT_EXPERIENCES:
            raise ValidationError(
                {
                    "project_experiences": (
                        "Ensure this field has no more than "
                        f"{settings.MAX_PROJECT_EXPERIENCES} items."
                    )
                }
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class Skill(models.Model):
    name = models.CharField(max_length=80)
    normalized_name = models.CharField(max_length=80, unique=True)
    category = models.CharField(max_length=50, blank=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]

    def clean(self):
        super().clean()
        self.name = " ".join(self.name.strip().split())
        if not self.name:
            raise ValidationError({"name": "This field cannot be blank."})
        self.normalized_name = normalize_skill_name(self.name)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class RequiredSkill(models.Model):
    analysis = models.ForeignKey(
        Analysis,
        on_delete=models.CASCADE,
        related_name="required_skills",
    )
    skill = models.ForeignKey(
        Skill,
        on_delete=models.CASCADE,
        related_name="required_skill_analyses",
    )
    ai_skill_key = models.CharField(max_length=50)
    importance = models.PositiveSmallIntegerField()
    evidence = models.TextField()
    confidence = models.FloatField()

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["analysis", "ai_skill_key"],
                name="unique_required_skill_key_per_analysis",
            )
        ]


class UserSkill(models.Model):
    analysis = models.ForeignKey(
        Analysis,
        on_delete=models.CASCADE,
        related_name="user_skills",
    )
    skill = models.ForeignKey(
        Skill,
        on_delete=models.CASCADE,
        related_name="user_skill_analyses",
    )
    ai_skill_key = models.CharField(max_length=50)
    proficiency = models.PositiveSmallIntegerField()
    evidence = models.TextField()
    confidence = models.FloatField()

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["analysis", "ai_skill_key"],
                name="unique_user_skill_key_per_analysis",
            )
        ]


class EvidenceSource(models.Model):
    analysis = models.ForeignKey(
        Analysis,
        on_delete=models.CASCADE,
        related_name="evidence_sources",
    )
    ai_evidence_key = models.CharField(max_length=50)
    source_type = models.CharField(max_length=50)
    title = models.CharField(max_length=255)
    url = models.URLField(blank=True)
    summary = models.TextField()

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["analysis", "ai_evidence_key"],
                name="unique_evidence_key_per_analysis",
            )
        ]


class SkillGap(models.Model):
    analysis = models.ForeignKey(
        Analysis,
        on_delete=models.CASCADE,
        related_name="skill_gaps",
    )
    ai_gap_key = models.CharField(max_length=50)
    skill = models.ForeignKey(
        Skill,
        on_delete=models.CASCADE,
        related_name="skill_gap_analyses",
    )
    required_skill = models.ForeignKey(
        RequiredSkill,
        on_delete=models.CASCADE,
        related_name="skill_gaps",
    )
    user_skill = models.ForeignKey(
        UserSkill,
        on_delete=models.SET_NULL,
        related_name="skill_gaps",
        blank=True,
        null=True,
    )
    gap_level = models.PositiveSmallIntegerField()
    priority = models.PositiveIntegerField()
    reason = models.TextField()
    recommendation = models.TextField()
    evidence_sources = models.ManyToManyField(
        EvidenceSource,
        related_name="skill_gaps",
        blank=True,
    )

    class Meta:
        ordering = ["priority", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["analysis", "ai_gap_key"],
                name="unique_gap_key_per_analysis",
            )
        ]


class PreparationPlan(models.Model):
    analysis = models.ForeignKey(
        Analysis,
        on_delete=models.CASCADE,
        related_name="preparation_plans",
    )
    title = models.CharField(max_length=255)
    summary = models.TextField(blank=True)
    image_url = models.TextField(blank=True)
    generation_method = models.CharField(max_length=20, default="ai")
    image_generation_requested = models.BooleanField(default=False)
    image_generation_enabled = models.BooleanField(default=False)
    image_generation_status = models.CharField(
        max_length=20,
        choices=IMAGE_GENERATION_STATUS_CHOICES,
        default="not_requested",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["analysis"],
                name="unique_preparation_plan_per_analysis",
            )
        ]


class PlanTask(models.Model):
    plan = models.ForeignKey(
        PreparationPlan,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    week_no = models.PositiveSmallIntegerField()
    day_no = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=255)
    description = models.TextField()
    related_gap = models.ForeignKey(
        SkillGap,
        on_delete=models.CASCADE,
        related_name="plan_tasks",
    )
    created_at = models.DateTimeField(auto_now_add=True)


class InterviewQuestion(models.Model):
    analysis = models.ForeignKey(
        Analysis,
        on_delete=models.CASCADE,
        related_name="interview_questions",
    )
    ai_question_key = models.CharField(max_length=50)
    question = models.TextField()
    intent = models.TextField()
    related_skill = models.ForeignKey(
        Skill,
        on_delete=models.SET_NULL,
        related_name="interview_questions",
        blank=True,
        null=True,
    )
    related_gap = models.ForeignKey(
        SkillGap,
        on_delete=models.SET_NULL,
        related_name="interview_questions",
        blank=True,
        null=True,
    )
    evaluation_reason = models.TextField()
    confidence = models.FloatField()
    evidence_sources = models.ManyToManyField(
        EvidenceSource,
        related_name="interview_questions",
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["analysis", "ai_question_key"],
                name="unique_question_key_per_analysis",
            )
        ]


class AnswerDraft(models.Model):
    analysis = models.ForeignKey(
        Analysis,
        on_delete=models.CASCADE,
        related_name="answer_drafts",
    )
    question = models.ForeignKey(
        InterviewQuestion,
        on_delete=models.CASCADE,
        related_name="answer_drafts",
    )
    draft = models.TextField()
    source_project = models.CharField(max_length=255, blank=True)
    highlight_skill = models.CharField(max_length=255, blank=True)
    evaluation_reason = models.TextField()
    confidence = models.FloatField()
    related_gap = models.ForeignKey(
        SkillGap,
        on_delete=models.SET_NULL,
        related_name="answer_drafts",
        blank=True,
        null=True,
    )
    evidence_sources = models.ManyToManyField(
        EvidenceSource,
        related_name="answer_drafts",
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["question"],
                name="unique_answer_draft_per_question",
            )
        ]
