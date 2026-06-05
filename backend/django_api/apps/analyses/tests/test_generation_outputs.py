from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import UserProfile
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
)
from apps.jobs.models import JobPosting


User = get_user_model()


@pytest.fixture
def user():
    user = User.objects.create_user(
        username="generation-user",
        email="generation-user@example.com",
        password="not-used",
    )
    UserProfile.objects.create(
        user=user,
        email=user.email,
    )
    return user


@pytest.fixture
def other_user():
    user = User.objects.create_user(
        username="generation-other-user",
        email="generation-other-user@example.com",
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
def completed_analysis(user):
    job = JobPosting.objects.create(
        user=user,
        raw_text="Build and maintain Django APIs.",
    )
    analysis = Analysis.objects.create(
        user=user,
        job_posting=job,
        status="completed",
        generation_method="ai",
        summary="Strong Django baseline with deployment gap.",
        recommendation="Prioritize deployment and operations practice.",
    )
    AnalysisInputSnapshot.objects.create(
        analysis=analysis,
        tech_stacks=["Python", "Django"],
        project_experiences=[
            {
                "project_name": "PathFinder",
                "summary": "Built a Django API",
                "tech_stacks": ["Python", "Django"],
            }
        ],
        included_resume=True,
        included_cover_letter=True,
        desired_roles=["Backend Engineer"],
        desired_industries=["AI"],
        career_level="junior",
        process_types=["interview"],
    )
    required_skill = Skill.objects.create(
        name="Django",
        normalized_name="django",
        category="technical",
        description="Build Django APIs",
    )
    user_skill = required_skill
    gap_skill = Skill.objects.create(
        name="Cloud Deployment",
        normalized_name="cloud deployment",
        category="technical",
        description="Deployment practice",
    )
    required = RequiredSkill.objects.create(
        analysis=analysis,
        skill=required_skill,
        ai_skill_key="req_1",
        importance=5,
        evidence="Mentioned in the posting.",
        confidence=0.9,
    )
    user_owned_skill = UserSkill.objects.create(
        analysis=analysis,
        skill=user_skill,
        ai_skill_key="usr_1",
        proficiency=4,
        evidence="Present in project experience.",
        confidence=0.85,
    )
    evidence = EvidenceSource.objects.create(
        analysis=analysis,
        ai_evidence_key="ev_1",
        source_type="job_posting",
        title="ACME Backend Engineer",
        url="https://example.com/jobs/1",
        summary="The role needs production deployment experience.",
    )
    gap = SkillGap.objects.create(
        analysis=analysis,
        ai_gap_key="gap_1",
        skill=gap_skill,
        required_skill=required,
        user_skill=user_owned_skill,
        gap_level=4,
        priority=1,
        reason="Deployment evidence is weak.",
        recommendation="Ship one deployed Django service.",
    )
    gap.evidence_sources.add(evidence)
    return analysis


def sample_plan_result(*, image_status="not_requested", image_url=None, image_enabled=False):
    tasks = []
    for week_no in range(1, 5):
        for day_no in range(1, 4):
            tasks.append(
                {
                    "week_no": week_no,
                    "day_no": day_no,
                    "title": f"{week_no}-{day_no} deployment practice",
                    "description": "Practice a production deployment step.",
                    "related_gap_key": "gap_1",
                }
            )
    return {
        "generation_method": "ai",
        "weeks": [
            {"week_no": week_no, "goal": f"Week {week_no} goal", "focus_gap_keys": ["gap_1"]}
            for week_no in range(1, 5)
        ],
        "tasks": tasks,
        "image": {
            "requested": image_status != "not_requested",
            "enabled": image_enabled,
            "status": image_status,
            "prompt": "plan image prompt",
            "url": image_url,
            "error_code": "image_request_failed" if image_status == "failed" else None,
        },
        "warnings": [],
    }


def sample_interview_result():
    questions = []
    answer_drafts = []
    for number in range(1, 6):
        question_key = f"q_{number}"
        questions.append(
            {
                "question_key": question_key,
                "question": f"Django deployment gap question {number}?",
                "intent": "Check whether the candidate can reason about deployment.",
                "related_skill_key": "req_1",
                "related_gap_key": "gap_1",
                "confidence": 0.84,
                "evidence_source_keys": ["ev_1"],
                "evaluation_reason": "諛고룷 寃쏀뿕??源딆씠瑜??뺤씤?섍린 ?꾪븳 吏덈Ц?낅땲??",
            }
        )
        answer_drafts.append(
            {
                "question_key": question_key,
                "draft": "STAR: ?곹솴? 諛고룷媛 ?꾩슂?덉뒿?덈떎. 怨쇱젣???덉젙?붿??듬땲?? ?됰룞? ?먮룞?붾? ?덉뒿?덈떎. 寃곌낵??媛쒖꽑?먯뒿?덈떎.",
                "source_project": "PathFinder",
                "highlight_skill": "Django",
                "related_gap_key": "gap_1",
                "confidence": 0.82,
                "evidence_source_keys": ["ev_1"],
                "evaluation_reason": "?꾨줈?앺듃 寃쏀뿕怨?吏곷Т ?붽뎄???곌껐??遺꾨챸?⑸땲??",
            }
        )
    return {
        "generation_method": "ai",
        "questions": questions,
        "answer_drafts": answer_drafts,
        "warnings": [],
    }


@pytest.mark.django_db
def test_plan_generation_persists_ai_plan_and_sends_no_document_originals(
    api_client,
    completed_analysis,
):
    with patch(
        "apps.analyses.services.AIClient.generate_plan",
        return_value=sample_plan_result(),
    ) as mocked_generate_plan:
        response = api_client.post(
            reverse("analysis-plans", args=[completed_analysis.id]),
            {"generate_image": False},
            format="json",
        )

    assert response.status_code == 201
    payload = mocked_generate_plan.call_args.args[0]
    assert payload["analysis"]["generation_method"] == "ai"
    assert payload["applicant"] is None
    assert payload["job_posting"] is None
    assert "resume_text" not in str(payload)
    assert "cover_letter_text" not in str(payload)

    body = response.json()
    assert body["generation_method"] == "ai"
    assert body["image_generation_status"] == "not_requested"
    assert body["image_url"] is None
    assert body["title"] == "Django API 중심 준비 계획"
    assert len(body["tasks"]) == 12
    assert body["tasks"][0]["related_gap_key"] == "gap_1"
    assert PreparationPlan.objects.count() == 1
    assert PlanTask.objects.count() == 12


@pytest.mark.django_db
def test_repeated_plan_generation_returns_existing_plan_without_ai_call(
    api_client,
    completed_analysis,
):
    plan = PreparationPlan.objects.create(
        analysis=completed_analysis,
        title="Existing plan",
        summary="Existing summary",
        generation_method="ai",
    )
    gap = SkillGap.objects.get(analysis=completed_analysis)
    PlanTask.objects.create(
        plan=plan,
        week_no=1,
        day_no=1,
        title="Existing task",
        description="Already generated",
        related_gap=gap,
    )

    with patch("apps.analyses.services.AIClient.generate_plan") as mocked_generate_plan:
        response = api_client.post(
            reverse("analysis-plans", args=[completed_analysis.id]),
            {"generate_image": True},
            format="json",
        )

    assert response.status_code == 200
    assert mocked_generate_plan.call_count == 0
    assert response.json()["plan_id"] == plan.id
    assert PreparationPlan.objects.count() == 1


@pytest.mark.django_db
def test_plan_generation_in_progress_does_not_call_ai(api_client, completed_analysis):
    with (
        patch("apps.analyses.services.cache.add", return_value=False),
        patch("apps.analyses.services.AIClient.generate_plan") as mocked_generate_plan,
    ):
        response = api_client.post(
            reverse("analysis-plans", args=[completed_analysis.id]),
            {"generate_image": False},
            format="json",
        )

    assert response.status_code == 409
    assert mocked_generate_plan.call_count == 0
    assert response.json()["error"]["code"] == "generation_in_progress"
    assert PreparationPlan.objects.count() == 0


@pytest.mark.django_db
def test_plan_generation_records_server_disabled_image_status(
    api_client,
    completed_analysis,
):
    with patch(
        "apps.analyses.services.AIClient.generate_plan",
        return_value=sample_plan_result(image_status="disabled_server", image_enabled=False),
    ):
        response = api_client.post(
            reverse("analysis-plans", args=[completed_analysis.id]),
            {"generate_image": True},
            format="json",
        )

    assert response.status_code == 201
    body = response.json()
    assert body["image_generation_requested"] is True
    assert body["image_generation_enabled"] is False
    assert body["image_generation_status"] == "disabled"
    assert body["image_url"] is None


@pytest.mark.django_db
def test_image_failure_does_not_fail_plan_generation(api_client, completed_analysis):
    with patch(
        "apps.analyses.services.AIClient.generate_plan",
        return_value=sample_plan_result(image_status="failed", image_enabled=True),
    ):
        response = api_client.post(
            reverse("analysis-plans", args=[completed_analysis.id]),
            {"generate_image": True},
            format="json",
        )

    assert response.status_code == 201
    assert response.json()["image_generation_status"] == "failed"
    assert response.json()["generation_method"] == "ai"
    assert PlanTask.objects.count() == 12


@pytest.mark.django_db
def test_interview_prep_generates_questions_and_answer_drafts_together(
    api_client,
    completed_analysis,
):
    with patch(
        "apps.analyses.services.AIClient.generate_interview_prep",
        return_value=sample_interview_result(),
    ) as mocked_generate_interview:
        response = api_client.post(
            reverse("analysis-interview-prep", args=[completed_analysis.id]),
            {},
            format="json",
        )

    assert response.status_code == 201
    payload = mocked_generate_interview.call_args.args[0]
    assert payload["applicant"]["resume_text"] is None
    assert payload["applicant"]["cover_letter_text"] is None
    assert payload["analysis"]["skill_gaps"][0]["gap_key"] == "gap_1"

    body = response.json()
    assert len(body["questions"]) == 5
    assert len(body["answer_drafts"]) == 5
    assert body["questions"][0]["question_key"] == "q_1"
    assert body["answer_drafts"][0]["question_key"] == "q_1"
    assert InterviewQuestion.objects.count() == 5
    assert AnswerDraft.objects.count() == 5


@pytest.mark.django_db
def test_repeated_interview_prep_returns_existing_data_without_ai_call(
    api_client,
    completed_analysis,
):
    gap = SkillGap.objects.get(analysis=completed_analysis)
    question = InterviewQuestion.objects.create(
        analysis=completed_analysis,
        ai_question_key="q_existing",
        question="Existing question?",
        intent="Existing intent",
        related_skill=gap.skill,
        related_gap=gap,
        evaluation_reason="湲곗〈 吏덈Ц?낅땲??",
        confidence=0.8,
    )
    AnswerDraft.objects.create(
        analysis=completed_analysis,
        question=question,
        draft="STAR: ?곹솴. 怨쇱젣. ?됰룞. 寃곌낵.",
        source_project="PathFinder",
        highlight_skill="Django",
        evaluation_reason="湲곗〈 ?듬??낅땲??",
        confidence=0.8,
        related_gap=gap,
    )

    with patch("apps.analyses.services.AIClient.generate_interview_prep") as mocked_generate:
        response = api_client.post(
            reverse("analysis-interview-prep", args=[completed_analysis.id]),
            {},
            format="json",
        )

    assert response.status_code == 200
    assert mocked_generate.call_count == 0
    assert response.json()["questions"][0]["question_key"] == "q_existing"


@pytest.mark.django_db
def test_interview_generation_in_progress_does_not_call_ai(api_client, completed_analysis):
    with (
        patch("apps.analyses.services.cache.add", return_value=False),
        patch("apps.analyses.services.AIClient.generate_interview_prep") as mocked_generate,
    ):
        response = api_client.post(
            reverse("analysis-interview-prep", args=[completed_analysis.id]),
            {},
            format="json",
        )

    assert response.status_code == 409
    assert mocked_generate.call_count == 0
    assert response.json()["error"]["code"] == "generation_in_progress"
    assert InterviewQuestion.objects.count() == 0
    assert AnswerDraft.objects.count() == 0


@pytest.mark.django_db
@pytest.mark.parametrize("forbidden_field", ["session_key", "user_id", "owner_user_id"])
def test_plan_generation_rejects_internal_fields(api_client, completed_analysis, forbidden_field):
    response = api_client.post(
        reverse("analysis-plans", args=[completed_analysis.id]),
        {forbidden_field: "not-allowed"},
        format="json",
    )

    assert response.status_code == 400
    assert forbidden_field in response.json()


@pytest.mark.django_db
@pytest.mark.parametrize("forbidden_field", ["session_key", "user_id", "owner_user_id"])
def test_interview_prep_rejects_internal_fields(api_client, completed_analysis, forbidden_field):
    response = api_client.post(
        reverse("analysis-interview-prep", args=[completed_analysis.id]),
        {forbidden_field: "not-allowed"},
        format="json",
    )

    assert response.status_code == 400
    assert forbidden_field in response.json()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("status_value", "generation_method", "endpoint_name"),
    [
        ("pending", "", "analysis-plans"),
        ("failed", "", "analysis-plans"),
        ("completed", "", "analysis-plans"),
        ("pending", "", "analysis-interview-prep"),
        ("failed", "", "analysis-interview-prep"),
        ("completed", "", "analysis-interview-prep"),
    ],
)
def test_generation_requires_completed_ai_analysis(
    api_client,
    completed_analysis,
    status_value,
    generation_method,
    endpoint_name,
):
    completed_analysis.status = status_value
    completed_analysis.generation_method = generation_method
    completed_analysis.save(update_fields=["status", "generation_method", "updated_at"])

    with patch("apps.analyses.services.AIClient.generate_plan") as mocked_plan, patch(
        "apps.analyses.services.AIClient.generate_interview_prep"
    ) as mocked_interview:
        response = api_client.post(
            reverse(endpoint_name, args=[completed_analysis.id]),
            {},
            format="json",
        )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "analysis_not_completed"
    assert mocked_plan.call_count == 0
    assert mocked_interview.call_count == 0


@pytest.mark.django_db
def test_user_cannot_access_other_users_generation_outputs(api_client, other_user):
    other_job = JobPosting.objects.create(user=other_user, raw_text="Other posting")
    other_analysis = Analysis.objects.create(
        user=other_user,
        job_posting=other_job,
        status="completed",
        generation_method="ai",
        summary="hidden",
        recommendation="hidden",
    )

    plan_response = api_client.get(reverse("analysis-plans", args=[other_analysis.id]))
    interview_response = api_client.post(
        reverse("analysis-interview-prep", args=[other_analysis.id]),
        {},
        format="json",
    )

    assert plan_response.status_code == 404
    assert interview_response.status_code == 404

