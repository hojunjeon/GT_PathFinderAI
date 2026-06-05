import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import reverse

from apps.accounts.models import UserProfile


User = get_user_model()


@pytest.mark.django_db
def test_bootstrap_admin_user_creates_superuser_and_can_use_service_session(client):
    call_command(
        "bootstrap_admin_user",
        username="admin",
        email="admin@pathfinder.local",
        password="Admin1234!",
    )

    admin = User.objects.get(username="admin")

    assert admin.is_staff is True
    assert admin.is_superuser is True
    assert admin.check_password("Admin1234!")
    assert not UserProfile.objects.filter(user=admin).exists()

    client.force_login(admin)
    response = client.get(reverse("auth-me"))

    assert response.status_code == 200
    assert response.json()["user"]["email"] == "admin@pathfinder.local"
    assert UserProfile.objects.filter(user=admin, email="admin@pathfinder.local").exists()


@pytest.mark.django_db
def test_bootstrap_admin_user_is_idempotent():
    call_command(
        "bootstrap_admin_user",
        username="admin",
        email="admin@pathfinder.local",
        password="Admin1234!",
    )
    call_command(
        "bootstrap_admin_user",
        username="admin",
        email="admin@pathfinder.local",
        password="Admin1234!",
    )

    assert User.objects.filter(username="admin").count() == 1


@pytest.mark.django_db
def test_bootstrap_admin_user_updates_existing_password():
    call_command(
        "bootstrap_admin_user",
        username="admin",
        email="admin@pathfinder.local",
        password="OldAdmin123!",
    )
    call_command(
        "bootstrap_admin_user",
        username="admin",
        email="admin@pathfinder.local",
        password="NewAdmin123!",
    )

    admin = User.objects.get(username="admin")
    assert admin.check_password("NewAdmin123!")


@pytest.mark.django_db
def test_bootstrap_admin_user_requires_explicit_password(monkeypatch):
    monkeypatch.delenv("DJANGO_SUPERUSER_PASSWORD", raising=False)

    with pytest.raises(CommandError):
        call_command(
            "bootstrap_admin_user",
            username="admin",
            email="admin@pathfinder.local",
        )
