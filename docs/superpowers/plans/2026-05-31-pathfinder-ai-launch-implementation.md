# PathFinder AI Launch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a launch-ready PathFinder AI service with Vue frontend, Django API server, FastAPI AI backend, Google OAuth Gmail-only login, GMS-backed AI analysis, user-owned data, consented document storage, and verified local startup.

**Architecture:** Vue calls only Django. Django owns auth, CSRF, user authorization, persistence, and orchestration. FastAPI is a stateless internal AI service that validates structured GMS responses and never touches the database.

**Tech Stack:** Vue 3 + Vite + TypeScript + Pinia, Django 5 + Django REST Framework + django-allauth + django-cors-headers, FastAPI + Pydantic v2 + httpx, PostgreSQL, Docker Compose, pytest, Vitest, Playwright.

---

## File Structure

Create these top-level units:

- `docker-compose.yml`: local orchestration for frontend, Django, FastAPI, PostgreSQL.
- `.env.example`: all required environment variables with safe defaults and no secrets.
- `README.md`: local startup, OAuth setup, GMS setup, tests, and launch notes.
- `backend/django_api/`: Django project and apps.
- `backend/django_api/apps/accounts/`: Google OAuth user/profile and document consent.
- `backend/django_api/apps/core/`: shared settings, health, ownership helpers, audit logging.
- `backend/django_api/apps/jobs/`: user-owned job postings.
- `backend/django_api/apps/analyses/`: analysis snapshots, persisted AI outputs, plans, interview prep.
- `backend/ai_service/`: FastAPI service, GMS client, schemas, operation prompts, validation.
- `frontend/`: Vue app, authenticated workspace UI, API client.
- `tests/e2e/`: Playwright smoke flows.

Use PostgreSQL in Docker Compose. Use SQLite only for small isolated Django tests if it speeds up unit testing.

## Task 1: Repository Scaffold and Runtime Contracts

**Files:**
- Create: `.gitignore`
- Create: `.env.example`
- Create: `docker-compose.yml`
- Create: `README.md`
- Create: `backend/django_api/requirements.txt`
- Create: `backend/ai_service/requirements.txt`
- Create: `frontend/package.json`

- [ ] **Step 1: Add repository ignore rules**

Create `.gitignore`:

```gitignore
.env
.venv/
venv/
__pycache__/
*.pyc
.pytest_cache/
.coverage
htmlcov/
node_modules/
dist/
.vite/
*.sqlite3
media/
staticfiles/
.playwright/
test-results/
```

- [ ] **Step 2: Add environment template**

Create `.env.example`:

```env
POSTGRES_DB=pathfinder
POSTGRES_USER=pathfinder
POSTGRES_PASSWORD=pathfinder
DATABASE_URL=postgres://pathfinder:pathfinder@db:5432/pathfinder

DJANGO_SECRET_KEY=dev-insecure-change-me
DJANGO_DEBUG=true
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,django
DJANGO_CSRF_TRUSTED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
DJANGO_CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
DJANGO_FRONTEND_URL=http://localhost:5173

GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=

FASTAPI_BASE_URL=http://ai:8001
GMS_KEY=
TEXT_MODEL=gpt-5-nano
ENABLE_IMAGE_GENERATION=false

VITE_API_BASE_URL=http://localhost:8080
```

- [ ] **Step 3: Add Docker Compose**

