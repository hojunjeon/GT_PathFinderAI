from unittest.mock import patch

import httpx
import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import UserProfile
from apps.analyses.ai_client import AIClient, AIClientError
from apps.analyses.models import (
    Analysis,
    AnalysisInputSnapshot,
    EvidenceSource,
    RequiredSkill,
    Skill,
    SkillGap,
    UserSkill,
)
from apps.jobs.models import JobPosting


User = get_user_model()


@pytest.fixture(autouse=True)
def clear_ai_flow_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def user():
    user = User.objects.create_user(
        username="analysis-user",
        email="analysis-user@example.com",
        password="not-used",
    )
    UserProfile.objects.create(
        user=user,
        email=user.email,
        tech_stacks=["Profile Python", "Profile Django"],
        project_experiences=[
            {
                "project_name": "Profile Project",
                "summary": "Built the profile-backed project.",
                "role": "Backend",
                "tech_stacks": ["Django"],
            }
        ],
        resume_text="Stored profile resume.",
        cover_letter_text="Stored profile cover letter.",
        desired_roles=["Profile Backend Engineer"],
        desired_companies=["Profile Target"],
        desired_industries=["Profile AI"],
        career_level="profile junior",
        preferred_process_types=["interview", "coding_test"],
        document_storage_consented=True,
    )
    return user


@pytest.fixture
def other_user():
    user = User.objects.create_user(
        username="other-analysis-user",
        email="other-analysis-user@example.com",
        password="not-used",
    )
    UserProfile.objects.create(
        user=user,
        email=user.email,
    )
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
        raw_text="Build and maintain Django APIs.",
    )


def analysis_request_payload(job_posting, **overrides):
    payload = {
        "job_posting_id": job_posting.id,
        "tech_stacks": ["Python", "Django"],
        "project_experiences": [
            {
                "project_name": "PathFinder",
                "summary": "Built a Django API",
                "tech_stacks": ["Python", "Django"],
            }
        ],
        "resume_text": "Worked on Django APIs and testing.",
        "cover_letter_text": "I can contribute quickly on backend work.",
        "desired_roles": ["Backend Engineer"],
        "desired_companies": ["ACME"],
        "desired_industries": ["AI"],
        "career_level": "junior",
        "process_types": ["interview", "coding_test"],
        "save_documents_to_profile": False,
        "document_storage_consented": False,
    }
    payload.update(overrides)
    return payload


def sample_full_analysis_result():
    return {
        "generation_method": "ai",
        "summary": "Strong Django baseline with a deployment gap.",
        "recommendation": "Prioritize deployment and operations practice.",
        "required_skills": [
            {
                "skill_key": "req_1",
                "skill_name": "Django",
                "category": "technical",
                "description": "Build Django APIs",
                "importance": 5,
                "evidence": "Mentioned in the job posting.",
                "confidence": 0.91,
            }
        ],
        "user_skills": [
            {
                "skill_key": "usr_1",
                "skill_name": "django",
                "category": "technical",
                "description": "Built Django APIs before",
                "proficiency": 4,
                "evidence": "Present in the resume.",
                "confidence": 0.87,
            }
        ],
        "skill_gaps": [
            {
                "gap_key": "gap_1",
                "skill_name": "Cloud Deployment",
                "gap_level": 4,
                "priority": 1,
                "reason": "Deployment evidence is weak.",
                "recommendation": "Ship one deployed Django service.",
                "required_skill_key": "req_1",
                "user_skill_key": "usr_1",
                "evidence_source_keys": ["ev_1"],
            }
        ],
        "evidence_sources": [
            {
                "evidence_key": "ev_1",
                "source_type": "job_posting",
                "title": "ACME Backend Engineer",
                "url": "https://example.com/jobs/1",
                "summary": "The posting calls for production deployment experience.",
            }
        ],
        "warnings": [],
    }


