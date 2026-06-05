import hashlib
import json
import uuid

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import DatabaseError, IntegrityError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import UserProfile
from apps.analyses.ai_client import AIClient, AIClientError
from apps.analyses.models import (
    Analysis,
    AnalysisInputSnapshot,
    AnswerDraft,
    EvidenceSource,
    InterviewQuestion,
    PlanTask,
    PreparationPlan,
    RequiredSkill,
    Skill,
    SkillGap,
    UserSkill,
    normalize_skill_name,
)
from apps.core.audit import record_audit_event


def create_analysis_for_user(*, user, validated_data):
    job_posting = validated_data["job_posting"]
    snapshot_values = _build_snapshot_values(validated_data)
    input_fingerprint = _build_analysis_input_fingerprint(
        job_posting=job_posting,
        snapshot_values=snapshot_values,
        validated_data=validated_data,
    )

    existing_analysis = _existing_analysis_for_fingerprint(
        user=user,
        input_fingerprint=input_fingerprint,
    )
    if existing_analysis is not None:
        return _analysis_reuse_result(existing_analysis)

    try:
        with transaction.atomic():
            analysis = Analysis.objects.create(
                user=user,
                job_posting=job_posting,
                status="pending",
                input_fingerprint=input_fingerprint,
            )
            AnalysisInputSnapshot.objects.create(
                analysis=analysis,
                **snapshot_values,
            )
            _persist_profile_documents_if_requested(
                user=user,
                validated_data=validated_data,
            )
    except IntegrityError:
        existing_analysis = _existing_analysis_for_fingerprint(
            user=user,
            input_fingerprint=input_fingerprint,
        )
        if existing_analysis is not None:
            return _analysis_reuse_result(existing_analysis)
        raise

    payload = _build_full_analysis_payload(
        job_posting=job_posting,
        snapshot_values=snapshot_values,
        validated_data=validated_data,
    )
    client = AIClient()

    try:
        ai_data = client.full_analysis(payload)
        with transaction.atomic():
            _persist_full_analysis_outputs(analysis=analysis, ai_data=ai_data)
    except (IntegrityError, DatabaseError, ValidationError) as exc:
        error = AIClientError(
            status_code=422,
            error_code="schema_validation_failed",
            message="AI service returned an invalid response.",
        )
        _mark_analysis_failed(analysis=analysis, error_code=error.error_code, message=error.message)
        return analysis, error
    except AIClientError as exc:
        _mark_analysis_failed(analysis=analysis, error_code=exc.error_code, message=exc.message)
        return analysis, exc
    except ValueError as exc:
        error = AIClientError(
            status_code=422,
            error_code="schema_validation_failed",
            message=str(exc),
        )
        _mark_analysis_failed(analysis=analysis, error_code=error.error_code, message=error.message)
        return analysis, error

    return _analysis_queryset().get(id=analysis.id), None


def generate_or_get_plan_for_analysis(*, analysis, generate_image):
    existing_plan = _plan_queryset().filter(analysis=analysis).first()
    if existing_plan is not None:
        return existing_plan, None

    error = _ensure_completed_analysis(analysis)
    if error is not None:
        return None, error

    payload = {
        "analysis": _build_core_analysis_data(analysis),
        "job_posting": None,
        "applicant": None,
        "generate_image": bool(generate_image),
        "language": "ko",
    }

    client = AIClient()
    lock_key = _generation_lock_key(analysis=analysis, operation="plan")
    lock_token = uuid.uuid4().hex
    if not cache.add(lock_key, lock_token, timeout=300):
        return None, AIClientError(
            status_code=409,
            error_code="generation_in_progress",
            message="Plan generation is already running for this analysis.",
        )
    try:
        existing_plan = _plan_queryset().filter(analysis=analysis).first()
        if existing_plan is not None:
            return existing_plan, None
        ai_data = client.generate_plan(payload)
        with transaction.atomic():
            plan = _persist_plan_outputs(
                analysis=analysis,
                ai_data=ai_data,
                generate_image=bool(generate_image),
            )
    except IntegrityError as exc:
        existing_plan = _plan_queryset().filter(analysis=analysis).first()
        if existing_plan is not None:
            return existing_plan, None
        return None, AIClientError(
            status_code=422,
            error_code="schema_validation_failed",
            message="AI service returned an invalid response.",
        )
    except (DatabaseError, ValidationError) as exc:
        return None, AIClientError(
            status_code=422,
            error_code="schema_validation_failed",
            message="AI service returned an invalid response.",
        )
    except AIClientError as exc:
        return None, exc
    except ValueError as exc:
        return None, AIClientError(
            status_code=422,
            error_code="schema_validation_failed",
            message=str(exc),
        )
    finally:
        _release_generation_lock(lock_key=lock_key, lock_token=lock_token)

    return _plan_queryset().get(id=plan.id), None