Create `docker-compose.yml`:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: ${POSTGRES_DB:-pathfinder}
      POSTGRES_USER: ${POSTGRES_USER:-pathfinder}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-pathfinder}
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-pathfinder}"]
      interval: 5s
      timeout: 5s
      retries: 10

  ai:
    build:
      context: ./backend/ai_service
    environment:
      GMS_KEY: ${GMS_KEY:-}
      TEXT_MODEL: ${TEXT_MODEL:-gpt-5-nano}
      ENABLE_IMAGE_GENERATION: ${ENABLE_IMAGE_GENERATION:-false}
    ports:
      - "8001:8001"
    command: uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload

  django:
    build:
      context: ./backend/django_api
    env_file:
      - .env
    environment:
      DATABASE_URL: ${DATABASE_URL:-postgres://pathfinder:pathfinder@db:5432/pathfinder}
      FASTAPI_BASE_URL: ${FASTAPI_BASE_URL:-http://ai:8001}
    ports:
      - "8080:8080"
    depends_on:
      db:
        condition: service_healthy
      ai:
        condition: service_started
    command: sh -c "python manage.py migrate && python manage.py runserver 0.0.0.0:8080"

  frontend:
    build:
      context: ./frontend
    environment:
      VITE_API_BASE_URL: ${VITE_API_BASE_URL:-http://localhost:8080}
    ports:
      - "5173:5173"
    depends_on:
      - django
    command: npm run dev -- --host 0.0.0.0

volumes:
  pgdata:
```

- [ ] **Step 4: Add dependency manifests**

Create `backend/django_api/requirements.txt`:

```txt
Django==5.0.6
djangorestframework==3.15.1
django-allauth==0.63.3
django-cors-headers==4.3.1
dj-database-url==2.2.0
psycopg[binary]==3.1.19
httpx==0.27.0
python-dotenv==1.0.1
pytest==8.2.1
pytest-django==4.8.0
responses==0.25.0
```

Create `backend/ai_service/requirements.txt`:

```txt
fastapi==0.111.0
uvicorn[standard]==0.29.0
httpx==0.27.0
pydantic==2.7.1
pydantic-settings==2.2.1
pytest==8.2.1
respx==0.21.1
```

Create `frontend/package.json`:

```json
{
  "name": "pathfinder-ai-frontend",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vue-tsc --noEmit && vite build",
    "test": "vitest run",
    "preview": "vite preview"
  },
  "dependencies": {
    "@vitejs/plugin-vue": "^5.0.4",
    "lucide-vue-next": "^0.468.0",
    "pinia": "^2.1.7",
    "vue": "^3.4.27",
    "vue-router": "^4.3.2"
  },
  "devDependencies": {
    "@vue/test-utils": "^2.4.6",
    "typescript": "^5.4.5",
    "vite": "^5.2.11",
    "vitest": "^1.6.0",
    "vue-tsc": "^2.0.19"
  }
}
```

- [ ] **Step 5: Add README startup contract**

Create `README.md` with:

```markdown
# PathFinder AI

Launch-oriented local stack:

- Vue frontend: http://localhost:5173
- Django API: http://localhost:8080
- FastAPI AI service: http://localhost:8001
- PostgreSQL: localhost:5432

## Setup

1. Copy `.env.example` to `.env`.
2. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` for Google OAuth.
3. Set `GMS_KEY` for AI features.
4. Run `docker compose up --build`.

The app starts without `GMS_KEY`, but AI endpoints return a clear configuration error until `GMS_KEY` is set.

## Security Model

Vue calls only Django. Django owns authentication, CSRF, authorization, and database writes. FastAPI is internal and stateless. GMS keys are never exposed to the browser.

## Tests

Run Django tests:

```bash
cd backend/django_api
pytest
```

Run FastAPI tests:

```bash
cd backend/ai_service
pytest
```

Run frontend tests:

```bash
cd frontend
npm test
```
```

- [ ] **Step 6: Verify manifest files exist**

Run: `Get-ChildItem -Recurse -File | Select-Object -ExpandProperty FullName`

Expected: all files listed in Task 1 exist.

## Task 2: Django Project Foundation

**Files:**
- Create: `backend/django_api/Dockerfile`
- Create: `backend/django_api/manage.py`
- Create: `backend/django_api/pathfinder/settings.py`
- Create: `backend/django_api/pathfinder/urls.py`
- Create: `backend/django_api/pathfinder/wsgi.py`
- Create: `backend/django_api/pathfinder/asgi.py`
- Create: `backend/django_api/apps/core/views.py`
- Create: `backend/django_api/apps/core/urls.py`
- Create: `backend/django_api/pytest.ini`
- Test: `backend/django_api/apps/core/tests/test_health.py`

- [ ] **Step 1: Write failing health test**

Create `backend/django_api/apps/core/tests/test_health.py`:

```python
import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_health_endpoint(client):
    response = client.get(reverse("health"))
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 2: Add Django foundation**

Create `backend/django_api/Dockerfile`:

```dockerfile
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
EXPOSE 8080
```

Create `backend/django_api/manage.py`:

```python
#!/usr/bin/env python
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "pathfinder.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
```

Create `backend/django_api/pathfinder/settings.py` with installed apps for Django, DRF, allauth, corsheaders, and local apps:

```python
from pathlib import Path
import os

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-insecure-change-me")
DEBUG = os.getenv("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = [h for h in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sites",
    "rest_framework",
    "corsheaders",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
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
    "allauth.account.middleware.AccountMiddleware",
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
        os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
        conn_max_age=600,
    )
}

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

CORS_ALLOWED_ORIGINS = [o for o in os.getenv("DJANGO_CORS_ALLOWED_ORIGINS", "").split(",") if o]
CSRF_TRUSTED_ORIGINS = [o for o in os.getenv("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o]
CORS_ALLOW_CREDENTIALS = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

ACCOUNT_EMAIL_VERIFICATION = "none"
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*"]
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "SCOPE": ["profile", "email"],
        "AUTH_PARAMS": {"access_type": "online"},
    }
}

FRONTEND_URL = os.getenv("DJANGO_FRONTEND_URL", "http://localhost:5173")
FASTAPI_BASE_URL = os.getenv("FASTAPI_BASE_URL", "http://localhost:8001")
ENABLE_IMAGE_GENERATION = os.getenv("ENABLE_IMAGE_GENERATION", "false").lower() == "true"
MAX_JOB_TEXT_CHARS = int(os.getenv("MAX_JOB_TEXT_CHARS", "30000"))
MAX_RESUME_TEXT_CHARS = int(os.getenv("MAX_RESUME_TEXT_CHARS", "20000"))
MAX_COVER_LETTER_TEXT_CHARS = int(os.getenv("MAX_COVER_LETTER_TEXT_CHARS", "20000"))
DOCUMENT_CONSENT_VERSION = "2026-05-31.v1"
```

Create `backend/django_api/pathfinder/urls.py`:

```python
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("apps.core.urls")),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.jobs.urls")),
    path("api/", include("apps.analyses.urls")),
    path("accounts/", include("allauth.urls")),
]
```

Create `backend/django_api/pathfinder/wsgi.py` and `backend/django_api/pathfinder/asgi.py` with standard Django application setup.

Create `backend/django_api/apps/core/views.py`:

```python
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    return Response({"status": "ok"})
```

Create `backend/django_api/apps/core/urls.py`:

```python
from django.urls import path