@pytest.mark.django_db
@pytest.mark.parametrize("forbidden_field", ["session_key", "user_id", "owner_user_id"])
def test_analysis_create_rejects_internal_ownership_fields(
    api_client,
    job_posting,
    user,
    forbidden_field,
):
    response = api_client.post(
        reverse("analysis-list"),
        analysis_request_payload(job_posting, **{forbidden_field: user.id}),
        format="json",
    )

    assert response.status_code == 400
    assert forbidden_field in response.json()
    assert Analysis.objects.count() == 0


@pytest.mark.django_db
def test_analysis_create_rejects_cross_user_job_posting(api_client, other_user, job_posting):
    foreign_job = JobPosting.objects.create(
        user=other_user,
        raw_text="Other user's job posting",
    )

    response = api_client.post(
        reverse("analysis-list"),
        analysis_request_payload(foreign_job),
        format="json",
    )

    assert response.status_code == 400
    assert response.json() == {"job_posting_id": ["Invalid job posting."]}
    assert Analysis.objects.count() == 0


@pytest.mark.django_db
def test_analysis_create_calls_fastapi_once_and_persists_outputs(api_client, job_posting):
    with patch(
        "apps.analyses.services.AIClient.full_analysis",
        return_value=sample_full_analysis_result(),
    ) as mocked_full_analysis:
        response = api_client.post(
            reverse("analysis-list"),
            analysis_request_payload(job_posting),
            format="json",
        )

    assert response.status_code == 201
    assert mocked_full_analysis.call_count == 1

    body = response.json()
    analysis = Analysis.objects.get(id=body["analysis_id"])
    snapshot = AnalysisInputSnapshot.objects.get(analysis=analysis)
    required_skill = RequiredSkill.objects.get(analysis=analysis)
    user_skill = UserSkill.objects.get(analysis=analysis)
    skill_gap = SkillGap.objects.get(analysis=analysis)
    evidence_source = EvidenceSource.objects.get(analysis=analysis)

    assert analysis.user_id == job_posting.user_id
    assert analysis.job_posting_id == job_posting.id
    assert analysis.status == "completed"
    assert analysis.generation_method == "ai"
    assert analysis.summary == "Strong Django baseline with a deployment gap."
    assert analysis.recommendation == "Prioritize deployment and operations practice."
    assert not hasattr(snapshot, "resume_text")
    assert not hasattr(snapshot, "cover_letter_text")
    assert snapshot.included_resume is True
    assert snapshot.included_cover_letter is True

    assert Skill.objects.count() == 2
    assert required_skill.ai_skill_key == "req_1"
    assert user_skill.ai_skill_key == "usr_1"
    assert required_skill.skill_id == user_skill.skill_id
    assert required_skill.skill.name == "Django"
    assert user_skill.skill.normalized_name == "django"
    assert skill_gap.ai_gap_key == "gap_1"
    assert skill_gap.required_skill_id == required_skill.id
    assert skill_gap.user_skill_id == user_skill.id
    assert skill_gap.evidence_sources.values_list("id", flat=True).get() == evidence_source.id
    assert evidence_source.ai_evidence_key == "ev_1"

    assert body["status"] == "completed"
    assert body["generation_method"] == "ai"
    assert body["summary"] == analysis.summary
    assert body["recommendation"] == analysis.recommendation
    assert body["required_skills"][0]["id"] == required_skill.id
    assert body["user_skills"][0]["id"] == user_skill.id
    assert body["skill_gaps"][0]["id"] == skill_gap.id
    assert body["evidence_sources"][0]["id"] == evidence_source.id
    assert body["next_actions"] == [
        {
            "type": "generate_plan",
            "method": "POST",
            "endpoint": f"/api/analyses/{analysis.id}/plans/",
        },
        {
            "type": "generate_interview_prep",
            "method": "POST",
            "endpoint": f"/api/analyses/{analysis.id}/interview-prep/",
        },
    ]


