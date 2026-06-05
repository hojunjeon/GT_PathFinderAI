from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from rest_framework import serializers

from apps.analyses.models import Analysis, AnswerDraft, InterviewQuestion, PlanTask, PreparationPlan
from apps.core.process_types import ALLOWED_PROCESS_TYPES, allowed_process_types
from apps.jobs.serializers import JobPostingSerializer
from apps.jobs.models import JobPosting


class AnalysisCreateSerializer(serializers.Serializer):
    job_posting_id = serializers.IntegerField()
    tech_stacks = serializers.ListField(child=serializers.CharField(), required=False, default=list)
    project_experiences = serializers.ListField(child=serializers.DictField(), required=False, default=list)
    resume_text = serializers.CharField(required=False, allow_blank=True, default="")
    cover_letter_text = serializers.CharField(required=False, allow_blank=True, default="")
    desired_roles = serializers.ListField(child=serializers.CharField(), required=False, default=list)
    desired_companies = serializers.ListField(child=serializers.CharField(), required=False, default=list)
    desired_industries = serializers.ListField(child=serializers.CharField(), required=False, default=list)
    career_level = serializers.CharField(required=False, allow_blank=True, default="")
    process_types = serializers.ListField(child=serializers.CharField(), required=False)
    save_documents_to_profile = serializers.BooleanField(required=False, default=False)
    document_storage_consented = serializers.BooleanField(required=False, default=False)
    writable_fields = {
        "job_posting_id",
        "tech_stacks",
        "project_experiences",
        "resume_text",
        "cover_letter_text",
        "desired_roles",
        "desired_companies",
        "desired_industries",
        "career_level",
        "process_types",
        "save_documents_to_profile",
        "document_storage_consented",
    }

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            unexpected_fields = sorted(set(data.keys()) - self.writable_fields)
            if unexpected_fields:
                raise serializers.ValidationError(
                    {field: "This field is not allowed." for field in unexpected_fields}
                )
        return super().to_internal_value(data)

    def validate_job_posting_id(self, value):
        request = self.context["request"]
        try:
            return JobPosting.objects.get(id=value, user=request.user)
        except JobPosting.DoesNotExist as exc:
            raise serializers.ValidationError("Invalid job posting.") from exc

    def validate_project_experiences(self, value):
        if len(value) > settings.MAX_PROJECT_EXPERIENCES:
            raise serializers.ValidationError(
                f"Ensure this field has no more than {settings.MAX_PROJECT_EXPERIENCES} items."
            )
        return value

    def validate_resume_text(self, value):
        if len(value) > settings.MAX_RESUME_TEXT_CHARS:
            raise serializers.ValidationError(
                f"Ensure this field has no more than {settings.MAX_RESUME_TEXT_CHARS} characters."
            )
        return value

    def validate_cover_letter_text(self, value):
        if len(value) > settings.MAX_COVER_LETTER_TEXT_CHARS:
            raise serializers.ValidationError(
                f"Ensure this field has no more than {settings.MAX_COVER_LETTER_TEXT_CHARS} characters."
            )
        return value

    def validate_process_types(self, value):
        if not value:
            raise serializers.ValidationError("At least one process type is required.")
        invalid_values = [item for item in value if item not in ALLOWED_PROCESS_TYPES]
        if invalid_values:
            raise serializers.ValidationError(
                f"Unsupported process types: {', '.join(sorted(set(invalid_values)))}."
            )
        return value

    def validate(self, attrs):
        request = self.context["request"]
        try:
            profile = request.user.profile
        except (AttributeError, ObjectDoesNotExist):
            profile = None
        submitted_resume_text = attrs.get("resume_text", "")
        submitted_cover_letter_text = attrs.get("cover_letter_text", "")
        wants_profile_save = attrs.get("save_documents_to_profile")
        document_storage_consented = attrs.get("document_storage_consented") is True
        has_submitted_originals = bool(submitted_resume_text or submitted_cover_letter_text)

        if wants_profile_save and not document_storage_consented:
            raise serializers.ValidationError(
                {
                    "document_storage_consented": (
                        "Document storage consent is required when saving documents to the profile."
                    )
                }
            )
        if document_storage_consented and not wants_profile_save:
            raise serializers.ValidationError(
                {
                    "document_storage_consented": (
                        "Document storage consent can only be granted when saving documents to the profile."
                    )
                }
            )
        if document_storage_consented and not has_submitted_originals:
            raise serializers.ValidationError(
                {
                    "document_storage_consented": (
                        "Document storage consent can only be granted while storing resume or cover letter originals."
                    )
                }
            )

        if profile is not None:
            attrs["tech_stacks"] = attrs.get("tech_stacks") or profile.tech_stacks
            attrs["project_experiences"] = attrs.get("project_experiences") or profile.project_experiences
            attrs["desired_roles"] = attrs.get("desired_roles") or profile.desired_roles
            attrs["desired_companies"] = attrs.get("desired_companies") or profile.desired_companies
            attrs["desired_industries"] = attrs.get("desired_industries") or profile.desired_industries
            attrs["career_level"] = attrs.get("career_level") or profile.career_level
            attrs["process_types"] = attrs.get("process_types") or allowed_process_types(
                profile.preferred_process_types or []
            )
            if profile.document_storage_consented:
                attrs["resume_text"] = attrs.get("resume_text") or profile.resume_text
                attrs["cover_letter_text"] = (
                    attrs.get("cover_letter_text") or profile.cover_letter_text
                )
        attrs["process_types"] = attrs.get("process_types") or ["interview"]
        attrs["job_posting"] = attrs.pop("job_posting_id")
        return attrs


