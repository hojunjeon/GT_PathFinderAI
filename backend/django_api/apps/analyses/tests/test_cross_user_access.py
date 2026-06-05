import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import UserProfile
from apps.analyses.models import Analysis
from apps.jobs.models import JobPosting


User = get_user_model()


@pytest.fixture
def user():
    user = User.objects.create_user(
        username="analysis-owner",
        email="analysis-owner@example.com",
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
        username="analysis-other",
        email="analysis-other@example.com",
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


def create_analysis(*, user, job_posting, summary):
    return Analysis.objects.create(
        user=user,
        job_posting=job_posting,
        status="completed",
        generation_method="ai",
        summary=summary,
        recommendation=f"{summary} recommendation",
    )


@pytest.mark.django_db
def test_analysis_list_only_returns_current_users_analyses_newest_first(api_client, user, other_user):
    own_job = JobPosting.objects.create(user=user, raw_text="own job posting")
    other_job = JobPosting.objects.create(user=other_user, raw_text="other job posting")
    older = create_analysis(user=user, job_posting=own_job, summary="older summary")
    newer = create_analysis(user=user, job_posting=own_job, summary="newer summary")
    create_analysis(user=other_user, job_posting=other_job, summary="hidden summary")

    response = api_client.get(reverse("analysis-list"))

    assert response.status_code == 200
    assert [item["analysis_id"] for item in response.json()] == [newer.id, older.id]
    assert all(item["summary"] != "hidden summary" for item in response.json())


@pytest.mark.django_db
def test_user_cannot_fetch_other_users_analysis_detail(api_client, user, other_user):
    own_job = JobPosting.objects.create(user=user, raw_text="own job posting")
    other_job = JobPosting.objects.create(user=other_user, raw_text="other job posting")
    own_analysis = create_analysis(user=user, job_posting=own_job, summary="visible summary")
    other_analysis = create_analysis(user=other_user, job_posting=other_job, summary="hidden summary")

    own_response = api_client.get(reverse("analysis-detail", args=[own_analysis.id]))
    hidden_response = api_client.get(reverse("analysis-detail", args=[other_analysis.id]))

    assert own_response.status_code == 200
    assert own_response.json()["analysis_id"] == own_analysis.id
    assert own_response.json()["job_posting"] == {
        "id": own_job.id,
        "raw_text": "own job posting",
        "created_at": own_response.json()["job_posting"]["created_at"],
        "updated_at": own_response.json()["job_posting"]["updated_at"],
    }
    assert hidden_response.status_code == 404