@pytest.mark.django_db
def test_duplicate_analysis_input_reuses_completed_result_without_ai_call(
    api_client,
    job_posting,
):
    with patch(
        "apps.analyses.services.AIClient.full_analysis",
        return_value=sample_full_analysis_result(),
    ) as mocked_full_analysis:
        first_response = api_client.post(
            reverse("analysis-list"),
            analysis_request_payload(job_posting),
            format="json",
        )
        second_response = api_client.post(
            reverse("analysis-list"),
            analysis_request_payload(job_posting),
            format="json",
        )

    assert first_response.status_code == 201
    assert second_response.status_code == 201
    assert mocked_full_analysis.call_count == 1
    assert Analysis.objects.count() == 1
    assert second_response.json()["analysis_id"] == first_response.json()["analysis_id"]


@pytest.mark.django_db
def test_document_save_consent_changes_analysis_fingerprint(api_client, job_posting, user):
    with patch(
        "apps.analyses.services.AIClient.full_analysis",
        return_value=sample_full_analysis_result(),
    ) as mocked_full_analysis:
        first_response = api_client.post(
            reverse("analysis-list"),
            analysis_request_payload(job_posting),
            format="json",
        )
        second_response = api_client.post(
            reverse("analysis-list"),
            analysis_request_payload(
                job_posting,
                save_documents_to_profile=True,
                document_storage_consented=True,
            ),
            format="json",
        )

    assert first_response.status_code == 201
    assert second_response.status_code == 201
    assert mocked_full_analysis.call_count == 2
    assert Analysis.objects.count() == 2
    user.profile.refresh_from_db()
    assert user.profile.resume_text == "Worked on Django APIs and testing."


@pytest.mark.django_db
def test_analysis_create_uses_profile_when_only_job_is_submitted(api_client, user, job_posting):
    with patch(
        "apps.analyses.services.AIClient.full_analysis",
        return_value=sample_full_analysis_result(),
    ) as mocked_full_analysis:
        response = api_client.post(
            reverse("analysis-list"),
            {"job_posting_id": job_posting.id},
            format="json",
        )

    assert response.status_code == 201
    payload = mocked_full_analysis.call_args.args[0]
    assert payload["applicant"] == {
        "tech_stacks": ["Profile Python", "Profile Django"],
        "project_experiences": [
            {
                "project_name": "Profile Project",
                "summary": "Built the profile-backed project.",
                "role": "Backend",
                "tech_stacks": ["Django"],
            }
        ],
        "resume_text": "Stored profile resume.",
        "cover_letter_text": "Stored profile cover letter.",
        "desired_roles": ["Profile Backend Engineer"],
        "desired_industries": ["Profile AI"],
        "career_level": "profile junior",
        "process_types": ["interview", "coding_test"],
    }
    snapshot = AnalysisInputSnapshot.objects.get(analysis_id=response.json()["analysis_id"])
    assert snapshot.tech_stacks == ["Profile Python", "Profile Django"]
    assert snapshot.included_resume is True
    assert snapshot.included_cover_letter is True
    assert snapshot.process_types == ["interview", "coding_test"]


@pytest.mark.django_db
def test_analysis_create_filters_invalid_legacy_profile_process_types(api_client, user, job_posting):
    profile = user.profile
    profile.preferred_process_types = ["zv", "interview"]
    profile.save(update_fields=["preferred_process_types"])

    with patch(
        "apps.analyses.services.AIClient.full_analysis",
        return_value=sample_full_analysis_result(),
    ) as mocked_full_analysis:
        response = api_client.post(
            reverse("analysis-list"),
            {"job_posting_id": job_posting.id},
            format="json",
        )

    assert response.status_code == 201
    payload = mocked_full_analysis.call_args.args[0]
    assert payload["applicant"]["process_types"] == ["interview"]
    snapshot = AnalysisInputSnapshot.objects.get(analysis_id=response.json()["analysis_id"])
    assert snapshot.process_types == ["interview"]


