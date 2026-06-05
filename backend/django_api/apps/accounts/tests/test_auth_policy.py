import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import Client
from django.urls import reverse

from apps.accounts.models import UserProfile


User = get_user_model()


@pytest.mark.django_db
def test_google_oauth_api_routes_are_not_available(client):
    login_response = client.get("/api/auth/google/login/")
    callback_response = client.get("/api/auth/google/callback/")

    assert login_response.status_code == 404
    assert callback_response.status_code == 404


@pytest.mark.django_db
def test_allauth_signup_is_not_exposed(client):
    response = client.post(
        "/accounts/signup/",
        {
            "email": "attacker@example.com",
            "password1": "long-enough-password",
            "password2": "long-enough-password",
        },
    )

    assert response.status_code == 404
    assert not User.objects.filter(email="attacker@example.com").exists()


@pytest.mark.django_db
def test_register_creates_service_user_profile_and_session(client):
    response = client.post(
        reverse("auth-register"),
        {
            "email": "candidate@example.com",
            "password": "StrongPass123!",
            "name": "Path Finder",
        },
        content_type="application/json",
    )

    assert response.status_code == 201
    assert response.json()["user"]["email"] == "candidate@example.com"
    assert response.json()["profile"]["email"] == "candidate@example.com"
    assert User.objects.get(email="candidate@example.com").check_password("StrongPass123!")
    assert client.get(reverse("auth-me")).status_code == 200


@pytest.mark.django_db
def test_register_rejects_duplicate_email_case_insensitively(client):
    User.objects.create_user(
        username="existing@example.com",
        email="existing@example.com",
        password="StrongPass123!",
    )

    response = client.post(
        reverse("auth-register"),
        {
            "email": "Existing@Example.com",
            "password": "StrongPass123!",
            "name": "Duplicate",
        },
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "email" in response.json()


@pytest.mark.django_db
def test_register_integrity_error_returns_duplicate_email_response(client, monkeypatch):
    def raise_integrity_error(*args, **kwargs):
        raise IntegrityError("duplicate username")

    monkeypatch.setattr(User.objects, "create_user", raise_integrity_error)

    response = client.post(
        reverse("auth-register"),
        {
            "email": "race@example.com",
            "password": "StrongPass123!",
            "name": "Race",
        },
        content_type="application/json",
    )

    assert response.status_code == 400
    assert response.json()["email"] == ["이미 가입된 이메일입니다."]


@pytest.mark.django_db
def test_register_without_csrf_token_fails():
    client = Client(enforce_csrf_checks=True)

    response = client.post(
        reverse("auth-register"),
        {
            "email": "csrf-register@example.com",
            "password": "StrongPass123!",
            "name": "CSRF Register",
        },
        content_type="application/json",
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_register_with_csrf_token_succeeds():
    client = Client(enforce_csrf_checks=True)
    csrf_response = client.get(reverse("auth-me"))
    csrf_token = csrf_response.cookies["csrftoken"].value

    response = client.post(
        reverse("auth-register"),
        {
            "email": "csrf-register@example.com",
            "password": "StrongPass123!",
            "name": "CSRF Register",
        },
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert response.status_code == 201


@pytest.mark.django_db
def test_login_with_service_credentials_creates_session(client):
    user = User.objects.create_user(
        username="candidate@example.com",
        email="candidate@example.com",
        password="StrongPass123!",
        first_name="Path",
        last_name="Finder",
    )
    UserProfile.objects.create(user=user, email=user.email, name="Path Finder")

    response = client.post(
        reverse("auth-login"),
        {
            "email": "candidate@example.com",
            "password": "StrongPass123!",
        },
        content_type="application/json",
    )

    assert response.status_code == 200
    assert response.json()["user"]["email"] == "candidate@example.com"
    assert client.get(reverse("auth-me")).status_code == 200


@pytest.mark.django_db
def test_login_without_csrf_token_fails():
    user = User.objects.create_user(
        username="csrf-login@example.com",
        email="csrf-login@example.com",
        password="StrongPass123!",
    )
    UserProfile.objects.create(user=user, email=user.email)
    client = Client(enforce_csrf_checks=True)

    response = client.post(
        reverse("auth-login"),
        {
            "email": "csrf-login@example.com",
            "password": "StrongPass123!",
        },
        content_type="application/json",
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_login_with_csrf_token_succeeds():
    user = User.objects.create_user(
        username="csrf-login@example.com",
        email="csrf-login@example.com",
        password="StrongPass123!",
    )
    UserProfile.objects.create(user=user, email=user.email)
    client = Client(enforce_csrf_checks=True)
    csrf_response = client.get(reverse("auth-me"))
    csrf_token = csrf_response.cookies["csrftoken"].value

    response = client.post(
        reverse("auth-login"),
        {
            "email": "csrf-login@example.com",
            "password": "StrongPass123!",
        },
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert response.status_code == 200


@pytest.mark.django_db
def test_login_rejects_invalid_service_credentials(client):
    User.objects.create_user(
        username="candidate@example.com",
        email="candidate@example.com",
        password="StrongPass123!",
    )

    response = client.post(
        reverse("auth-login"),
        {
            "email": "candidate@example.com",
            "password": "wrong-password",
        },
        content_type="application/json",
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "이메일 또는 비밀번호를 확인해 주세요."


@pytest.mark.django_db
def test_auth_me_returns_user_and_profile_summary(client, settings):
    user = User.objects.create_user(
        username="tester",
        email="tester@example.com",
        password="not-used",
        first_name="Path",
        last_name="Finder",
    )
    UserProfile.objects.create(
        user=user,
        email="tester@example.com",
        name="Path Finder",
        tech_stacks=["Python", "Django"],
        resume_text="stored resume",
        document_storage_consented=True,
    )
    client.force_login(user)

    response = client.get(reverse("auth-me"))

    assert response.status_code == 200
    assert response.json()["user"] == {
        "id": user.id,
        "username": "tester",
        "email": "tester@example.com",
        "name": "Path Finder",
    }
    assert response.json()["profile"]["tech_stacks"] == ["Python", "Django"]
    assert response.json()["profile"]["has_resume_text"] is True
    assert response.cookies["csrftoken"].value
    assert "allauth.socialaccount.providers.google" not in settings.INSTALLED_APPS


@pytest.mark.django_db
def test_logout_clears_session(client):
    user = User.objects.create_user(
        username="logout-user",
        email="logout-user@example.com",
        password="not-used",
    )
    UserProfile.objects.create(
        user=user,
        email=user.email,
    )
    client.force_login(user)

    response = client.post(reverse("auth-logout"))

    assert response.status_code == 204
    follow_up = client.get(reverse("auth-me"))
    assert follow_up.status_code == 401

