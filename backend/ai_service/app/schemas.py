from __future__ import annotations

from typing import Any, Generic, Literal, TypeVar

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    ValidationInfo,
    field_validator,
    model_validator,
)


OperationType = Literal["core_analysis", "plan_bundle", "interview_bundle", "image_bundle"]
EnvelopeStatus = Literal["succeeded", "failed"]
GenerationMethod = Literal["ai"]
ImageStatus = Literal[
    "not_requested",
    "disabled_server",
    "disabled_request",
    "succeeded",
    "failed",
]


def _ensure_stable_key(value: str, prefix: str) -> str:
    key = value.strip()
    if not key:
        raise ValueError("stable key is required")
    if not key.startswith(f"{prefix}_"):
        raise ValueError(f"stable key must start with '{prefix}_'")
    return key


def _ensure_confidence_bounds(value: float) -> float:
    if not 0.0 <= value <= 1.0:
        raise ValueError("confidence must be between 0.0 and 1.0")
    return value


def _contains_hangul(value: str) -> str:
    text = value.strip()
    if not text:
        raise ValueError("value is required")
    if not any("\uac00" <= char <= "\ud7a3" for char in text):
        raise ValueError("Korean text is required")
    return text


def _contains_star_structure(value: str) -> str:
    text = value.strip()
    markers = ("상황", "과제", "행동", "결과")
    if not text:
        raise ValueError("draft is required")
    if "STAR" in text:
        return text
    if not all(marker in text for marker in markers):
        raise ValueError("draft must follow STAR structure")
    return text


class UsageStats(BaseModel):
    model_config = ConfigDict(extra="ignore")

    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class AIError(BaseModel):
    model_config = ConfigDict(extra="ignore")

    code: str
    message: str
    retryable: bool = False


T = TypeVar("T")


class AIEnvelope(BaseModel, Generic[T]):
    model_config = ConfigDict(extra="ignore")

    operation: OperationType
    status: EnvelopeStatus
    attempt: int = Field(default=1, ge=0, le=2)
    model: str
    data: T | None = None
    error: AIError | None = None
    usage: UsageStats = Field(default_factory=UsageStats)
    timing_ms: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_consistency(self) -> "AIEnvelope[T]":
        if self.status == "succeeded":
            if self.data is None:
                raise ValueError("succeeded envelope requires data")
            if self.error is not None:
                raise ValueError("succeeded envelope cannot include error")
        else:
            if self.error is None:
                raise ValueError("failed envelope requires error")
            if self.data is not None:
                raise ValueError("failed envelope cannot include data")
        return self


class ProjectExperienceInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    project_name: str | None = None
    summary: str | None = None
    role: str | None = None
    outcomes: list[str] = Field(default_factory=list)
    tech_stacks: list[str] = Field(default_factory=list)


class JobPostingInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    raw_text: str


class ApplicantInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    tech_stacks: list[str] = Field(default_factory=list)
    project_experiences: list[ProjectExperienceInput] = Field(default_factory=list)
    resume_text: str | None = None
    cover_letter_text: str | None = None
    desired_roles: list[str] = Field(default_factory=list)
    desired_industries: list[str] = Field(default_factory=list)
    career_level: str | None = None
    process_types: list[str] = Field(default_factory=list)


class CoreAnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    job_posting: JobPostingInput
    applicant: ApplicantInput
    language: str = "ko"


class RequiredSkill(BaseModel):
    model_config = ConfigDict(extra="ignore")

    skill_key: str
    skill_name: str
    category: str
    description: str
    importance: int = Field(ge=1, le=5)
    evidence: str
    confidence: float

    @field_validator("skill_key")
    @classmethod
    def validate_skill_key(cls, value: str) -> str:
        return _ensure_stable_key(value, "req")

    @field_validator("skill_name")
    @classmethod
    def validate_skill_name(cls, value: str) -> str:
        text = value.strip()
        if not text or "\n" in text or len(text) > 80:
            raise ValueError("skill_name must be concise")
        return text

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, value: float) -> float:
        return _ensure_confidence_bounds(value)


class UserSkill(BaseModel):
    model_config = ConfigDict(extra="ignore")

    skill_key: str
    skill_name: str
    category: str
    description: str
    proficiency: int = Field(ge=1, le=5)
    evidence: str
    confidence: float

    @field_validator("skill_key")
    @classmethod
    def validate_skill_key(cls, value: str) -> str:
        return _ensure_stable_key(value, "usr")

    @field_validator("skill_name")
    @classmethod
    def validate_skill_name(cls, value: str) -> str:
        text = value.strip()
        if not text or "\n" in text or len(text) > 80:
            raise ValueError("skill_name must be concise")
        return text

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, value: float) -> float:
        return _ensure_confidence_bounds(value)


class EvidenceSource(BaseModel):
    model_config = ConfigDict(extra="ignore")

    evidence_key: str
    source_type: str
    title: str
    url: HttpUrl | None = None
    summary: str

    @field_validator("evidence_key")
    @classmethod
    def validate_evidence_key(cls, value: str) -> str:
        return _ensure_stable_key(value, "ev")