class AnalysisInputSnapshotSerializer(serializers.Serializer):
    tech_stacks = serializers.ListField(read_only=True)
    project_experiences = serializers.ListField(read_only=True)
    included_resume = serializers.BooleanField(read_only=True)
    included_cover_letter = serializers.BooleanField(read_only=True)
    desired_roles = serializers.ListField(read_only=True)
    desired_companies = serializers.ListField(read_only=True)
    desired_industries = serializers.ListField(read_only=True)
    career_level = serializers.CharField(read_only=True)
    process_types = serializers.ListField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)


class RequiredSkillSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    skill_id = serializers.IntegerField(source="skill.id", read_only=True)
    name = serializers.CharField(source="skill.name", read_only=True)
    category = serializers.CharField(source="skill.category", read_only=True)
    description = serializers.CharField(source="skill.description", read_only=True)
    importance = serializers.IntegerField(read_only=True)
    evidence = serializers.CharField(read_only=True)
    confidence = serializers.FloatField(read_only=True)


class UserSkillSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    skill_id = serializers.IntegerField(source="skill.id", read_only=True)
    name = serializers.CharField(source="skill.name", read_only=True)
    category = serializers.CharField(source="skill.category", read_only=True)
    description = serializers.CharField(source="skill.description", read_only=True)
    proficiency = serializers.IntegerField(read_only=True)
    evidence = serializers.CharField(read_only=True)
    confidence = serializers.FloatField(read_only=True)


class EvidenceSourceSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    source_type = serializers.CharField(read_only=True)
    title = serializers.CharField(read_only=True)
    url = serializers.CharField(read_only=True)
    summary = serializers.CharField(read_only=True)


class SkillGapSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    skill_id = serializers.IntegerField(source="skill.id", read_only=True)
    name = serializers.CharField(source="skill.name", read_only=True)
    gap_level = serializers.IntegerField(read_only=True)
    priority = serializers.IntegerField(read_only=True)
    reason = serializers.CharField(read_only=True)
    recommendation = serializers.CharField(read_only=True)
    required_skill_id = serializers.IntegerField(source="required_skill.id", read_only=True)
    user_skill_id = serializers.IntegerField(source="user_skill.id", read_only=True, allow_null=True)
    evidence_source_ids = serializers.SerializerMethodField()

    def get_evidence_source_ids(self, obj):
        return list(obj.evidence_sources.values_list("id", flat=True))