@pytest.mark.django_db
def test_analysis_payload_sends_only_posting_text_as_job_context(api_client, job_posting):
    with patch(
        "apps.analyses.services.AIClient.full_analysis",
        return_value=sample_full_analysis_result(),
    ) as mocked_full_analysis:
        response = api_client.post(
            reverse("analysis-list"),
            {"job_posting_id": job_posting.id},
            format="json",
        )

    assert response.status_code == 201
    payload = mocked_full_analysis.call_args.args[0]
    assert payload["job_posting"] == {
        "raw_text": "Build and maintain Django APIs.",
    }


@pytest.mark.django_db
def test_analysis_create_save_documents_to_profile_updates_consent_metadata(
    api_client,
    job_posting,
):
    with patch(
        "apps.analyses.services.AIClient.full_analysis",
        return_value=sample_full_analysis_result(),
    ):
        response = api_client.post(
            reverse("analysis-list"),
            analysis_request_payload(
                job_posting,
                save_documents_to_profile=True,
                document_storage_consented=True,
            ),
            format="json",
        )

    assert response.status_code == 201
    profile = UserProfile.objects.get(user=job_posting.user)
    assert profile.resume_text == "Worked on Django APIs and testing."
    assert profile.cover_letter_text == "I can contribute quickly on backend work."
    assert profile.document_storage_consented is True
    assert profile.document_storage_consented_at is not None
    assert profile.document_storage_consent_version == settings.DOCUMENT_CONSENT_VERSION


@pytest.mark.django_db
def test_analysis_create_rejects_consent_without_profile_save(api_client, job_posting):
    response = api_client.post(
        reverse("analysis-list"),
        analysis_request_payload(
            job_posting,
            save_documents_to_profile=False,
            document_storage_consented=True,
        ),
        format="json",
    )

    assert response.status_code == 400
    assert "document_storage_consented" in response.json()
    assert Analysis.objects.count() == 0


@pytest.mark.django_db
def test_analysis_create_rejects_consent_without_documents(api_client, job_posting):
    response = api_client.post(
        reverse("analysis-list"),
        analysis_request_payload(
            job_posting,
            resume_text="",
            cover_letter_text="",
            save_documents_to_profile=True,
            document_storage_consented=True,
        ),
        format="json",
    )

    assert response.status_code == 400
    assert "document_storage_consented" in response.json()
    assert Analysis.objects.count() == 0


@pytest.mark.django_db
def test_analysis_create_uses_consented_profile_documents(api_client, job_posting, user):
    profile = user.profile
    profile.resume_text = "stored resume from profile"
    profile.cover_letter_text = "stored cover letter from profile"
    profile.document_storage_consented = True
    profile.document_storage_consent_version = settings.DOCUMENT_CONSENT_VERSION
    profile.save()

    with patch(
        "apps.analyses.services.AIClient.full_analysis",
        return_value=sample_full_analysis_result(),
    ) as mocked_full_analysis:
        response = api_client.post(
            reverse("analysis-list"),
            analysis_request_payload(
                job_posting,
                resume_text="",
                cover_letter_text="",
                save_documents_to_profile=False,
                document_storage_consented=False,
            ),
            format="json",
        )

    assert response.status_code == 201
    payload = mocked_full_analysis.call_args.args[0]
    assert payload["applicant"]["resume_text"] == "stored resume from profile"
    assert payload["applicant"]["cover_letter_text"] == "stored cover letter from profile"
    snapshot = AnalysisInputSnapshot.objects.get()
    assert snapshot.included_resume is True
    assert snapshot.included_cover_letter is True


