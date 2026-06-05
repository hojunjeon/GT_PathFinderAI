import importlib.util
from pathlib import Path

import pytest
from django.core.exceptions import ImproperlyConfigured


SETTINGS_PATH = Path(__file__).resolve().parents[3] / "pathfinder" / "settings.py"
SETTINGS_ENV_VARS = [
    "SECRET_KEY",
    "DJANGO_SECRET_KEY",
    "DEBUG",
    "DJANGO_DEBUG",
    "ALLOWED_HOSTS",
    "DJANGO_ALLOWED_HOSTS",
    "DATABASE_URL",
    "FRONTEND_URL",
    "DJANGO_FRONTEND_URL",
    "FASTAPI_BASE_URL",
    "ENABLE_IMAGE_GENERATION",
    "MAX_JOB_TEXT_CHARS",
    "MAX_RESUME_TEXT_CHARS",
    "MAX_COVER_LETTER_TEXT_CHARS",
    "MAX_PROJECT_EXPERIENCES",
    "AI_RATE_LIMIT_PER_MINUTE",
    "DOCUMENT_CONSENT_VERSION",
    "CACHE_URL",
    "CORS_ALLOWED_ORIGINS",
    "DJANGO_CORS_ALLOWED_ORIGINS",
    "CSRF_TRUSTED_ORIGINS",
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "SESSION_COOKIE_SECURE",
    "DJANGO_SESSION_COOKIE_SECURE",
    "CSRF_COOKIE_SECURE",
    "DJANGO_CSRF_COOKIE_SECURE",
]


def reset_settings_env(monkeypatch):
    for env_var in SETTINGS_ENV_VARS:
        monkeypatch.delenv(env_var, raising=False)


def load_settings_module(monkeypatch, **env_overrides):
    reset_settings_env(monkeypatch)
    for env_var, env_value in env_overrides.items():
        monkeypatch.setenv(env_var, env_value)

    spec = importlib.util.spec_from_file_location("test_pathfinder_settings", SETTINGS_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_settings_honor_standard_env_names(monkeypatch):
    settings_module = load_settings_module(
        monkeypatch,
        SECRET_KEY="test-secret-key",
        DEBUG="true",
        ALLOWED_HOSTS="example.com",
    )

    assert settings_module.SECRET_KEY == "test-secret-key"
    assert settings_module.DEBUG is True
    assert settings_module.ALLOWED_HOSTS == ["example.com"]


def test_frontend_url_is_default_for_cors_and_csrf(monkeypatch):
    settings_module = load_settings_module(
        monkeypatch,
        FRONTEND_URL="https://frontend.example.com",
    )

    assert settings_module.CORS_ALLOWED_ORIGINS == ["https://frontend.example.com"]
    assert settings_module.CSRF_TRUSTED_ORIGINS == ["https://frontend.example.com"]


def test_debug_accepts_numeric_true(monkeypatch):
    settings_module = load_settings_module(monkeypatch, DEBUG="1")

    assert settings_module.DEBUG is True


def test_invalid_boolean_env_raises(monkeypatch):
    with pytest.raises(ImproperlyConfigured):
        load_settings_module(monkeypatch, DEBUG="sometimes")


def test_settings_reject_dev_secret_outside_debug(monkeypatch):
    with pytest.raises(ImproperlyConfigured):
        load_settings_module(monkeypatch, DJANGO_DEBUG="false")


def test_secure_cookies_default_to_debug_mode(monkeypatch):
    production_settings = load_settings_module(
        monkeypatch,
        DJANGO_SECRET_KEY="test-secret-key",
        DJANGO_DEBUG="false",
        CACHE_URL="redis://cache.example.test:6379/1",
    )

    assert production_settings.SESSION_COOKIE_SECURE is True
    assert production_settings.CSRF_COOKIE_SECURE is True

    debug_settings = load_settings_module(
        monkeypatch,
        DJANGO_SECRET_KEY="test-secret-key",
        DJANGO_DEBUG="true",
    )

    assert debug_settings.SESSION_COOKIE_SECURE is False
    assert debug_settings.CSRF_COOKIE_SECURE is False


def test_production_requires_shared_cache_for_ai_guardrails(monkeypatch):
    with pytest.raises(ImproperlyConfigured):
        load_settings_module(
            monkeypatch,
            DJANGO_SECRET_KEY="test-secret-key",
            DJANGO_DEBUG="false",
            AI_RATE_LIMIT_PER_MINUTE="10",
        )


def test_production_requires_shared_cache_even_when_ai_rate_limit_disabled(monkeypatch):
    with pytest.raises(ImproperlyConfigured):
        load_settings_module(
            monkeypatch,
            DJANGO_SECRET_KEY="test-secret-key",
            DJANGO_DEBUG="false",
            AI_RATE_LIMIT_PER_MINUTE="0",
        )
