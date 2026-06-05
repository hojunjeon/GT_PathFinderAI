from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from apps.analyses.ai_client import AIClientError
from apps.analyses.models import Analysis
from apps.analyses.models import AnalysisInputSnapshot
from apps.analyses.models import EvidenceSource
from apps.analyses.models import RequiredSkill
from apps.analyses.models import Skill
from apps.analyses.models import SkillGap
from apps.analyses.models import UserSkill
from apps.accounts.models import UserProfile
from apps.core.audit import record_audit_event
from apps.core.models import AuditEvent
from apps.jobs.models import JobPosting


User = get_user_model()


def create_service_profile(user):
    profile = UserProfile.objects.create(
        user=user,
        email=user.email,
    )
    record_audit_event(
        event_type="profile_created",
        user=user,
        resource_type="user_profile",
        resource_id=profile.id,
    )
    return profile


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def user():
    user = User.objects.create_user(
        username="security-user",
        email="security-user@example.com",
        password="not-used",
    )
    create_service_profile(user)
    return user


@pytest.fixture
def other_user():
    user = User.objects.create_user(
        username="security-other",
        email="security-other@example.com",
        password="not-used",
    )
    create_service_profile(user)
    return user


@pytest.fixture
def api_client(user):
    client = APIClient()
    client.force_login(user)
    return client


@pytest.fixture
def job_posting(user):
    return JobPosting.objects.create(
        user=user,
        raw_text="Build Django APIs.",
    )


def analysis_payload(job_posting, **overrides):
    payload = {
        "job_posting_id": job_posting.id,
        "tech_stacks": ["Python", "Django"],
        "project_experiences": [],
        "resume_text": "resume original",
        "cover_letter_text": "cover letter original",
        "desired_roles": ["Backend Engineer"],
        "desired_industries": ["AI"],
        "career_level": "junior",
        "process_types": ["interview"],
        "save_documents_to_profile": False,
        "document_storage_consented": False,
    }
    payload.update(overrides)
    return payload


def sample_full_analysis_result():
    return {
        "generation_method": "ai",
        "summary": "Django baseline with deployment gap.",
        "recommendation": "Practice deployment.",
        "required_skills": [
            {
                "skill_key": "req_1",
                "skill_name": "Django",
                "category": "technical",
                "description": "Build APIs",
                "importance": 5,
                "evidence": "Job posting",
                "confidence": 0.9,
            }
        ],
        "user_skills": [
            {
                "skill_key": "usr_1",
                "skill_name": "Django",
                "category": "technical",
                "description": "Built APIs",
                "proficiency": 4,
                "evidence": "Applicant input",
                "confidence": 0.8,
            }
        ],
        "skill_gaps": [
            {
                "gap_key": "gap_1",
                "skill_name": "Deployment",
                "gap_level": 4,
                "priority": 1,
                "reason": "Weak deployment evidence",
                "recommendation": "Ship a deployed service",
                "required_skill_key": "req_1",
                "user_skill_key": "usr_1",
                "evidence_source_keys": ["ev_1"],
            }
        ],
        "evidence_sources": [
            {
                "evidence_key": "ev_1",
                "source_type": "job_posting",
                "title": "ACME posting",
                "url": None,
                "summary": "Needs production readiness",
            }
        ],
        "warnings": [],
    }


def create_completed_analysis(job_posting):
    analysis = Analysis.objects.create(
        user=job_posting.user,
        job_posting=job_posting,
        status="completed",
        generation_method="ai",
        summary="Django baseline with deployment gap.",
        recommendation="Practice deployment.",
    )
    AnalysisInputSnapshot.objects.create(
        analysis=analysis,
        tech_stacks=["Python", "Django"],
        project_experiences=[],
        process_types=["interview"],
    )
    django_skill, _ = Skill.objects.get_or_create(
        normalized_name="django",
        defaults={
            "name": "Django",
            "category": "technical",
            "description": "Build APIs",
        },
    )
    deployment_skill, _ = Skill.objects.get_or_create(
        normalized_name="deployment",
        defaults={
            "name": "Deployment",
            "category": "technical",
            "description": "Ship services",
        },
    )
    required = RequiredSkill.objects.create(
        analysis=analysis,
        skill=django_skill,
        ai_skill_key="req_1",
        importance=5,
        evidence="Job posting",
        confidence=0.9,
    )
    user_skill = UserSkill.objects.create(
        analysis=analysis,
        skill=django_skill,
        ai_skill_key="usr_1",
        proficiency=4,
        evidence="Applicant input",
        confidence=0.8,
    )
    evidence = EvidenceSource.objects.create(
        analysis=analysis,
        ai_evidence_key="ev_1",
        source_type="job_posting",
        title="ACME posting",
        summary="Needs production readiness",
    )
    gap = SkillGap.objects.create(
        analysis=analysis,
        ai_gap_key="gap_1",
        skill=deployment_skill,
        required_skill=required,
        user_skill=user_skill,
        gap_level=4,
        priority=1,
        reason="Weak deployment evidence",
        recommendation="Ship a deployed service",
    )
    gap.evidence_sources.add(evidence)
    return analysis