@pytest.mark.django_db
def test_analysis_create_failed_fastapi_response_marks_failed_without_outputs(api_client, job_posting):
    with patch(
        "apps.analyses.services.AIClient.full_analysis",
        side_effect=AIClientError(
            status_code=503,
            error_code="provider_timeout",
            message="GMS request timed out.",
        ),
    ):
        response = api_client.post(
            reverse("analysis-list"),
            analysis_request_payload(job_posting),
            format="json",
        )

    assert response.status_code == 503
    analysis = Analysis.objects.get()
    assert analysis.status == "failed"
    assert analysis.generation_method == ""
    assert analysis.summary == ""
    assert analysis.recommendation == ""
    assert RequiredSkill.objects.count() == 0
    assert UserSkill.objects.count() == 0
    assert SkillGap.objects.count() == 0
    assert EvidenceSource.objects.count() == 0
    assert response.json() == {
        "analysis_id": analysis.id,
        "status": "failed",
        "error": {
            "code": "provider_timeout",
            "message": "GMS request timed out.",
        },
    }


@pytest.mark.django_db
def test_duplicate_failed_analysis_input_does_not_spend_gms_again(api_client, job_posting):
    with patch(
        "apps.analyses.services.AIClient.full_analysis",
        side_effect=AIClientError(
            status_code=503,
            error_code="provider_timeout",
            message="GMS request timed out.",
        ),
    ) as mocked_full_analysis:
        first_response = api_client.post(
            reverse("analysis-list"),
            analysis_request_payload(job_posting),
            format="json",
        )
        second_response = api_client.post(
            reverse("analysis-list"),
            analysis_request_payload(job_posting),
            format="json",
        )

    assert first_response.status_code == 503
    assert second_response.status_code == 409
    assert mocked_full_analysis.call_count == 1
    assert Analysis.objects.count() == 1
    assert second_response.json()["analysis_id"] == first_response.json()["analysis_id"]
    assert second_response.json()["error"]["code"] == "analysis_already_failed"


@pytest.mark.django_db
def test_analysis_create_malformed_ai_output_marks_failed_without_partial_outputs(api_client, job_posting):
    malformed_result = sample_full_analysis_result()
    malformed_result["required_skills"] = [
        malformed_result["required_skills"][0],
        malformed_result["required_skills"][0],
    ]

    with patch(
        "apps.analyses.services.AIClient.full_analysis",
        return_value=malformed_result,
    ):
        response = api_client.post(
            reverse("analysis-list"),
            analysis_request_payload(job_posting),
            format="json",
        )

    assert response.status_code == 422
    analysis = Analysis.objects.get()
    assert analysis.status == "failed"
    assert analysis.failure_code == "schema_validation_failed"
    assert analysis.failure_message == "AI service returned an invalid response."
    assert RequiredSkill.objects.count() == 0
    assert UserSkill.objects.count() == 0
    assert SkillGap.objects.count() == 0
    assert EvidenceSource.objects.count() == 0


@pytest.mark.django_db
def test_analysis_create_model_validation_error_marks_failed_without_partial_outputs(
    api_client,
    job_posting,
):
    malformed_result = sample_full_analysis_result()
    malformed_result["required_skills"][0]["skill_name"] = " "

    with patch(
        "apps.analyses.services.AIClient.full_analysis",
        return_value=malformed_result,
    ):
        response = api_client.post(
            reverse("analysis-list"),
            analysis_request_payload(job_posting),
            format="json",
        )

    assert response.status_code == 422
    analysis = Analysis.objects.get()
    assert analysis.status == "failed"
    assert analysis.failure_code == "schema_validation_failed"
    assert analysis.failure_message == "AI service returned an invalid response."
    assert RequiredSkill.objects.count() == 0
    assert UserSkill.objects.count() == 0
    assert SkillGap.objects.count() == 0
    assert EvidenceSource.objects.count() == 0