from .views import health

urlpatterns = [
    path("health/", health, name="health"),
]
```

Create `backend/django_api/pytest.ini`:

```ini
[pytest]
DJANGO_SETTINGS_MODULE = pathfinder.settings
python_files = tests.py test_*.py *_tests.py
```

- [ ] **Step 3: Run health test**

Run: `cd backend/django_api; pytest apps/core/tests/test_health.py -q`

Expected: PASS.

- [ ] **Step 4: Commit**

Run: `git add backend/django_api docker-compose.yml .env.example README.md .gitignore && git commit -m "chore: scaffold django foundation"`

Expected if this is not a Git repo: command fails with "not a git repository"; record that commit is unavailable and continue.

## Task 3: Django Accounts, OAuth Policy, CSRF, and Profile

**Files:**
- Create: `backend/django_api/apps/accounts/models.py`
- Create: `backend/django_api/apps/accounts/adapter.py`
- Create: `backend/django_api/apps/accounts/serializers.py`
- Create: `backend/django_api/apps/accounts/views.py`
- Create: `backend/django_api/apps/accounts/urls.py`
- Create: `backend/django_api/apps/accounts/tests/test_auth_policy.py`
- Create: `backend/django_api/apps/accounts/tests/test_profile_documents.py`
- Modify: `backend/django_api/pathfinder/settings.py`

- [ ] **Step 1: Write tests for Gmail-only policy and document consent**

Create tests asserting:

- `email_verified=false` rejects login.
- non-`gmail.com` rejects login.
- profile document save without consent returns 400.
- profile document save with consent stores consent timestamp/version.
- delete documents clears originals and consent.
- mutating profile request without CSRF fails when using Django's CSRF-enforcing test client.

- [ ] **Step 2: Implement `UserProfile`**

Create `apps/accounts/models.py` with `OneToOneField(User)`, Google fields, JSON profile fields, document text fields, consent fields, and timestamps.

- [ ] **Step 3: Implement allauth adapter**

Create `apps/accounts/adapter.py` to validate Google social login extra data:

```python
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.core.exceptions import PermissionDenied


class GmailOnlySocialAccountAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request, sociallogin):
        extra = sociallogin.account.extra_data
        email = (extra.get("email") or "").lower()
        if not extra.get("email_verified"):
            raise PermissionDenied("Google email must be verified.")
        if email.split("@")[-1] != "gmail.com":
            raise PermissionDenied("Only gmail.com accounts are allowed.")
```

Update settings with `SOCIALACCOUNT_ADAPTER = "apps.accounts.adapter.GmailOnlySocialAccountAdapter"`.

- [ ] **Step 4: Implement profile serializers/views**

Expose:

- `GET /api/auth/me/`
- `POST /api/auth/logout/`
- `GET/PATCH /api/profile/`
- `DELETE /api/profile/documents/`

Never accept `user_id` from clients. On document save, require consent and write `DOCUMENT_CONSENT_VERSION`.

- [ ] **Step 5: Run account tests**

Run: `cd backend/django_api; pytest apps/accounts/tests -q`

Expected: PASS.

## Task 4: Jobs API With Ownership

**Files:**
- Create: `backend/django_api/apps/jobs/models.py`
- Create: `backend/django_api/apps/jobs/serializers.py`
- Create: `backend/django_api/apps/jobs/views.py`
- Create: `backend/django_api/apps/jobs/urls.py`
- Create: `backend/django_api/apps/jobs/tests/test_jobs_api.py`

- [ ] **Step 1: Write ownership tests**

Tests:

- anonymous job list returns 401/403.
- create without `raw_text` returns 400 with `field: "raw_text"`.
- created job belongs to authenticated user.
- user A cannot list user B's job.

- [ ] **Step 2: Implement `JobPosting` model**

Fields: `user`, `company_name`, `job_title`, `source_url`, `raw_text`, timestamps.

- [ ] **Step 3: Implement DRF serializer and views**

`POST /api/job-postings/` creates with `user=request.user`. `GET /api/job-postings/` filters by `user=request.user`.

- [ ] **Step 4: Run job tests**

Run: `cd backend/django_api; pytest apps/jobs/tests -q`

Expected: PASS.

## Task 5: FastAPI AI Service Contracts

**Files:**
- Create: `backend/ai_service/Dockerfile`
- Create: `backend/ai_service/app/main.py`
- Create: `backend/ai_service/app/settings.py`
- Create: `backend/ai_service/app/schemas.py`
- Create: `backend/ai_service/app/gms_client.py`
- Create: `backend/ai_service/app/operations.py`
- Create: `backend/ai_service/tests/test_ai_contracts.py`
- Create: `backend/ai_service/tests/test_retry_policy.py`

- [ ] **Step 1: Write contract tests**

Tests:

- `GET /health` returns `{"status": "ok"}`.
- missing `GMS_KEY` returns structured dependency error for AI endpoints.
- invalid JSON from GMS retries exactly once.
- 5xx from GMS retries exactly once.
- successful `core_analysis` response validates stable keys.
- plan image disabled by server never calls image endpoint.

- [ ] **Step 2: Implement Pydantic schemas**

Define envelopes and operation data:

- `AIEnvelope`
- `CoreAnalysisRequest`
- `CoreAnalysisData`
- `PlanBundleRequest`
- `PlanBundleData`
- `InterviewBundleRequest`
- `InterviewBundleData`
- `ImageBundleData`

Use validators for 1-5 scores, 0-1 confidence, required stable keys, and `generation_method == "ai"`.

- [ ] **Step 3: Implement GMS client**

`GMSClient.chat_json(messages)`:

- uses `Authorization: Bearer {GMS_KEY}`.
- posts to `https://gms.ssafy.io/gmsapi/api.openai.com/v1/chat/completions`.
- requests model from `TEXT_MODEL`.
- does not auto-retry after a paid GMS response.
- returns structured failure without spending a second request.

`GMSClient.generate_image(prompt)`:

- uses `x-goog-api-key: {GMS_KEY}`.
- posts to the Gemini image GMS endpoint.
- failure is returned as image failure metadata.

- [ ] **Step 4: Implement FastAPI routes**

Routes:

- `GET /health`
- `POST /api/v1/analyze/full`
- `POST /api/v1/generate/plan`
- `POST /api/v1/generate/interview-prep`
- `POST /api/v1/generate/image`

Prompts must demand Korean JSON-only output, no markdown, no invented experience, low confidence plus warnings for insufficient evidence, and stable key references.

- [ ] **Step 5: Run FastAPI tests**

Run: `cd backend/ai_service; pytest -q`

Expected: PASS.

## Task 6: Django AI Client and Analysis Persistence

**Files:**
- Create: `backend/django_api/apps/analyses/models.py`
- Create: `backend/django_api/apps/analyses/ai_client.py`
- Create: `backend/django_api/apps/analyses/services.py`
- Create: `backend/django_api/apps/analyses/serializers.py`
- Create: `backend/django_api/apps/analyses/views.py`
- Create: `backend/django_api/apps/analyses/urls.py`
- Create: `backend/django_api/apps/analyses/tests/test_analysis_flow.py`
- Create: `backend/django_api/apps/analyses/tests/test_cross_user_access.py`

- [ ] **Step 1: Write persistence and ownership tests**

Tests:

- analysis request cannot include `session_key`.
- analysis job posting must belong to current user.
- one Django-to-FastAPI full-analysis request is made.
- stable keys map to persisted `Skill`, `RequiredSkill`, `UserSkill`, `SkillGap`, and `EvidenceSource`.
- failed FastAPI response creates no fabricated outputs.
- user A cannot fetch user B's analysis.

- [ ] **Step 2: Implement models**

Models:

- `Analysis`
- `AnalysisInputSnapshot`
- `Skill`
- `RequiredSkill`
- `UserSkill`
- `SkillGap`
- `EvidenceSource`
- `PreparationPlan`
- `PlanTask`
- `InterviewQuestion`
- `AnswerDraft`
- optional `AIOperationLog`

Include AI stable-key fields and owner/user fields as in the spec.

- [ ] **Step 3: Implement AI client**

`AIClient` wraps `httpx` calls to FastAPI:

- `full_analysis(payload)`
- `generate_plan(payload)`
- `generate_interview_prep(payload)`

Map FastAPI failures to DRF `503` or `422` without fake data.

- [ ] **Step 4: Implement analysis service**

Create transaction-oriented service functions:

- validate input sizes.
- create snapshot.
- call full analysis.
- map stable keys to Django records.
- mark analysis `completed` or `failed`.
- return response with next actions.

- [ ] **Step 5: Implement analysis API**

Routes:

- `POST /api/analyses/`
- `GET /api/analyses/`
- `GET /api/analyses/{analysis_id}/`

All queries filter by `user=request.user`.

- [ ] **Step 6: Run analysis tests**

Run: `cd backend/django_api; pytest apps/analyses/tests/test_analysis_flow.py apps/analyses/tests/test_cross_user_access.py -q`

Expected: PASS.

## Task 7: Plan and Interview Generation APIs

**Files:**
- Modify: `backend/django_api/apps/analyses/services.py`
- Modify: `backend/django_api/apps/analyses/views.py`
- Modify: `backend/django_api/apps/analyses/serializers.py`
- Test: `backend/django_api/apps/analyses/tests/test_generation_outputs.py`

- [ ] **Step 1: Write generation tests**

Tests:

- repeated plan generation returns existing plan.
- `ENABLE_IMAGE_GENERATION=false` and `generate_image=true` does not require image URL.
- image failure does not fail plan.
- interview prep generates questions and answer drafts together.
- repeated interview prep returns existing data.
- no `template`, `mock`, or `rule_based` generation appears.

- [ ] **Step 2: Implement plan generation service**

Use existing analysis outputs only. Send stable keys to FastAPI. Persist plan and tasks. Store image status separately from `generation_method`.

- [ ] **Step 3: Implement interview-prep service**

Send analysis outputs plus minimal project context. Persist questions and answer drafts in one transaction. Map `question_key`, `related_gap_key`, and `evidence_source_keys`.

- [ ] **Step 4: Implement routes**

Routes:

- `POST /api/analyses/{analysis_id}/plans/`
- `GET /api/analyses/{analysis_id}/plans/`
- `POST /api/analyses/{analysis_id}/interview-prep/`
- `GET /api/analyses/{analysis_id}/interview-questions/`
- `GET /api/analyses/{analysis_id}/answer-drafts/`