class AnalysisListSerializer(serializers.ModelSerializer):
    analysis_id = serializers.IntegerField(source="id", read_only=True)
    job_posting_id = serializers.IntegerField(source="job_posting.id", read_only=True)

    class Meta:
        model = Analysis
        fields = [
            "analysis_id",
            "job_posting_id",
            "status",
            "generation_method",
            "summary",
            "recommendation",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

class AnalysisDetailSerializer(serializers.ModelSerializer):
    analysis_id = serializers.IntegerField(source="id", read_only=True)
    job_posting_id = serializers.IntegerField(source="job_posting.id", read_only=True)
    job_posting = JobPostingSerializer(read_only=True)
    input_snapshot = AnalysisInputSnapshotSerializer(read_only=True)
    required_skills = RequiredSkillSerializer(many=True, read_only=True)
    user_skills = UserSkillSerializer(many=True, read_only=True)
    skill_gaps = SkillGapSerializer(many=True, read_only=True)
    evidence_sources = EvidenceSourceSerializer(many=True, read_only=True)
    next_actions = serializers.SerializerMethodField()

    class Meta:
        model = Analysis
        fields = [
            "analysis_id",
            "job_posting_id",
            "job_posting",
            "status",
            "generation_method",
            "summary",
            "recommendation",
            "failure_code",
            "failure_message",
            "input_snapshot",
            "required_skills",
            "user_skills",
            "skill_gaps",
            "evidence_sources",
            "next_actions",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_next_actions(self, obj):
        if obj.status != "completed":
            return []
        return [
            {
                "type": "generate_plan",
                "method": "POST",
                "endpoint": f"/api/analyses/{obj.id}/plans/",
            },
            {
                "type": "generate_interview_prep",
                "method": "POST",
                "endpoint": f"/api/analyses/{obj.id}/interview-prep/",
            },
        ]


class PlanGenerationOptionsSerializer(serializers.Serializer):
    generate_image = serializers.BooleanField(required=False, default=False)
    writable_fields = {"generate_image"}

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            unexpected_fields = sorted(set(data.keys()) - self.writable_fields)
            if unexpected_fields:
                raise serializers.ValidationError(
                    {field: "This field is not allowed." for field in unexpected_fields}
                )
        return super().to_internal_value(data)


class EmptyRequestSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if hasattr(data, "keys") and data:
            raise serializers.ValidationError(
                {field: "This field is not allowed." for field in sorted(data.keys())}
            )
        return super().to_internal_value(data)


class PlanTaskSerializer(serializers.ModelSerializer):
    related_gap_id = serializers.IntegerField(source="related_gap.id", read_only=True)
    related_gap_key = serializers.CharField(source="related_gap.ai_gap_key", read_only=True)

    class Meta:
        model = PlanTask
        fields = [
            "id",
            "week_no",
            "day_no",
            "title",
            "description",
            "related_gap_id",
            "related_gap_key",
            "created_at",
        ]
        read_only_fields = fields


class PreparationPlanSerializer(serializers.ModelSerializer):
    plan_id = serializers.IntegerField(source="id", read_only=True)
    analysis_id = serializers.IntegerField(source="analysis.id", read_only=True)
    image_url = serializers.SerializerMethodField()
    tasks = PlanTaskSerializer(many=True, read_only=True)

    class Meta:
        model = PreparationPlan
        fields = [
            "plan_id",
            "analysis_id",
            "title",
            "summary",
            "image_url",
            "generation_method",
            "image_generation_requested",
            "image_generation_enabled",
            "image_generation_status",
            "tasks",
            "created_at",
        ]
        read_only_fields = fields

    def get_image_url(self, obj):
        return obj.image_url or None


class InterviewQuestionSerializer(serializers.ModelSerializer):
    question_id = serializers.IntegerField(source="id", read_only=True)
    question_key = serializers.CharField(source="ai_question_key", read_only=True)
    related_skill_id = serializers.IntegerField(source="related_skill.id", read_only=True, allow_null=True)
    related_skill_name = serializers.CharField(source="related_skill.name", read_only=True, allow_null=True)
    related_gap_id = serializers.IntegerField(source="related_gap.id", read_only=True, allow_null=True)
    related_gap_key = serializers.CharField(source="related_gap.ai_gap_key", read_only=True, allow_null=True)
    evidence_source_ids = serializers.SerializerMethodField()
    evidence_source_keys = serializers.SerializerMethodField()

    class Meta:
        model = InterviewQuestion
        fields = [
            "question_id",
            "question_key",
            "question",
            "intent",
            "related_skill_id",
            "related_skill_name",
            "related_gap_id",
            "related_gap_key",
            "evaluation_reason",
            "confidence",
            "evidence_source_ids",
            "evidence_source_keys",
            "created_at",
        ]
        read_only_fields = fields

    def get_evidence_source_ids(self, obj):
        return list(obj.evidence_sources.values_list("id", flat=True))

    def get_evidence_source_keys(self, obj):
        return list(obj.evidence_sources.values_list("ai_evidence_key", flat=True))


class AnswerDraftSerializer(serializers.ModelSerializer):
    answer_draft_id = serializers.IntegerField(source="id", read_only=True)
    question_id = serializers.IntegerField(source="question.id", read_only=True)
    question_key = serializers.CharField(source="question.ai_question_key", read_only=True)
    related_gap_id = serializers.IntegerField(source="related_gap.id", read_only=True, allow_null=True)
    related_gap_key = serializers.CharField(source="related_gap.ai_gap_key", read_only=True, allow_null=True)
    evidence_source_ids = serializers.SerializerMethodField()
    evidence_source_keys = serializers.SerializerMethodField()

    class Meta:
        model = AnswerDraft
        fields = [
            "answer_draft_id",
            "question_id",
            "question_key",
            "draft",
            "source_project",
            "highlight_skill",
            "evaluation_reason",
            "confidence",
            "related_gap_id",
            "related_gap_key",
            "evidence_source_ids",
            "evidence_source_keys",
            "created_at",
        ]
        read_only_fields = fields

    def get_evidence_source_ids(self, obj):
        return list(obj.evidence_sources.values_list("id", flat=True))

    def get_evidence_source_keys(self, obj):
        return list(obj.evidence_sources.values_list("ai_evidence_key", flat=True))


class InterviewPrepSerializer(serializers.Serializer):
    analysis_id = serializers.IntegerField(source="id", read_only=True)
    questions = InterviewQuestionSerializer(source="interview_questions", many=True, read_only=True)
    answer_drafts = AnswerDraftSerializer(many=True, read_only=True)
