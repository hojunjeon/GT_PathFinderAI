import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured


BASE_DIR = Path(__file__).resolve().parent.parent


def _env_value(*names, default=""):
    for name in names:
        value = os.getenv(name)
        if value is not None:
            return value
    return default


def _env_bool(*names, default="false"):
    value = _env_value(*names, default=default).strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    env_names = ", ".join(names) if names else "value"
    raise ImproperlyConfigured(f"Invalid boolean value for {env_names}: {value!r}")


def _env_csv(*names, default=""):
    return [value.strip() for value in _env_value(*names, default=default).split(",") if value.strip()]


SECRET_KEY = _env_value("SECRET_KEY", "DJANGO_SECRET_KEY", default="dev-insecure-change-me")
DEBUG = _env_bool("DEBUG", "DJANGO_DEBUG", default="true")
if not DEBUG and SECRET_KEY in {"", "dev-insecure-change-me"}:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set outside debug mode.")
ALLOWED_HOSTS = _env_csv(
    "ALLOWED_HOSTS",
    "DJANGO_ALLOWED_HOSTS",
    default="localhost,127.0.0.1,testserver",
)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "apps.core",
    "apps.accounts",
    "apps.jobs",
    "apps.analyses",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "pathfinder.urls"
SITE_ID = 1

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

WSGI_APPLICATION = "pathfinder.wsgi.application"
ASGI_APPLICATION = "pathfinder.asgi.application"

DATABASES = {
    "default": dj_database_url.parse(
        os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'db.sqlite3').as_posix()}"),
        conn_max_age=600,
    )
}

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
]

LANGUAGE_CODE = "ko-kr"
TIME_ZONE = "Asia/Seoul"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}

_FRONTEND_URL_OVERRIDE = os.getenv("FRONTEND_URL") or os.getenv("DJANGO_FRONTEND_URL")
FRONTEND_URL = _FRONTEND_URL_OVERRIDE or "http://localhost:5173"
FASTAPI_BASE_URL = os.getenv("FASTAPI_BASE_URL", "http://localhost:8001")
AI_SERVICE_TOKEN = os.getenv("AI_SERVICE_TOKEN", "dev-ai-service-token")
ENABLE_IMAGE_GENERATION = _env_bool("ENABLE_IMAGE_GENERATION")
ENABLE_DJANGO_ADMIN = _env_bool("ENABLE_DJANGO_ADMIN")
MAX_JOB_TEXT_CHARS = int(os.getenv("MAX_JOB_TEXT_CHARS", "30000"))
MAX_RESUME_TEXT_CHARS = int(os.getenv("MAX_RESUME_TEXT_CHARS", "20000"))
MAX_COVER_LETTER_TEXT_CHARS = int(os.getenv("MAX_COVER_LETTER_TEXT_CHARS", "20000"))
MAX_PROJECT_EXPERIENCES = int(os.getenv("MAX_PROJECT_EXPERIENCES", "10"))
AI_RATE_LIMIT_PER_MINUTE = int(os.getenv("AI_RATE_LIMIT_PER_MINUTE", "10"))
AI_PROVIDER_CIRCUIT_FAILURE_THRESHOLD = int(
    os.getenv("AI_PROVIDER_CIRCUIT_FAILURE_THRESHOLD", "3")
)
AI_PROVIDER_CIRCUIT_WINDOW_SECONDS = int(
    os.getenv("AI_PROVIDER_CIRCUIT_WINDOW_SECONDS", "300")
)
AI_PROVIDER_CIRCUIT_COOLDOWN_SECONDS = int(
    os.getenv("AI_PROVIDER_CIRCUIT_COOLDOWN_SECONDS", "120")
)
DOCUMENT_CONSENT_VERSION = os.getenv("DOCUMENT_CONSENT_VERSION", "2026-05-31.v1")
CACHE_URL = os.getenv("CACHE_URL", "")

if CACHE_URL:
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": CACHE_URL,
            "OPTIONS": {
                "CLIENT_CLASS": "django_redis.client.DefaultClient",
            },
        }
    }
else:
    if not DEBUG:
        raise ImproperlyConfigured(
            "CACHE_URL must be set outside debug mode for shared AI rate limits, "
            "generation locks, and provider cooldowns."
        )
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "pathfinder-dev-cache",
        }
    }

_DEV_FRONTEND_ORIGINS = ",".join(
    dict.fromkeys(
        [
            FRONTEND_URL,
            *([] if _FRONTEND_URL_OVERRIDE else ["http://127.0.0.1:5173"]),
        ]
    )
)

CORS_ALLOWED_ORIGINS = _env_csv(
    "CORS_ALLOWED_ORIGINS",
    "DJANGO_CORS_ALLOWED_ORIGINS",
    default=_DEV_FRONTEND_ORIGINS,
)
CSRF_TRUSTED_ORIGINS = _env_csv(
    "CSRF_TRUSTED_ORIGINS",
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    default=_DEV_FRONTEND_ORIGINS,
)
CORS_ALLOW_CREDENTIALS = True

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
_SECURE_COOKIE_DEFAULT = "false" if DEBUG else "true"
SESSION_COOKIE_SECURE = _env_bool(
    "SESSION_COOKIE_SECURE",
    "DJANGO_SESSION_COOKIE_SECURE",
    default=_SECURE_COOKIE_DEFAULT,
)
CSRF_COOKIE_SECURE = _env_bool(
    "CSRF_COOKIE_SECURE",
    "DJANGO_CSRF_COOKIE_SECURE",
    default=_SECURE_COOKIE_DEFAULT,
)