def sample_plan_result():
    tasks = []
    for week_no in range(1, 5):
        for day_no in range(1, 4):
            tasks.append(
                {
                    "week_no": week_no,
                    "day_no": day_no,
                    "title": f"{week_no}-{day_no} task",
                    "description": "Practice deployment.",
                    "related_gap_key": "gap_1",
                }
            )
    return {
        "generation_method": "ai",
        "weeks": [
            {"week_no": week_no, "goal": f"Week {week_no}", "focus_gap_keys": ["gap_1"]}
            for week_no in range(1, 5)
        ],
        "tasks": tasks,
        "image": {
            "requested": False,
            "enabled": False,
            "status": "not_requested",
            "prompt": "",
            "url": None,
            "error_code": None,
        },
        "warnings": [],
    }


def sample_interview_result():
    return {
        "generation_method": "ai",
        "questions": [
            {
                "question_key": f"q_{number}",
                "question": f"Deployment question {number}?",
                "intent": "Check deployment reasoning.",
                "related_skill_key": "req_1",
                "related_gap_key": "gap_1",
                "confidence": 0.8,
                "evidence_source_keys": ["ev_1"],
                "evaluation_reason": "諛고룷 以鍮꾨룄瑜??뺤씤?⑸땲??",
            }
            for number in range(1, 6)
        ],
        "answer_drafts": [
            {
                "question_key": f"q_{number}",
                "draft": "STAR: ?곹솴? 諛고룷??듬땲?? 怨쇱젣???덉젙?붿??듬땲?? ?됰룞? ?먮룞?붿??듬땲?? 寃곌낵??媛쒖꽑?댁뿀?듬땲??",
                "source_project": "PathFinder",
                "highlight_skill": "Django",
                "related_gap_key": "gap_1",
                "confidence": 0.8,
                "evidence_source_keys": ["ev_1"],
                "evaluation_reason": "吏곷Т ?붽뎄? ?곌껐?⑸땲??",
            }
            for number in range(1, 6)
        ],
        "warnings": [],
    }


@pytest.mark.django_db
def test_csrf_less_mutating_analysis_request_fails(user, job_posting):
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)

    response = client.post(
        reverse("analysis-list"),
        data='{"process_types": ["interview"]}',
        content_type="application/json",
    )

    assert response.status_code == 403


def test_django_admin_is_disabled_by_default():
    response = Client().get("/admin/")

    assert response.status_code == 404


@pytest.mark.django_db
@override_settings(AI_RATE_LIMIT_PER_MINUTE=1)
def test_ai_generating_endpoints_apply_per_user_rate_limit(api_client, job_posting):
    with patch(
        "apps.analyses.services.AIClient.full_analysis",
        return_value=sample_full_analysis_result(),
    ) as mocked_full_analysis:
        first_response = api_client.post(
            reverse("analysis-list"),
            analysis_payload(job_posting, resume_text="", cover_letter_text=""),
            format="json",
        )
        second_response = api_client.post(
            reverse("analysis-list"),
            analysis_payload(job_posting, resume_text="", cover_letter_text=""),
            format="json",
        )

    assert first_response.status_code == 201
    assert second_response.status_code == 429
    assert second_response.json() == {"error": "Rate limit exceeded"}
    assert mocked_full_analysis.call_count == 1


@pytest.mark.django_db
@override_settings(AI_RATE_LIMIT_PER_MINUTE=1)
def test_plan_generation_endpoint_applies_per_user_rate_limit(api_client, job_posting):
    first_analysis = create_completed_analysis(job_posting)
    second_job = JobPosting.objects.create(user=job_posting.user, raw_text="Second job")
    second_analysis = create_completed_analysis(second_job)

    with patch(
        "apps.analyses.services.AIClient.generate_plan",
        return_value=sample_plan_result(),
    ) as mocked_generate_plan:
        first_response = api_client.post(
            reverse("analysis-plans", args=[first_analysis.id]),
            {},
            format="json",
        )
        second_response = api_client.post(
            reverse("analysis-plans", args=[second_analysis.id]),
            {},
            format="json",
        )

    assert first_response.status_code == 201
    assert second_response.status_code == 429
    assert mocked_generate_plan.call_count == 1