def generate_or_get_interview_prep_for_analysis(*, analysis):
    if analysis.interview_questions.exists() and analysis.answer_drafts.exists():
        return analysis, None

    error = _ensure_completed_analysis(analysis)
    if error is not None:
        return analysis, error

    payload = {
        "analysis": _build_core_analysis_data(analysis),
        "applicant": _build_minimal_applicant_payload(analysis),
        "job_posting": None,
        "language": "ko",
    }

    client = AIClient()
    lock_key = _generation_lock_key(analysis=analysis, operation="interview-prep")
    lock_token = uuid.uuid4().hex
    if not cache.add(lock_key, lock_token, timeout=300):
        return analysis, AIClientError(
            status_code=409,
            error_code="generation_in_progress",
            message="Interview prep generation is already running for this analysis.",
        )
    try:
        existing_analysis = _analysis_queryset().get(id=analysis.id)
        if (
            existing_analysis.interview_questions.exists()
            and existing_analysis.answer_drafts.exists()
        ):
            return existing_analysis, None
        ai_data = client.generate_interview_prep(payload)
        with transaction.atomic():
            _persist_interview_outputs(analysis=analysis, ai_data=ai_data)
    except IntegrityError as exc:
        existing_analysis = _analysis_queryset().get(id=analysis.id)
        if existing_analysis.interview_questions.exists() and existing_analysis.answer_drafts.exists():
            return existing_analysis, None
        return analysis, AIClientError(
            status_code=422,
            error_code="schema_validation_failed",
            message="AI service returned an invalid response.",
        )
    except (DatabaseError, ValidationError) as exc:
        return analysis, AIClientError(
            status_code=422,
            error_code="schema_validation_failed",
            message="AI service returned an invalid response.",
        )
    except AIClientError as exc:
        return analysis, exc
    except ValueError as exc:
        return analysis, AIClientError(
            status_code=422,
            error_code="schema_validation_failed",
            message=str(exc),
        )
    finally:
        _release_generation_lock(lock_key=lock_key, lock_token=lock_token)

    return _analysis_queryset().get(id=analysis.id), None