class SkillGap(BaseModel):
    model_config = ConfigDict(extra="ignore")

    gap_key: str
    skill_name: str
    gap_level: int = Field(ge=1, le=5)
    priority: int = Field(ge=1)
    reason: str
    recommendation: str
    required_skill_key: str
    user_skill_key: str | None = None
    evidence_source_keys: list[str] = Field(default_factory=list)

    @field_validator("gap_key")
    @classmethod
    def validate_gap_key(cls, value: str) -> str:
        return _ensure_stable_key(value, "gap")

    @field_validator("required_skill_key")
    @classmethod
    def validate_required_skill_key(cls, value: str) -> str:
        return _ensure_stable_key(value, "req")

    @field_validator("user_skill_key")
    @classmethod
    def validate_user_skill_key(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _ensure_stable_key(value, "usr")

    @field_validator("evidence_source_keys")
    @classmethod
    def validate_evidence_source_keys(
        cls,
        value: list[str],
        info: ValidationInfo,
    ) -> list[str]:
        normalized = [_ensure_stable_key(item, "ev") for item in value]
        allowed = (info.context or {}).get("allowed_evidence_keys")
        if allowed:
            invalid = [item for item in normalized if item not in allowed]
            if invalid:
                raise ValueError(f"unknown evidence_source_keys: {invalid}")
        return normalized


class CoreAnalysisData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    generation_method: GenerationMethod
    summary: str
    recommendation: str
    required_skills: list[RequiredSkill]
    user_skills: list[UserSkill]
    skill_gaps: list[SkillGap]
    evidence_sources: list[EvidenceSource]
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_references(self) -> "CoreAnalysisData":
        required_keys = {skill.skill_key for skill in self.required_skills}
        user_keys = {skill.skill_key for skill in self.user_skills}
        evidence_keys = {source.evidence_key for source in self.evidence_sources}
        for gap in self.skill_gaps:
            if gap.required_skill_key not in required_keys:
                raise ValueError(f"unknown required_skill_key: {gap.required_skill_key}")
            if gap.user_skill_key and gap.user_skill_key not in user_keys:
                raise ValueError(f"unknown user_skill_key: {gap.user_skill_key}")
            invalid_evidence = [
                key for key in gap.evidence_source_keys if key not in evidence_keys
            ]
            if invalid_evidence:
                raise ValueError(f"unknown evidence_source_keys: {invalid_evidence}")
        return self


class PlanWeek(BaseModel):
    model_config = ConfigDict(extra="ignore")

    week_no: int = Field(ge=1, le=4)
    goal: str
    focus_gap_keys: list[str] = Field(default_factory=list)

    @field_validator("focus_gap_keys")
    @classmethod
    def validate_focus_gap_keys(
        cls,
        value: list[str],
        info: ValidationInfo,
    ) -> list[str]:
        normalized = [_ensure_stable_key(item, "gap") for item in value]
        allowed = (info.context or {}).get("allowed_gap_keys")
        if allowed:
            invalid = [item for item in normalized if item not in allowed]
            if invalid:
                raise ValueError(f"unknown focus_gap_keys: {invalid}")
        return normalized


class PlanTask(BaseModel):
    model_config = ConfigDict(extra="ignore")

    week_no: int = Field(ge=1, le=4)
    day_no: int = Field(ge=1)
    title: str
    description: str
    related_gap_key: str

    @field_validator("related_gap_key")
    @classmethod
    def validate_related_gap_key(cls, value: str, info: ValidationInfo) -> str:
        normalized = _ensure_stable_key(value, "gap")
        allowed = (info.context or {}).get("allowed_gap_keys")
        if allowed and normalized not in allowed:
            raise ValueError(f"unknown related_gap_key: {normalized}")
        return normalized


class PlanImageMetadata(BaseModel):
    model_config = ConfigDict(extra="ignore")

    requested: bool = False
    enabled: bool = False
    status: ImageStatus = "not_requested"
    prompt: str = ""
    url: str | None = None
    error_code: str | None = None


class PlanBundleData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    generation_method: GenerationMethod
    weeks: list[PlanWeek]
    tasks: list[PlanTask]
    image: PlanImageMetadata = Field(default_factory=PlanImageMetadata)
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_plan_shape(self) -> "PlanBundleData":
        week_numbers = [week.week_no for week in self.weeks]
        if len(self.weeks) != 4 or sorted(week_numbers) != [1, 2, 3, 4]:
            raise ValueError("weeks must include exactly week_no 1-4")
        if len(self.tasks) < 12:
            raise ValueError("plan must include at least 12 tasks")
        return self


class PlanBundleRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    analysis: CoreAnalysisData
    job_posting: JobPostingInput | None = None
    applicant: ApplicantInput | None = None
    generate_image: bool = False
    language: str = "ko"


class InterviewQuestion(BaseModel):
    model_config = ConfigDict(extra="ignore")

    question_key: str
    question: str
    intent: str
    related_skill_key: str | None = None
    related_gap_key: str | None = None
    confidence: float
    evidence_source_keys: list[str] = Field(default_factory=list)
    evaluation_reason: str

    @field_validator("question_key")
    @classmethod
    def validate_question_key(cls, value: str) -> str:
        return _ensure_stable_key(value, "q")

    @field_validator("related_skill_key")
    @classmethod
    def validate_related_skill_key(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is None:
            return None
        try:
            normalized = _ensure_stable_key(value, "req")
        except ValueError:
            normalized = _ensure_stable_key(value, "usr")
        allowed = (info.context or {}).get("allowed_skill_keys")
        if allowed and normalized not in allowed:
            raise ValueError(f"unknown related_skill_key: {normalized}")
        return normalized

    @field_validator("related_gap_key")
    @classmethod
    def validate_related_gap_key(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is None:
            return None
        normalized = _ensure_stable_key(value, "gap")
        allowed = (info.context or {}).get("allowed_gap_keys")
        if allowed and normalized not in allowed:
            raise ValueError(f"unknown related_gap_key: {normalized}")
        return normalized

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, value: float) -> float:
        return _ensure_confidence_bounds(value)

    @field_validator("evidence_source_keys")
    @classmethod
    def validate_evidence_source_keys(
        cls,
        value: list[str],
        info: ValidationInfo,
    ) -> list[str]:
        normalized = [_ensure_stable_key(item, "ev") for item in value]
        allowed = (info.context or {}).get("allowed_evidence_keys")
        if allowed:
            invalid = [item for item in normalized if item not in allowed]
            if invalid:
                raise ValueError(f"unknown evidence_source_keys: {invalid}")
        return normalized

    @field_validator("evaluation_reason")
    @classmethod
    def validate_evaluation_reason(cls, value: str) -> str:
        return _contains_hangul(value)

    @model_validator(mode="after")
    def validate_reference_presence(self) -> "InterviewQuestion":
        if not self.related_skill_key and not self.related_gap_key:
            raise ValueError("question requires related_skill_key or related_gap_key")
        return self


class AnswerDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    question_key: str
    draft: str
    source_project: str
    highlight_skill: str
    related_gap_key: str | None = None
    confidence: float
    evidence_source_keys: list[str] = Field(default_factory=list)
    evaluation_reason: str

    @field_validator("question_key")
    @classmethod
    def validate_question_key(cls, value: str) -> str:
        return _ensure_stable_key(value, "q")

    @field_validator("related_gap_key")
    @classmethod
    def validate_related_gap_key(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is None:
            return None
        normalized = _ensure_stable_key(value, "gap")
        allowed = (info.context or {}).get("allowed_gap_keys")
        if allowed and normalized not in allowed:
            raise ValueError(f"unknown related_gap_key: {normalized}")
        return normalized

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, value: float) -> float:
        return _ensure_confidence_bounds(value)

    @field_validator("evidence_source_keys")
    @classmethod
    def validate_evidence_source_keys(
        cls,
        value: list[str],
        info: ValidationInfo,
    ) -> list[str]:
        normalized = [_ensure_stable_key(item, "ev") for item in value]
        allowed = (info.context or {}).get("allowed_evidence_keys")
        if allowed:
            invalid = [item for item in normalized if item not in allowed]
            if invalid:
                raise ValueError(f"unknown evidence_source_keys: {invalid}")
        return normalized

    @field_validator("draft")
    @classmethod
    def validate_star_draft(cls, value: str) -> str:
        return _contains_star_structure(value)

    @field_validator("evaluation_reason")
    @classmethod
    def validate_evaluation_reason(cls, value: str) -> str:
        return _contains_hangul(value)


class InterviewBundleData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    generation_method: GenerationMethod
    questions: list[InterviewQuestion]
    answer_drafts: list[AnswerDraft]
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_bundle_shape(self) -> "InterviewBundleData":
        question_keys = [question.question_key for question in self.questions]
        if len(self.questions) < 5:
            raise ValueError("interview bundle must include at least 5 questions")
        if len(self.answer_drafts) < 5:
            raise ValueError("interview bundle must include at least 5 answer drafts")
        if len(set(question_keys)) != len(question_keys):
            raise ValueError("question_key values must be unique")
        valid_question_keys = set(question_keys)
        for answer in self.answer_drafts:
            if answer.question_key not in valid_question_keys:
                raise ValueError(f"unknown question_key: {answer.question_key}")
        return self


class InterviewBundleRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    analysis: CoreAnalysisData
    applicant: ApplicantInput
    job_posting: JobPostingInput | None = None
    language: str = "ko"


class ImageBundleData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    generation_method: GenerationMethod
    prompt: str
    url: str


class ImageBundleRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    goal: str
    weeks_summary: str
    prompt: str | None = None
    language: str = "ko"