@pytest.mark.django_db
@override_settings(AI_RATE_LIMIT_PER_MINUTE=1)
def test_interview_generation_endpoint_applies_per_user_rate_limit(api_client, job_posting):
    first_analysis = create_completed_analysis(job_posting)
    second_job = JobPosting.objects.create(user=job_posting.user, raw_text="Second job")
    second_analysis = create_completed_analysis(second_job)

    with patch(
        "apps.analyses.services.AIClient.generate_interview_prep",
        return_value=sample_interview_result(),
    ) as mocked_generate_interview:
        first_response = api_client.post(
            reverse("analysis-interview-prep", args=[first_analysis.id]),
            {},
            format="json",
        )
        second_response = api_client.post(
            reverse("analysis-interview-prep", args=[second_analysis.id]),
            {},
            format="json",
        )

    assert first_response.status_code == 201
    assert second_response.status_code == 429
    assert mocked_generate_interview.call_count == 1


@pytest.mark.django_db
def test_oversized_job_resume_and_cover_letter_inputs_fail(api_client, job_posting):
    with override_settings(MAX_JOB_TEXT_CHARS=3):
        raw_response = api_client.post(
            reverse("job-posting-list"),
            {"raw_text": "too long"},
            format="json",
        )
    with override_settings(MAX_RESUME_TEXT_CHARS=3):
        resume_response = api_client.post(
            reverse("analysis-list"),
            analysis_payload(job_posting, resume_text="too long", cover_letter_text=""),
            format="json",
        )
    with override_settings(MAX_COVER_LETTER_TEXT_CHARS=3):
        cover_letter_response = api_client.post(
            reverse("analysis-list"),
            analysis_payload(job_posting, resume_text="", cover_letter_text="too long"),
            format="json",
        )

    assert raw_response.status_code == 400
    assert "raw_text" in raw_response.json()
    assert resume_response.status_code == 400
    assert "resume_text" in resume_response.json()
    assert cover_letter_response.status_code == 400
    assert "cover_letter_text" in cover_letter_response.json()


@pytest.mark.django_db
def test_audit_records_profile_consent_deletion_authz_denial_and_ai_failure(
    api_client,
    user,
    other_user,
    job_posting,
):
    auth_response = api_client.get(reverse("auth-me"))
    consent_response = api_client.patch(
        reverse("profile-detail"),
        {
            "resume_text": "sensitive resume text",
            "cover_letter_text": "sensitive cover letter text",
            "document_storage_consented": True,
        },
        format="json",
    )
    delete_response = api_client.delete(reverse("profile-documents"))

    other_job = JobPosting.objects.create(user=other_user, raw_text="Other job")
    other_analysis = Analysis.objects.create(
        user=other_user,
        job_posting=other_job,
        status="completed",
        generation_method="ai",
        summary="Hidden",
        recommendation="Hidden",
    )
    denied_response = api_client.get(reverse("analysis-detail", args=[other_analysis.id]))

    with patch(
        "apps.analyses.services.AIClient.full_analysis",
        side_effect=AIClientError(
            status_code=503,
            error_code="provider_unavailable",
            message="AI service is unavailable.",
        ),
    ):
        ai_failure_response = api_client.post(
            reverse("analysis-list"),
            analysis_payload(
                job_posting,
                resume_text="sensitive resume text",
                cover_letter_text="sensitive cover letter text",
            ),
            format="json",
        )

    assert auth_response.status_code == 200
    assert consent_response.status_code == 200
    assert delete_response.status_code == 204
    assert denied_response.status_code == 404
    assert ai_failure_response.status_code == 503

    event_types = set(AuditEvent.objects.values_list("event_type", flat=True))
    assert "profile_created" in event_types
    assert "document_consent_granted" in event_types
    assert "document_consent_revoked" in event_types
    assert "documents_deleted" in event_types
    assert "authz_denied" in event_types
    assert "ai_failure" in event_types

    audit_payload = " ".join(str(event.metadata) for event in AuditEvent.objects.all())
    assert "sensitive resume text" not in audit_payload
    assert "sensitive cover letter text" not in audit_payload