def test_ai_client_maps_429_to_provider_failure(settings):
    client = AIClient(
        base_url="https://ai.example.test",
        timeout=1,
    )

    with patch("httpx.Client") as mocked_client_class:
        mocked_client_class.return_value.__enter__.return_value.post.return_value = httpx.Response(
            429,
            json={"detail": "rate limited with submitted content"},
        )

        with pytest.raises(AIClientError) as exc_info:
            client.full_analysis({"resume_text": "sensitive resume"})

    assert exc_info.value.status_code == 503
    assert exc_info.value.error_code == "provider_429"
    assert exc_info.value.message == "AI service is rate limited."
    assert "sensitive resume" not in exc_info.value.message


def test_ai_client_sanitizes_failed_envelope_messages():
    response_payload = {
        "operation": "core_analysis",
        "status": "failed",
        "attempt": 2,
        "model": "gpt-5-nano",
        "data": None,
        "error": {
            "code": "schema_validation_failed",
            "message": "bad resume: sensitive resume text",
            "retryable": False,
        },
        "usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
        "timing_ms": 0,
    }
    client = AIClient(base_url="https://ai.example.test", timeout=1)

    with patch("httpx.Client") as mocked_client_class:
        mocked_client_class.return_value.__enter__.return_value.post.return_value = httpx.Response(
            200,
            json=response_payload,
        )

        with pytest.raises(AIClientError) as exc_info:
            client.full_analysis({"resume_text": "sensitive resume text"})

    assert exc_info.value.status_code == 422
    assert exc_info.value.error_code == "schema_validation_failed"
    assert exc_info.value.message == "AI service returned an invalid response."
    assert "sensitive resume" not in exc_info.value.message


@override_settings(
    AI_PROVIDER_CIRCUIT_FAILURE_THRESHOLD=1,
    AI_PROVIDER_CIRCUIT_WINDOW_SECONDS=60,
    AI_PROVIDER_CIRCUIT_COOLDOWN_SECONDS=60,
)
def test_ai_client_opens_circuit_after_provider_failure_without_second_request():
    cache.clear()
    client = AIClient(base_url="https://ai.example.test", timeout=1)

    with patch("httpx.Client") as mocked_client_class:
        mocked_client_class.return_value.__enter__.return_value.post.return_value = httpx.Response(
            500,
            json={"detail": "server down"},
        )

        with pytest.raises(AIClientError) as first_error:
            client.full_analysis({"job": "posting"})
        with pytest.raises(AIClientError) as second_error:
            client.full_analysis({"job": "posting"})

    assert first_error.value.error_code == "provider_unavailable"
    assert second_error.value.error_code == "provider_circuit_open"
    assert mocked_client_class.return_value.__enter__.return_value.post.call_count == 1
    cache.clear()


@override_settings(
    AI_PROVIDER_CIRCUIT_FAILURE_THRESHOLD=1,
    AI_PROVIDER_CIRCUIT_WINDOW_SECONDS=60,
    AI_PROVIDER_CIRCUIT_COOLDOWN_SECONDS=60,
)
def test_ai_client_dependency_not_configured_does_not_open_provider_circuit():
    cache.clear()
    response_payload = {
        "operation": "core_analysis",
        "status": "failed",
        "attempt": 0,
        "model": "gpt-5-nano",
        "data": None,
        "error": {
            "code": "dependency_not_configured",
            "message": "GMS_KEY is not configured.",
            "retryable": False,
        },
        "usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
        "timing_ms": 0,
    }
    client = AIClient(base_url="https://ai.example.test", timeout=1)

    with patch("httpx.Client") as mocked_client_class:
        mocked_client_class.return_value.__enter__.return_value.post.return_value = httpx.Response(
            200,
            json=response_payload,
        )

        with pytest.raises(AIClientError) as first_error:
            client.full_analysis({"job": "posting"})
        with pytest.raises(AIClientError) as second_error:
            client.full_analysis({"job": "posting"})

    assert first_error.value.error_code == "dependency_not_configured"
    assert second_error.value.error_code == "dependency_not_configured"
    assert mocked_client_class.return_value.__enter__.return_value.post.call_count == 2
    cache.clear()