def _build_analysis_input_fingerprint(*, job_posting, snapshot_values, validated_data):
    fingerprint_payload = {
        "job_posting_id": job_posting.id,
        "job_posting_text": job_posting.raw_text,
        "snapshot": snapshot_values,
        "resume_text": validated_data.get("resume_text", ""),
        "cover_letter_text": validated_data.get("cover_letter_text", ""),
        "save_documents_to_profile": bool(validated_data.get("save_documents_to_profile")),
        "document_storage_consented": bool(validated_data.get("document_storage_consented")),
    }
    encoded = json.dumps(
        fingerprint_payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _existing_analysis_for_fingerprint(*, user, input_fingerprint):
    return (
        _analysis_queryset()
        .filter(user=user, input_fingerprint=input_fingerprint)
        .first()
    )


def _analysis_reuse_result(analysis):
    if analysis.status == "completed":
        return analysis, None
    if analysis.status == "failed":
        return analysis, AIClientError(
            status_code=409,
            error_code="analysis_already_failed",
            message=(
                "The same analysis input already failed. Edit the input before "
                "retrying to avoid spending GMS credits again."
            ),
        )
    return analysis, AIClientError(
        status_code=409,
        error_code="analysis_in_progress",
        message="The same analysis input is already running.",
    )


def _generation_lock_key(*, analysis, operation):
    return f"analysis:{analysis.id}:{operation}:generation-lock"


def _release_generation_lock(*, lock_key, lock_token):
    if cache.get(lock_key) == lock_token:
        cache.delete(lock_key)


def _build_snapshot_values(validated_data):
    resume_text = validated_data.get("resume_text", "")
    cover_letter_text = validated_data.get("cover_letter_text", "")
    return {
        "tech_stacks": validated_data.get("tech_stacks", []),
        "project_experiences": validated_data.get("project_experiences", []),
        "included_resume": bool(resume_text),
        "included_cover_letter": bool(cover_letter_text),
        "desired_roles": validated_data.get("desired_roles", []),
        "desired_companies": validated_data.get("desired_companies", []),
        "desired_industries": validated_data.get("desired_industries", []),
        "career_level": validated_data.get("career_level", ""),
        "process_types": validated_data["process_types"],
    }


def _persist_profile_documents_if_requested(*, user, validated_data):
    if not validated_data.get("save_documents_to_profile"):
        return

    resume_text = validated_data.get("resume_text", "")
    cover_letter_text = validated_data.get("cover_letter_text", "")
    if not resume_text and not cover_letter_text:
        return

    profile, _ = UserProfile.objects.get_or_create(
        user=user,
        defaults={
            "email": user.email or "",
            "name": user.get_full_name(),
        },
    )
    profile.resume_text = resume_text
    profile.cover_letter_text = cover_letter_text
    profile.document_storage_consented = True
    profile.document_storage_consented_at = timezone.now()
    profile.document_storage_consent_version = settings.DOCUMENT_CONSENT_VERSION
    profile.documents_deleted_at = None
    profile.save(
        update_fields=[
            "resume_text",
            "cover_letter_text",
            "document_storage_consented",
            "document_storage_consented_at",
            "document_storage_consent_version",
            "documents_deleted_at",
            "updated_at",
        ]
    )
    record_audit_event(
        event_type="documents_saved_to_profile",
        user=user,
        resource_type="user_profile",
        resource_id=profile.id,
        metadata={
            "consent_version": profile.document_storage_consent_version,
            "included_resume": bool(resume_text),
            "included_cover_letter": bool(cover_letter_text),
        },
    )


def _build_full_analysis_payload(*, job_posting, snapshot_values, validated_data):
    resume_text = validated_data.get("resume_text", "")
    cover_letter_text = validated_data.get("cover_letter_text", "")
    applicant = {
        "tech_stacks": snapshot_values["tech_stacks"],
        "project_experiences": snapshot_values["project_experiences"],
        "resume_text": resume_text or None,
        "cover_letter_text": cover_letter_text or None,
        "desired_roles": snapshot_values["desired_roles"],
        "desired_industries": snapshot_values["desired_industries"],
        "career_level": snapshot_values["career_level"] or None,
        "process_types": snapshot_values["process_types"],
    }
    return {
        "job_posting": {
            "raw_text": job_posting.raw_text,
        },
        "applicant": applicant,
        "language": "ko",
    }


def _ensure_completed_analysis(analysis):
    if analysis.status == "completed" and analysis.generation_method == "ai":
        return None
    return AIClientError(
        status_code=409,
        error_code="analysis_not_completed",
        message="AI analysis must be completed before generating additional outputs.",
    )


def _build_core_analysis_data(analysis):
    evidence_sources = list(analysis.evidence_sources.all())
    return {
        "generation_method": analysis.generation_method,
        "summary": analysis.summary,
        "recommendation": analysis.recommendation,
        "required_skills": [
            {
                "skill_key": item.ai_skill_key,
                "skill_name": item.skill.name,
                "category": item.skill.category,
                "description": item.skill.description,
                "importance": item.importance,
                "evidence": item.evidence,
                "confidence": item.confidence,
            }
            for item in analysis.required_skills.all()
        ],
        "user_skills": [
            {
                "skill_key": item.ai_skill_key,
                "skill_name": item.skill.name,
                "category": item.skill.category,
                "description": item.skill.description,
                "proficiency": item.proficiency,
                "evidence": item.evidence,
                "confidence": item.confidence,
            }
            for item in analysis.user_skills.all()
        ],
        "skill_gaps": [
            {
                "gap_key": item.ai_gap_key,
                "skill_name": item.skill.name,
                "gap_level": item.gap_level,
                "priority": item.priority,
                "reason": item.reason,
                "recommendation": item.recommendation,
                "required_skill_key": item.required_skill.ai_skill_key,
                "user_skill_key": item.user_skill.ai_skill_key if item.user_skill_id else None,
                "evidence_source_keys": [
                    evidence.ai_evidence_key for evidence in item.evidence_sources.all()
                ],
            }
            for item in analysis.skill_gaps.all()
        ],
        "evidence_sources": [
            {
                "evidence_key": item.ai_evidence_key,
                "source_type": item.source_type,
                "title": item.title,
                "url": item.url or None,
                "summary": item.summary,
            }
            for item in evidence_sources
        ],
        "warnings": [],
    }


def _build_minimal_applicant_payload(analysis):
    snapshot = analysis.input_snapshot
    return {
        "tech_stacks": snapshot.tech_stacks,
        "project_experiences": snapshot.project_experiences,
        "resume_text": None,
        "cover_letter_text": None,
        "desired_roles": snapshot.desired_roles,
        "desired_industries": snapshot.desired_industries,
        "career_level": snapshot.career_level or None,
        "process_types": snapshot.process_types,
    }


def _persist_full_analysis_outputs(*, analysis, ai_data):
    analysis.status = "completed"
    analysis.generation_method = ai_data.get("generation_method", "ai")
    analysis.summary = ai_data["summary"]
    analysis.recommendation = ai_data["recommendation"]
    analysis.failure_code = ""
    analysis.failure_message = ""
    analysis.save(
        update_fields=[
            "status",
            "generation_method",
            "summary",
            "recommendation",
            "failure_code",
            "failure_message",
            "updated_at",
        ]
    )

    required_skill_map = {}
    for item in ai_data.get("required_skills", []):
        skill = _get_or_create_skill(
            name=item["skill_name"],
            category=item.get("category", ""),
            description=item.get("description", ""),
        )
        required_skill = RequiredSkill.objects.create(
            analysis=analysis,
            skill=skill,
            ai_skill_key=item["skill_key"],
            importance=item["importance"],
            evidence=item["evidence"],
            confidence=item["confidence"],
        )
        required_skill_map[item["skill_key"]] = required_skill

    user_skill_map = {}
    for item in ai_data.get("user_skills", []):
        skill = _get_or_create_skill(
            name=item["skill_name"],
            category=item.get("category", ""),
            description=item.get("description", ""),
        )
        user_skill = UserSkill.objects.create(
            analysis=analysis,
            skill=skill,
            ai_skill_key=item["skill_key"],
            proficiency=item["proficiency"],
            evidence=item["evidence"],
            confidence=item["confidence"],
        )
        user_skill_map[item["skill_key"]] = user_skill

    evidence_source_map = {}
    for item in ai_data.get("evidence_sources", []):
        evidence_source = EvidenceSource.objects.create(
            analysis=analysis,
            ai_evidence_key=item["evidence_key"],
            source_type=item["source_type"],
            title=item["title"],
            url=item.get("url") or "",
            summary=item["summary"],
        )
        evidence_source_map[item["evidence_key"]] = evidence_source

    for item in ai_data.get("skill_gaps", []):
        required_skill = required_skill_map.get(item["required_skill_key"])
        if required_skill is None:
            raise ValueError(f"Unknown required skill key: {item['required_skill_key']}")
        user_skill_key = item.get("user_skill_key")
        user_skill = user_skill_map.get(user_skill_key) if user_skill_key else None
        if user_skill_key and user_skill is None:
            raise ValueError(f"Unknown user skill key: {user_skill_key}")

        skill = _get_or_create_skill(
            name=item["skill_name"],
            category="",
            description=item.get("reason", ""),
        )
        skill_gap = SkillGap.objects.create(
            analysis=analysis,
            ai_gap_key=item["gap_key"],
            skill=skill,
            required_skill=required_skill,
            user_skill=user_skill,
            gap_level=item["gap_level"],
            priority=item["priority"],
            reason=item["reason"],
            recommendation=item["recommendation"],
        )
        for evidence_key in item.get("evidence_source_keys", []):
            evidence_source = evidence_source_map.get(evidence_key)
            if evidence_source is None:
                raise ValueError(f"Unknown evidence source key: {evidence_key}")
            skill_gap.evidence_sources.add(evidence_source)


def _persist_plan_outputs(*, analysis, ai_data, generate_image):
    if ai_data.get("generation_method") != "ai":
        raise ValueError("Plan generation_method must be ai.")
    gap_map = {item.ai_gap_key: item for item in analysis.skill_gaps.all()}
    image_data = ai_data.get("image") or {}
    image_status = _map_image_status(image_data.get("status", "not_requested"))
    weeks = ai_data.get("weeks", [])

    plan = PreparationPlan.objects.create(
        analysis=analysis,
        title=_build_plan_title(analysis),
        summary=_build_plan_summary(weeks),
        image_url=image_data.get("url") or "",
        generation_method=ai_data.get("generation_method", "ai"),
        image_generation_requested=bool(image_data.get("requested", generate_image)),
        image_generation_enabled=bool(image_data.get("enabled", settings.ENABLE_IMAGE_GENERATION)),
        image_generation_status=image_status,
    )

    for item in ai_data.get("tasks", []):
        gap = gap_map.get(item["related_gap_key"])
        if gap is None:
            raise ValueError(f"Unknown gap key: {item['related_gap_key']}")
        PlanTask.objects.create(
            plan=plan,
            week_no=item["week_no"],
            day_no=item["day_no"],
            title=item["title"],
            description=item["description"],
            related_gap=gap,
        )
    return plan


def _persist_interview_outputs(*, analysis, ai_data):
    if ai_data.get("generation_method") != "ai":
        raise ValueError("Interview generation_method must be ai.")
    skill_map = _build_skill_key_map(analysis)
    gap_map = {item.ai_gap_key: item for item in analysis.skill_gaps.all()}
    evidence_source_map = {item.ai_evidence_key: item for item in analysis.evidence_sources.all()}
    question_map = {}

    for item in ai_data.get("questions", []):
        related_skill = skill_map.get(item.get("related_skill_key"))
        related_gap = gap_map.get(item.get("related_gap_key"))
        question = InterviewQuestion.objects.create(
            analysis=analysis,
            ai_question_key=item["question_key"],
            question=item["question"],
            intent=item["intent"],
            related_skill=related_skill,
            related_gap=related_gap,
            evaluation_reason=item["evaluation_reason"],
            confidence=item["confidence"],
        )
        for evidence_key in item.get("evidence_source_keys", []):
            evidence_source = evidence_source_map.get(evidence_key)
            if evidence_source is None:
                raise ValueError(f"Unknown evidence source key: {evidence_key}")
            question.evidence_sources.add(evidence_source)
        question_map[item["question_key"]] = question

    for item in ai_data.get("answer_drafts", []):
        question = question_map.get(item["question_key"])
        if question is None:
            raise ValueError(f"Unknown question key: {item['question_key']}")
        related_gap_key = item.get("related_gap_key")
        related_gap = gap_map.get(related_gap_key) if related_gap_key else None
        if related_gap_key and related_gap is None:
            raise ValueError(f"Unknown gap key: {related_gap_key}")

        answer = AnswerDraft.objects.create(
            analysis=analysis,
            question=question,
            draft=item["draft"],
            source_project=item.get("source_project", ""),
            highlight_skill=item.get("highlight_skill", ""),
            evaluation_reason=item["evaluation_reason"],
            confidence=item["confidence"],
            related_gap=related_gap,
        )
        for evidence_key in item.get("evidence_source_keys", []):
            evidence_source = evidence_source_map.get(evidence_key)
            if evidence_source is None:
                raise ValueError(f"Unknown evidence source key: {evidence_key}")
            answer.evidence_sources.add(evidence_source)


def _build_skill_key_map(analysis):
    skill_map = {}
    for item in analysis.required_skills.all():
        skill_map[item.ai_skill_key] = item.skill
    for item in analysis.user_skills.all():
        skill_map[item.ai_skill_key] = item.skill
    return skill_map


def _map_image_status(status):
    return {
        "not_requested": "not_requested",
        "disabled_server": "disabled",
        "disabled_request": "disabled",
        "succeeded": "completed",
        "failed": "failed",
    }.get(status, "failed")


def _build_plan_title(analysis):
    raw_text = (analysis.job_posting.raw_text or "").lower()
    for required_skill in analysis.required_skills.all():
        skill_name = required_skill.skill.name.strip()
        if not skill_name:
            continue
        if skill_name.lower() == "django" and "api" in raw_text:
            return "Django API 중심 준비 계획"
        return f"{skill_name} 중심 준비 계획"
    return "공고 기반 준비 계획"


def _build_plan_summary(weeks):
    if not weeks:
        return ""
    return "\n".join(
        f"{item.get('week_no')}주차: {item.get('goal', '').strip()}" for item in weeks
    )


def _get_or_create_skill(*, name, category, description):
    normalized_name = normalize_skill_name(name)
    skill, created = Skill.objects.get_or_create(
        normalized_name=normalized_name,
        defaults={
            "name": " ".join(name.strip().split()),
            "category": category,
            "description": description,
        },
    )
    if not created:
        update_fields = []
        if not skill.category and category:
            skill.category = category
            update_fields.append("category")
        if not skill.description and description:
            skill.description = description
            update_fields.append("description")
        if update_fields:
            skill.save(update_fields=update_fields)
    return skill


def _mark_analysis_failed(*, analysis, error_code, message):
    Analysis.objects.filter(id=analysis.id).update(
        status="failed",
        generation_method="",
        summary="",
        recommendation="",
        failure_code=error_code,
        failure_message=message,
    )


def _analysis_queryset():
    return Analysis.objects.select_related("job_posting").prefetch_related(
        "input_snapshot",
        "required_skills__skill",
        "user_skills__skill",
        "skill_gaps__skill",
        "skill_gaps__required_skill__skill",
        "skill_gaps__user_skill__skill",
        "skill_gaps__evidence_sources",
        "evidence_sources",
        "preparation_plans__tasks__related_gap",
        "interview_questions__related_skill",
        "interview_questions__related_gap",
        "interview_questions__evidence_sources",
        "answer_drafts__question",
        "answer_drafts__related_gap",
        "answer_drafts__evidence_sources",
    )


def _plan_queryset():
    return PreparationPlan.objects.select_related(
        "analysis",
        "analysis__job_posting",
    ).prefetch_related(
        "tasks__related_gap",
    ).order_by("-created_at", "-id")
