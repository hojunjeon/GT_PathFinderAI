import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import UserProfile
from apps.jobs.models import JobPosting


User = get_user_model()


@pytest.fixture
def user():
    user = User.objects.create_user(
        username="jobs-user",
        email="jobs-user@example.com",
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
        username="other-jobs-user",
        email="other-jobs-user@example.com",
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


@pytest.mark.django_db
def test_job_postings_list_requires_authentication():
    response = Client().get(reverse("job-posting-list"))

    assert response.status_code == 401


@pytest.mark.django_db
def test_create_job_posting_without_raw_text_returns_400(api_client):
    response = api_client.post(
        reverse("job-posting-list"),
        {},
        format="json",
    )

    assert response.status_code == 400
    assert "raw_text" in response.json()
    assert JobPosting.objects.count() == 0


@pytest.mark.django_db
def test_create_job_posting_with_raw_text_persists_only_analysis_input(api_client):
    response = api_client.post(
        reverse("job-posting-list"),
        {
            "raw_text": "담당업무: Django API 개발\n자격요건: PostgreSQL 운영 경험",
        },
        format="json",
    )

    assert response.status_code == 201
    job = JobPosting.objects.get()
    assert job.raw_text == "담당업무: Django API 개발\n자격요건: PostgreSQL 운영 경험"
    assert not hasattr(job, "company_name")
    assert not hasattr(job, "job_title")
    assert not hasattr(job, "source_url")


@pytest.mark.django_db
@pytest.mark.parametrize("metadata_field", ["company_name", "job_title", "source_url"])
def test_create_job_posting_rejects_metadata_fields_that_do_not_drive_analysis(api_client, metadata_field):
    response = api_client.post(
        reverse("job-posting-list"),
        {
            metadata_field: "https://example.com/jobs/backend" if metadata_field == "source_url" else "ACME",
            "raw_text": "담당업무: Django API 개발",
        },
        format="json",
    )

    assert response.status_code == 400
    assert metadata_field in response.json()
    assert JobPosting.objects.count() == 0


@pytest.mark.django_db
@pytest.mark.parametrize(
    "owner_override",
    [
        "user",
        "user_id",
        "owner_user_id",
        "session_key",
    ],
)
def test_create_job_posting_rejects_owner_and_internal_fields(api_client, other_user, owner_override):
    response = api_client.post(
        reverse("job-posting-list"),
        {
            owner_override: other_user.id,
            "raw_text": "Build and maintain Django APIs.",
        },
        format="json",
    )

    assert response.status_code == 400
    assert owner_override in response.json()
    assert JobPosting.objects.count() == 0


@pytest.mark.django_db
def test_create_job_posting_without_csrf_fails(user):
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)

    response = client.post(
        reverse("job-posting-list"),
        data='{"raw_text": "Build and maintain Django APIs."}',
        content_type="application/json",
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_create_job_posting_with_csrf_succeeds(user):
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    csrf_response = client.get(reverse("auth-me"))
    csrf_token = csrf_response.cookies["csrftoken"].value

    response = client.post(
        reverse("job-posting-list"),
        data='{"raw_text": "Build and maintain Django APIs."}',
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert response.status_code == 201
    assert JobPosting.objects.get().user == user


@pytest.mark.django_db
def test_create_job_posting_rejects_oversized_raw_text(api_client, settings):
    settings.MAX_JOB_TEXT_CHARS = 20

    response = api_client.post(
        reverse("job-posting-list"),
        {"raw_text": "x" * 21},
        format="json",
    )

    assert response.status_code == 400
    assert "raw_text" in response.json()


@pytest.mark.django_db
def test_create_job_posting_accepts_maximum_supported_raw_text(api_client, settings):
    settings.MAX_JOB_TEXT_CHARS = 20

    response = api_client.post(
        reverse("job-posting-list"),
        {"raw_text": "x" * 20},
        format="json",
    )

    assert response.status_code == 201
    assert JobPosting.objects.get().raw_text == "x" * 20


@pytest.mark.django_db
def test_model_save_rejects_oversized_raw_text(user, settings):
    settings.MAX_JOB_TEXT_CHARS = 20

    with pytest.raises(ValidationError):
        JobPosting.objects.create(user=user, raw_text="x" * 21)


@pytest.mark.django_db
def test_job_postings_list_only_returns_current_users_jobs(api_client, user, other_user):
    own_job = JobPosting.objects.create(
        user=user,
        raw_text="Own posting",
    )
    JobPosting.objects.create(
        user=other_user,
        raw_text="Other posting",
    )

    response = api_client.get(reverse("job-posting-list"))

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": own_job.id,
            "raw_text": "Own posting",
            "created_at": response.json()[0]["created_at"],
            "updated_at": response.json()[0]["updated_at"],
        }
    ]