- [ ] **Step 5: Run generation tests**

Run: `cd backend/django_api; pytest apps/analyses/tests/test_generation_outputs.py -q`

Expected: PASS.

## Task 8: Security, Rate Limits, Audit Logs, and Launch Checks

**Files:**
- Create: `backend/django_api/apps/core/rate_limits.py`
- Create: `backend/django_api/apps/core/audit.py`
- Create: `backend/django_api/apps/core/tests/test_security_launch.py`
- Modify: `backend/django_api/apps/accounts/views.py`
- Modify: `backend/django_api/apps/analyses/views.py`
- Modify: `backend/django_api/pathfinder/settings.py`

- [ ] **Step 1: Write launch security tests**

Tests:

- CSRF-less mutating requests fail.
- AI-generating endpoints apply per-user rate limit.
- oversized `raw_text`, `resume_text`, and `cover_letter_text` fail.
- audit record exists for login-like profile creation, consent grant, consent revocation, document deletion, authz denial, and AI failure.
- logs do not include resume/cover-letter text in tested error paths.

- [ ] **Step 2: Implement rate limiting**

Use Django cache-backed counters for MVP:

- key: `ai-rate:user:{user_id}:{route}:{minute}`.
- configurable limit via env.
- return 429 with `{"error": "Rate limit exceeded"}`.

- [ ] **Step 3: Implement audit logging**

Create `AuditEvent` model or structured logger helper with event type, user, resource type, resource ID, and metadata without sensitive originals.

- [ ] **Step 4: Add input-size enforcement**

Enforce settings:

- `MAX_JOB_TEXT_CHARS`
- `MAX_RESUME_TEXT_CHARS`
- `MAX_COVER_LETTER_TEXT_CHARS`
- `MAX_PROJECT_EXPERIENCES`

- [ ] **Step 5: Run launch security tests**

Run: `cd backend/django_api; pytest apps/core/tests/test_security_launch.py -q`

Expected: PASS.

## Task 9: Vue Frontend Foundation

**Files:**
- Create: `frontend/Dockerfile`
- Create: `frontend/index.html`
- Create: `frontend/vite.config.ts`
- Create: `frontend/tsconfig.json`
- Create: `frontend/src/main.ts`
- Create: `frontend/src/router.ts`
- Create: `frontend/src/api/client.ts`
- Create: `frontend/src/stores/auth.ts`
- Create: `frontend/src/App.vue`
- Create: `frontend/src/styles.css`
- Test: `frontend/src/stores/auth.test.ts`

- [ ] **Step 1: Write auth store test**

Test:

- unauthenticated `/auth/me` result sets logged-out state.
- authenticated result stores user/profile.
- API client sends credentials and CSRF header on mutations.

- [ ] **Step 2: Create Vite/Vue foundation**

Implement app shell, router, Pinia store, API client with `credentials: "include"`, and CSRF extraction from cookie.

- [ ] **Step 3: Add base design system CSS**

Create a restrained, professional workspace style:

- left navigation.
- compact top bar.
- dense cards only for repeated items.
- accessible focus states.
- no marketing hero as first screen.

- [ ] **Step 4: Run frontend tests/build**

Run: `cd frontend; npm install; npm test; npm run build`

Expected: PASS.

## Task 10: Vue Auth, Dashboard, Profile, and Analysis UX

**Files:**
- Create: `frontend/src/views/LoginView.vue`
- Create: `frontend/src/views/LoginRejectedView.vue`
- Create: `frontend/src/views/DashboardView.vue`
- Create: `frontend/src/views/ProfileView.vue`
- Create: `frontend/src/views/NewAnalysisView.vue`
- Create: `frontend/src/views/AnalysisDetailView.vue`
- Create: `frontend/src/components/DocumentConsentPanel.vue`
- Create: `frontend/src/components/JobPostingForm.vue`
- Create: `frontend/src/components/AnalysisResultPanel.vue`
- Create: `frontend/src/components/PlanPanel.vue`
- Create: `frontend/src/components/InterviewPrepPanel.vue`
- Test: `frontend/src/views/NewAnalysisView.test.ts`

- [ ] **Step 1: Write UI behavior tests**

Tests:

- no session-key input is rendered.
- profile form shows document consent before saving originals.
- analysis button disables while request is in flight.
- plan image toggle is visible.
- GMS failure displays explicit failure and no fake results.

- [ ] **Step 2: Implement login/dashboard/profile views**

Login shows only Google sign-in. Dashboard shows recent user-owned jobs and analyses. Profile stores career context and delete-documents action.

- [ ] **Step 3: Implement new analysis flow**

Use profile values as defaults. Submit selected analysis snapshot fields. Do not send whole profile silently.

- [ ] **Step 4: Implement analysis detail**

Tabs:

- Gap analysis.
- Plan.
- Interview prep.

Use icons from `lucide-vue-next` for primary actions.

- [ ] **Step 5: Run frontend tests/build**

Run: `cd frontend; npm test; npm run build`

Expected: PASS.

## Task 11: End-to-End and Smoke Verification

**Files:**
- Create: `tests/e2e/package.json`
- Create: `tests/e2e/playwright.config.ts`
- Create: `tests/e2e/authenticated-flow.spec.ts`
- Create: `scripts/smoke.ps1`
- Create: `docs/launch-checklist.md`

- [ ] **Step 1: Add smoke script**

Create `scripts/smoke.ps1` to check:

- Django health.
- FastAPI health.
- frontend HTTP 200.
- unauthenticated `/api/analyses/` blocked.
- FastAPI AI endpoint returns missing-key error when `GMS_KEY` missing.

- [ ] **Step 2: Add Playwright e2e skeleton**

Because real Google OAuth needs external credentials, e2e tests should use a Django test login helper available only in `DJANGO_DEBUG=true` or a mocked session fixture. The helper must be disabled in production.

Flow:

- login as test user.
- create profile with consent.
- create job.
- mock FastAPI successful full analysis.
- view analysis results.
- generate plan with image off.
- generate interview prep.
- assert browser network calls go only to Django origin.

- [ ] **Step 3: Add launch checklist**

Checklist must include:

- Google OAuth credentials configured.
- `GMS_KEY` configured.
- CSRF trusted origins configured.
- CORS allowed origins configured.
- FastAPI not publicly exposed in production.
- PostgreSQL backup configured.
- GMS quota monitoring configured.
- document encryption-at-rest decision recorded.

- [ ] **Step 4: Run all tests**

Run:

```powershell
cd backend/django_api; pytest
cd ..\ai_service; pytest
cd ..\..\frontend; npm test; npm run build
powershell -ExecutionPolicy Bypass -File ..\scripts\smoke.ps1
```

Expected: all tests pass. If OAuth credentials or GMS key are absent, smoke script reports configured dependency errors rather than crashing.

## Task 12: Final Requirement Audit

**Files:**
- Create: `docs/verification-report.md`

- [ ] **Step 1: Write requirement matrix**

Create a matrix mapping every non-negotiable requirement in the design spec to:

- code file(s),
- test file(s),
- command output,
- runtime evidence.

- [ ] **Step 2: Run grep checks**

Run:

```powershell
rg -n "session_key|rule_based|mock|template|OPENAI_API_KEY|GEMINI_API_KEY" backend frontend tests docs
```

Expected: terms appear only in docs/specs as prohibited concepts or tests asserting absence.

- [ ] **Step 3: Run full test suite**

Run all commands from Task 11.

Expected: PASS.

- [ ] **Step 4: Browser verification**

Start the app and verify with browser automation:

- login screen renders.
- dashboard renders.
- profile form does not overflow mobile or desktop.
- new analysis form has no session key.
- action buttons disable during loading.
- analysis result tabs render.

- [ ] **Step 5: Record final evidence**

Update `docs/verification-report.md` with command outputs, screenshots path if used, and remaining launch caveats.

---

## Self-Review Notes

- Spec coverage: this plan covers authentication, user ownership, profile/document consent, session-key removal, GMS-only AI, no rule/template/mock fallback, image on/off, Vue/Django/FastAPI boundaries, rate limits, audit logs, frontend UX, and launch verification.
- Scope: the implementation is large but coherent as one new product scaffold. Subagent-driven execution should split by service boundary and task number.
- Commit steps: the current workspace is not a Git repository. Commit steps are included for normal workflow compatibility, but execution should record commit unavailability if `.git` is absent.
