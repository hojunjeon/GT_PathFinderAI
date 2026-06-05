import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import UserProfile


User = get_user_model()


@pytest.fixture
def user():
    user = User.objects.create_user(
        username="profile-user",
        email="profile-user@example.com",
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
def test_profile_document_save_without_consent_returns_400(api_client, user):
    response = api_client.patch(
        reverse("profile-detail"),
        {"resume_text": "resume original"},
        format="json",
    )

    assert response.status_code == 400
    assert "document_storage_consented" in response.json()
    profile = UserProfile.objects.get(user=user)
    assert profile.resume_text == ""
    assert profile.document_storage_consented is False


@pytest.mark.django_db
def test_profile_document_save_with_consent_stores_timestamp_and_version(api_client, user):
    response = api_client.patch(
        reverse("profile-detail"),
        {
            "resume_text": "resume original",
            "cover_letter_text": "cover letter original",
            "document_storage_consented": True,
        },
        format="json",
    )

    assert response.status_code == 200
    profile = UserProfile.objects.get(user=user)
    assert profile.resume_text == "resume original"
    assert profile.cover_letter_text == "cover letter original"
    assert profile.document_storage_consented is True
    assert profile.document_storage_consented_at is not None
    assert profile.document_storage_consent_version == settings.DOCUMENT_CONSENT_VERSION
    assert profile.documents_deleted_at is None


@pytest.mark.django_db
def test_profile_detail_returns_document_originals_for_editing(api_client, user):
    profile = user.profile
    profile.resume_text = "stored resume original"
    profile.cover_letter_text = "stored cover letter original"
    profile.document_storage_consented = True
    profile.document_storage_consent_version = settings.DOCUMENT_CONSENT_VERSION
    profile.save()

    response = api_client.get(reverse("profile-detail"))

    assert response.status_code == 200
    data = response.json()
    assert data["resume_text"] == "stored resume original"
    assert data["cover_letter_text"] == "stored cover letter original"


@pytest.mark.django_db
def test_profile_document_update_with_consent_overwrites_existing_originals(api_client, user):
    profile = user.profile
    profile.resume_text = "previous resume original"
    profile.cover_letter_text = "previous cover letter original"
    profile.document_storage_consented = True
    profile.document_storage_consent_version = settings.DOCUMENT_CONSENT_VERSION
    profile.save()

    response = api_client.patch(
        reverse("profile-detail"),
        {
            "resume_text": "edited resume original",
            "cover_letter_text": "edited cover letter original",
            "document_storage_consented": True,
        },
        format="json",
    )

    assert response.status_code == 200
    profile = UserProfile.objects.get(user=user)
    assert profile.resume_text == "edited resume original"
    assert profile.cover_letter_text == "edited cover letter original"


@pytest.mark.django_db
def test_profile_document_consent_version_is_server_managed(api_client, user):
    response = api_client.patch(
        reverse("profile-detail"),
        {
            "resume_text": "resume original",
            "document_storage_consented": True,
            "document_storage_consent_version": "forged-version",
        },
        format="json",
    )

    assert response.status_code == 200
    profile = UserProfile.objects.get(user=user)
    assert profile.document_storage_consent_version == settings.DOCUMENT_CONSENT_VERSION


@pytest.mark.django_db
def test_profile_document_update_requires_explicit_consent_even_after_prior_consent(api_client, user):
    profile = user.profile
    profile.resume_text = "previous resume original"
    profile.document_storage_consented = True
    profile.document_storage_consent_version = settings.DOCUMENT_CONSENT_VERSION
    profile.save()

    response = api_client.patch(
        reverse("profile-detail"),
        {"resume_text": "new resume original"},
        format="json",
    )

    assert response.status_code == 400
    assert "document_storage_consented" in response.json()
    profile = UserProfile.objects.get(user=user)
    assert profile.resume_text == "previous resume original"


@pytest.mark.django_db
def test_profile_patch_cannot_clear_all_documents_without_delete_endpoint(api_client, user):
    profile = user.profile
    profile.resume_text = "previous resume original"
    profile.cover_letter_text = "previous cover letter original"
    profile.document_storage_consented = True
    profile.document_storage_consent_version = settings.DOCUMENT_CONSENT_VERSION
    profile.save()

    response = api_client.patch(
        reverse("profile-detail"),
        {"resume_text": "", "cover_letter_text": ""},
        format="json",
    )

    assert response.status_code == 400
    assert "document_storage_consented" in response.json()
    profile = UserProfile.objects.get(user=user)
    assert profile.resume_text == "previous resume original"
    assert profile.cover_letter_text == "previous cover letter original"
    assert profile.document_storage_consented is True


@pytest.mark.django_db
def test_profile_consent_cannot_be_enabled_without_storing_documents(api_client, user):
    response = api_client.patch(
        reverse("profile-detail"),
        {"document_storage_consented": True},
        format="json",
    )

    assert response.status_code == 400
    assert "document_storage_consented" in response.json()
    profile = UserProfile.objects.get(user=user)
    assert profile.document_storage_consented is False
    assert profile.document_storage_consented_at is None
    assert profile.document_storage_consent_version is None


@pytest.mark.django_db
def test_delete_documents_clears_originals_and_consent(api_client, user):
    profile = user.profile
    profile.resume_text = "resume original"
    profile.cover_letter_text = "cover letter original"
    profile.document_storage_consented = True
    profile.document_storage_consent_version = settings.DOCUMENT_CONSENT_VERSION
    profile.save()

    response = api_client.delete(reverse("profile-documents"))

    assert response.status_code == 204
    profile = UserProfile.objects.get(user=user)
    assert profile.resume_text == ""
    assert profile.cover_letter_text == ""
    assert profile.document_storage_consented is False
    assert profile.document_storage_consented_at is None
    assert profile.document_storage_consent_version is None
    assert profile.documents_deleted_at is not None


@pytest.mark.django_db
def test_mutating_profile_request_without_csrf_fails(user):
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)

    response = client.patch(
        reverse("profile-detail"),
        data='{"career_level": "junior"}',
        content_type="application/json",
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_profile_patch_with_csrf_succeeds(user):
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    profile_response = client.get(reverse("profile-detail"))
    csrf_token = profile_response.cookies["csrftoken"].value

    response = client.patch(
        reverse("profile-detail"),
        data='{"career_level": "junior", "preferred_process_types": ["interview"]}',
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert response.status_code == 200
    profile = UserProfile.objects.get(user=user)
    assert profile.career_level == "junior"
    assert profile.preferred_process_types == ["interview"]


@pytest.mark.django_db
def test_profile_responses_filter_existing_invalid_process_types(api_client, user):
    profile = user.profile
    profile.preferred_process_types = ["zv", "interview"]
    profile.save(update_fields=["preferred_process_types"])

    detail_response = api_client.get(reverse("profile-detail"))
    me_response = api_client.get(reverse("auth-me"))

    assert detail_response.status_code == 200
    assert detail_response.json()["preferred_process_types"] == ["interview"]
    assert me_response.status_code == 200
    assert me_response.json()["profile"]["preferred_process_types"] == ["interview"]


@pytest.mark.django_db
def test_profile_patch_rejects_invalid_process_types(api_client):
    response = api_client.patch(
        reverse("profile-detail"),
        {"preferred_process_types": ["zv", "interview"]},
        format="json",
    )

    assert response.status_code == 400
    assert "preferred_process_types" in response.json()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("field_name", "value"),
    [
        ("tech_stacks", "python"),
        ("project_experiences", {"name": "project"}),
        ("desired_roles", "backend"),
        ("desired_companies", {"name": "company"}),
        ("desired_industries", "finance"),
        ("preferred_process_types", {"stage": "interview"}),
    ],
)
def test_list_profile_fields_reject_non_lists(api_client, field_name, value):
    response = api_client.patch(
        reverse("profile-detail"),
        {field_name: value},
        format="json",
    )

    assert response.status_code == 400
    assert field_name in response.json()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("method_name", "url_name", "payload"),
    [
        ("get", "profile-detail", None),
        ("patch", "profile-detail", '{"career_level": "junior"}'),
        ("delete", "profile-documents", None),
    ],
)
def test_profile_endpoints_require_authentication(method_name, url_name, payload):
    client = Client()
    request = getattr(client, method_name)
    kwargs = {}
    if payload is not None:
        kwargs = {"data": payload, "content_type": "application/json"}

    response = request(reverse(url_name), **kwargs)

    assert response.status_code == 401


@pytest.mark.django_db
def test_logout_without_csrf_fails(user):
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)

    response = client.post(reverse("auth-logout"))

    assert response.status_code == 403


@pytest.mark.django_db
def test_delete_documents_without_csrf_fails(user):
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)

    response = client.delete(reverse("profile-documents"))

    assert response.status_code == 403

