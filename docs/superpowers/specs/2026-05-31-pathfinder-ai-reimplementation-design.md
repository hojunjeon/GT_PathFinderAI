# PathFinder AI Reimplementation Design

## 1. Purpose

PathFinder AI is a login-required career preparation service. A user signs in with a Gmail-based Google account, stores reusable career profile data, submits a job posting and applicant context for a specific analysis, and receives AI-generated skill-gap analysis and preparation outputs.

The new implementation must preserve the core product value of the previous spec while changing the system into a production-oriented three-service architecture:

- Vue frontend
- Django middle/API server
- FastAPI AI backend

AI functionality must work after the operator provides a valid `GMS_KEY`. Rule-based, mock, and template analysis/generation are intentionally removed. The product must not produce fake personalized recommendations when the LLM is unavailable.

## 2. Non-Negotiable Requirements

- Only authenticated users can use the product.
- Authentication uses Google OAuth only.
- Only Google accounts whose email domain is exactly `gmail.com` are allowed.
- The previous `session_key` concept is removed from UI, API, and persistence.
- Vue calls only Django APIs.
- Django owns authentication, authorization, persistence, user ownership, history, and calls to FastAPI.
- FastAPI is a stateless AI service. It does not access the database and does not know about logged-in users.
- GMS is the only model provider.
- `GMS_KEY` is the only required model API key.
- The default text model is `gpt-5-nano`.
- No `rule_based`, `mock`, or `template` generation modes are allowed.
- Core AI outputs must be produced by LLM calls with `generation_method: "ai"`.
- GMS text calls do not auto-retry after a paid provider response; failures return explicit errors.
- Image generation is optional and controlled by both server configuration and request option.
- Resume and cover-letter originals may be stored only after explicit user consent.
- Stored resume and cover-letter originals may be used only to generate analysis information.
- Users can delete stored resume and cover-letter originals.
- Each job posting, analysis, and generated output belongs to exactly one user.
- Users cannot access another user's resources.

## 3. Architecture

### 3.1 Vue Frontend

The Vue application provides the browser experience:

- Google sign-in entry point.
- Authenticated app shell.
- Career profile management.
- Resume and cover-letter consent controls.
- Job posting creation and list.
- AI analysis execution.
- Analysis detail, skill-gap view, preparation plan, interview questions, and answer drafts.
- Image-generation toggle on plan generation.

Vue must not call FastAPI or GMS directly. All API calls go to Django. This keeps credentials, user ownership, CSRF, and CORS centralized.

### 3.2 Django Middle/API Server

Django is the application authority:

- Google OAuth callback handling.
- Gmail-domain enforcement.
- Django session creation.
- CSRF-protected API access.
- User and profile persistence.
- Per-user resource ownership checks.
- Database transactions.
- GMS-independent business validation.
- FastAPI client calls.
- Serialization of frontend-facing API responses.

Django is the only service that reads or writes the application database.

### 3.3 FastAPI AI Backend

FastAPI exposes internal AI endpoints used by Django:

- Text-safety decisions folded into AI operations.
- Full skill-gap analysis.
- Preparation-plan generation.
- Interview question and answer draft generation.
- Optional plan image generation.

FastAPI receives complete request payloads from Django and returns structured JSON. It must not store data, perform user authorization, or query the database.

### 3.4 GMS Integration

Text generation uses the OpenAI-compatible GMS endpoint:

```text
https://gms.ssafy.io/gmsapi/api.openai.com/v1/chat/completions
```

Image generation uses the Gemini image endpoint through GMS:

```text
https://gms.ssafy.io/gmsapi/generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash-exp-image-generation:generateContent
```

Environment variables:

- `GMS_KEY`: required for text generation and image generation. This is the only model-provider key.
- `TEXT_MODEL`: optional, defaults to `gpt-5-nano`.
- `ENABLE_IMAGE_GENERATION`: optional boolean, defaults to `false` for safe local startup.
- `FASTAPI_BASE_URL`: Django-to-FastAPI internal base URL.
- `DJANGO_SECRET_KEY`, OAuth client settings, database settings, and frontend origin settings are required for deployment.

Google OAuth credentials are required for real Google login. `GMS_KEY` is the only model key, but production authentication still requires Google OAuth client configuration. If OAuth configuration is missing, Django must start and show a clear configuration error on login attempts rather than failing at boot.

## 4. Authentication and Authorization

### 4.1 Login Flow

1. User clicks "Continue with Google" in Vue.
2. Browser is redirected to Django's Google OAuth login endpoint.
3. Google redirects back to Django OAuth callback.
4. Django validates the Google identity.
5. Django requires Google's `email_verified=true` claim.
6. Django rejects the login if the email domain is not exactly `gmail.com`.
7. Django creates or updates the local user and user profile.
8. Django rotates or creates a session cookie.
9. Vue calls `GET /api/auth/me/` to hydrate the authenticated app state.

No password login, local signup, magic link, or non-Google social login is included.

### 4.2 Session and CSRF

The application uses Django session cookies and CSRF protection:

- Read APIs require authentication unless explicitly documented otherwise.
- Mutating APIs require authentication and CSRF validation.
- Cookies must use secure production settings: `HttpOnly`, `SameSite=Lax` or stricter where compatible, and `Secure` in HTTPS environments.
- CORS allows only configured frontend origins.

### 4.3 Authorization

Every user-owned model includes an owner link or is reachable only through an owner-linked parent.

Authorization rule:

- A user may read, update, generate from, or delete only resources owned by that user.

Resource endpoints must return 404 or 403 for resources not owned by the current user. The API should avoid leaking whether another user's resource exists.

## 5. User Profile and Privacy

### 5.1 User Profile Fields

The profile stores reusable career-preparation context:

- Google subject ID.
- Google `email_verified` claim.
- Email.
- Name.
- Profile image URL.
- Technical stacks.
- Project experiences.
- Desired roles.
- Desired companies or industries.
- Career level.
- Preferred process types.
- Portfolio URL.
- GitHub URL.
- Resume text.
- Cover-letter text.
- Resume/cover-letter storage consent flag.
- Consent timestamp.
- Consent text/version.
- Document deletion timestamp when applicable.

Structured list fields may use JSON columns for the MVP.

### 5.2 Resume and Cover-Letter Consent

Resume and cover-letter originals are sensitive user data. The service may store them only if the user gives explicit consent before saving.

Consent requirements:

- The UI must show a clear consent control before saving originals.
- Consent must not be implied by login or analysis execution.
- The API must reject attempts to persist originals without consent.
- Consent timestamp must be recorded.
- Consent text/version must be recorded so future policy changes remain auditable.
- Consent controls must not be preselected.
- If consent is not provided, originals may be used only in-memory during the current analysis request and must not be persisted.

Use limitation:

- Stored originals may be used only to generate analysis information for the user.
- They must not be used for model training, marketing, analytics enrichment, external sharing, or unrelated profiling.

Deletion:

- The user can delete stored originals.
- Deleting originals clears `resume_text`, `cover_letter_text`, and active storage consent.
- Existing analysis snapshots and AI outputs remain unless the user deletes analyses separately, because they are historical derived results.
- Deletion must be reflected immediately in profile reads.
- Logs, error reports, and background job payloads must never contain resume or cover-letter originals.

## 6. Core Product Flow

### 6.1 Profile Setup

The authenticated user may store reusable career profile data. Profile values are used to prefill analysis forms, but the LLM receives only the specific values included in the analysis request.

This avoids silently sending the full profile to GMS and keeps token usage controlled.

### 6.2 Job Posting Creation

The user creates a job posting with:

- Company name.
- Job title.
- Source URL.
- Raw job posting text.

`raw_text` is required. The job posting belongs to the current user.

### 6.3 Analysis Creation

The user runs analysis from a job posting plus applicant context. The request creates an analysis input snapshot and calls FastAPI once for full analysis.

The snapshot can include:

- Selected profile values copied into this analysis.
- Technical stacks.
- Project experiences.
- Resume text included in this request.
- Cover-letter text included in this request.
- Desired roles or industries included in this request.
- Career level included in this request.
- Process types.

The snapshot exists so the analysis remains reproducible even if the user later edits their profile.

### 6.4 Full AI Analysis

Django sends one payload to FastAPI:

- Job posting text and metadata.
- Applicant analysis snapshot.
- Requested process types.
- Output language: Korean.

FastAPI performs one GMS text call to produce:

- Required skills.
- User skills.
- Skill gaps.
- Evidence sources.
- Overall analysis summary.
- Personalized recommendations.
- Generation metadata.

This replaces the old separate calls for required skills, user skills, and gap analysis.

The full-analysis operation also performs the product's text-safety decision. To avoid extra GMS usage, there is no separate mandatory LLM guardrail call in the MVP. The core prompt and schema require the model to refuse unsafe or non-professional content through a structured failure. If a separate guardrail endpoint is added later, it must fail closed for document storage and generation. Guardrail failure must never be fail-open.

### 6.5 On-Demand Preparation Plan

The plan is generated only when the user requests it. Django sends the existing analysis result to FastAPI. FastAPI performs one GMS text call and returns a four-week plan.

Image generation is controlled separately:

- Server flag `ENABLE_IMAGE_GENERATION`.
- Request field `generate_image`.

Only when both are true does Django/FastAPI attempt image generation. If image generation fails, plan generation still succeeds with `image_url` set to `null`.

### 6.6 On-Demand Interview Preparation

Interview questions and answer drafts are generated together to reduce GMS calls.

One request creates:

- Interview questions.
- Question intent.
- Related skill/gap IDs or names.
- Evaluation reason.
- STAR-style answer draft.
- Source project.
- Highlight skill.
- Confidence.
- Evidence references.

If interview preparation already exists for an analysis, the API returns existing data unless the request explicitly asks to regenerate. Regeneration is not part of the MVP unless added later.

## 7. Data Model

The exact Django app/module names may vary, but the database must support the following conceptual model.

### 7.1 User

Uses Django's user model. Email is populated from Google OAuth.

### 7.2 UserProfile

Fields:

- `id`
- `user_id`
- `google_sub`
- `google_email_verified`
- `email`
- `name`
- `avatar_url`
- `tech_stacks`
- `project_experiences`
- `desired_roles`
- `desired_companies`
- `desired_industries`
- `career_level`
- `preferred_process_types`
- `portfolio_url`
- `github_url`
- `resume_text`
- `cover_letter_text`
- `document_storage_consented`
- `document_storage_consented_at`
- `document_storage_consent_version`
- `documents_deleted_at`
- `created_at`
- `updated_at`

### 7.3 JobPosting

Fields:

- `id`
- `user_id`
- `raw_text`
- `created_at`
- `updated_at`

### 7.4 Analysis

Fields:

- `id`
- `user_id`
- `owner_user_id`
- `job_posting_id`
- `status`: `pending`, `completed`, `failed`
- `generation_method`: `ai`
- `summary`
- `recommendation`
- `error_message`
- `created_at`
- `updated_at`

`user_id` and `owner_user_id` may be the same physical column in the implementation. The ownership requirement is explicit: clients cannot set or override the owner. The server always derives ownership from the authenticated Django session.

### 7.5 AnalysisInputSnapshot

Fields:

- `id`
- `analysis_id`
- `tech_stacks`
- `project_experiences`
- `resume_text`
- `cover_letter_text`
- `included_resume`
- `included_cover_letter`
- `desired_roles`
- `desired_companies`
- `desired_industries`
- `career_level`
- `process_types`
- `created_at`

Snapshot originals are allowed because they represent the user's explicit analysis input. If the implementation wants stricter privacy, it may store extracted summaries instead of raw originals, but the API must still honor the user's document-storage consent for profile-level reuse.

### 7.6 Skill

Fields:

- `id`
- `name`
- `category`
- `description`
- `created_at`

Skill names should be normalized to reduce duplicates.

AI responses also include stable temporary keys such as `skill_key`, `gap_key`, `evidence_key`, and `question_key`. Django maps these keys to persisted IDs during storage. Generated outputs must refer to these stable keys before persistence rather than relying on fuzzy skill-name matching.

### 7.7 RequiredSkill

Fields:

- `id`
- `analysis_id`
- `skill_id`
- `ai_skill_key`
- `importance`: 1-5
- `evidence`
- `confidence`: 0.0-1.0

### 7.8 UserSkill

Fields:

- `id`
- `analysis_id`
- `skill_id`
- `ai_skill_key`
- `proficiency`: 1-5
- `evidence`
- `confidence`: 0.0-1.0

### 7.9 SkillGap

Fields:

- `id`
- `analysis_id`
- `ai_gap_key`
- `skill_id`
- `gap_level`: 1-5
- `priority`
- `reason`
- `recommendation`
- `evidence_source_ids`

### 7.10 EvidenceSource

Fields:

- `id`
- `analysis_id`
- `ai_evidence_key`
- `source_type`
- `title`
- `url`
- `summary`

### 7.11 PreparationPlan

Fields:

- `id`
- `analysis_id`
- `title`
- `summary`
- `image_url`
- `generation_method`: `ai`
- `image_generation_requested`
- `image_generation_enabled`
- `image_generation_status`: `not_requested`, `disabled`, `completed`, `failed`
- `created_at`

### 7.12 PlanTask

Fields:

- `id`
- `plan_id`
- `week_no`
- `day_no`
- `title`
- `description`
- `related_gap_id`
- `created_at`

### 7.13 InterviewQuestion

Fields:

- `id`
- `analysis_id`
- `ai_question_key`
- `question`
- `intent`
- `related_skill_id`
- `related_gap_id`
- `evaluation_reason`
- `confidence`
- `evidence_source_ids`
- `created_at`

### 7.14 AnswerDraft

Fields:

- `id`
- `analysis_id`
- `question_id`
- `draft`
- `source_project`
- `highlight_skill`
- `evaluation_reason`
- `confidence`
- `related_gap_id`
- `evidence_source_ids`
- `created_at`

## 8. Django Public API

All endpoints under `/api` require authentication unless explicitly marked public.

### 8.1 Auth

#### `GET /api/auth/me/`

Returns the current authenticated user and profile summary.

Unauthenticated response: 401.

#### `POST /api/auth/logout/`

Logs out the current user.

#### `GET /api/auth/google/login/`

Starts Google OAuth login. Public endpoint.

#### `GET /api/auth/google/callback/`

Handles Google OAuth callback. Public endpoint.

If the email domain is not `gmail.com`, the callback must not create a session.

### 8.2 Profile

#### `GET /api/profile/`

Returns the authenticated user's profile.

#### `PATCH /api/profile/`

Updates profile fields. If `resume_text` or `cover_letter_text` is provided, `document_storage_consented` must be true.

The request may include `document_storage_consent_version`. If omitted while saving originals, Django records the current server-side consent version.

#### `DELETE /api/profile/documents/`

Deletes stored resume and cover-letter originals and clears active document-storage consent.

### 8.3 Job Postings

#### `POST /api/job-postings/`

Creates a user-owned job posting.

Request:

```json
{
  "raw_text": "담당업무: AI 기반 업무 자동화 서비스 개발..."
}
```

Validation:

- `raw_text` is required.
- Metadata such as company name, applied role, and source URL is rejected because it does not directly drive the analysis or roadmap.

#### `GET /api/job-postings/`

Returns only the current user's job postings, newest first.

### 8.4 Analyses

#### `POST /api/analyses/`

Creates an analysis and performs full AI analysis.

Request:

```json
{
  "job_posting_id": 1,
  "tech_stacks": ["Python", "Django", "Vue"],
  "project_experiences": [
    {
      "title": "AI 면접 준비 서비스",
      "description": "채용공고 기반 면접 질문과 답변 초안 생성",
      "tech_stacks": ["Django", "Vue"]
    }
  ],
  "resume_text": "분석에 포함할 이력서 텍스트",
  "cover_letter_text": "분석에 포함할 자기소개서 텍스트",
  "desired_roles": ["백엔드 개발자"],
  "desired_industries": ["AI", "플랫폼"],
  "career_level": "junior",
  "process_types": ["interview", "coding_test"],
  "save_documents_to_profile": false,
  "document_storage_consented": false
}
```

Behavior:

- The job posting must belong to the current user.
- `process_types` must contain at least one allowed value.
- Allowed values: `interview`, `coding_test`, `job_test`, `assignment`.
- If `save_documents_to_profile` is true, `document_storage_consented` must also be true.
- Clients cannot pass `user_id`, `owner_user_id`, or `session_key`.
- Django creates an analysis input snapshot.
- Django calls FastAPI once for full analysis.
- On success, Django persists AI outputs.
- On GMS/FastAPI failure, Django marks the analysis failed or returns a failure response without fabricated outputs.

Response 201:

```json
{
  "analysis_id": 1,
  "status": "completed",
  "generation_method": "ai",
  "summary": "지원자는 Django/Vue 경험이 있으나 클라우드 운영 경험 보강이 필요합니다.",
  "required_skills": [],
  "user_skills": [],
  "skill_gaps": [],
  "evidence_sources": [],
  "next_actions": [
    {
      "type": "generate_plan",
      "method": "POST",
      "endpoint": "/api/analyses/1/plans/"
    },
    {
      "type": "generate_interview_prep",
      "method": "POST",
      "endpoint": "/api/analyses/1/interview-prep/"
    }
  ]
}
```

#### `GET /api/analyses/`

Returns only the current user's analyses, newest first. There is no `session_key` filter.

#### `GET /api/analyses/{analysis_id}/`

Returns full analysis detail for an analysis owned by the current user, including generated outputs if present.

### 8.5 Preparation Plans

#### `POST /api/analyses/{analysis_id}/plans/`

Generates or returns an existing preparation plan.

Request:

```json
{
  "generate_image": false
}
```

Behavior:

- The analysis must belong to the current user.
- If a plan already exists, return it.
- Otherwise, call FastAPI plan generation.
- If `ENABLE_IMAGE_GENERATION=true` and `generate_image=true`, attempt image generation.
- Image failure must not fail the plan response.

#### `GET /api/analyses/{analysis_id}/plans/`

Returns the plan and weekly tasks for the current user's analysis.

### 8.6 Interview Preparation

#### `POST /api/analyses/{analysis_id}/interview-prep/`

Generates or returns existing interview questions and answer drafts in one operation.

Behavior:

- The analysis must belong to the current user.
- If questions and answer drafts already exist, return them.
- Otherwise, call FastAPI once to generate both.

#### `GET /api/analyses/{analysis_id}/interview-questions/`

Returns interview questions for the current user's analysis.

#### `GET /api/analyses/{analysis_id}/answer-drafts/`

Returns answer drafts for the current user's analysis.

## 9. FastAPI Internal API

FastAPI APIs are internal. They should be bound to an internal network in production or protected so browsers cannot call them directly.

### 9.1 Health

#### `GET /health`

Response:

```json
{
  "status": "ok"
}
```

### 9.2 Full Analysis

#### `POST /api/v1/analyze/full`

Request:

```json
{
  "job_posting": {
    "raw_text": "채용공고 원문"
  },
  "applicant": {
    "tech_stacks": ["Python", "Django"],
    "project_experiences": [],
    "resume_text": "이력서 텍스트",
    "cover_letter_text": "자기소개서 텍스트",
    "desired_roles": ["백엔드 개발자"],
    "desired_industries": ["AI"],
    "career_level": "junior",
    "process_types": ["interview"]
  },
  "language": "ko"
}
```

Response:

```json
{
  "operation": "core_analysis",
  "status": "succeeded",
  "generation_method": "ai",
  "attempt": 1,
  "model": "gpt-5-nano",
  "usage": {
    "input_tokens": 0,
    "output_tokens": 0,
    "total_tokens": 0
  },
  "timing_ms": 0,
  "summary": "분석 요약",
  "recommendation": "전체 추천 방향",
  "required_skills": [
    {
      "skill_key": "req_1",
      "skill_name": "Django",
      "category": "technical",
      "description": "Django 기반 백엔드 API 개발 역량",
      "importance": 5,
      "evidence": "공고 내 근거",
      "confidence": 0.9
    }
  ],
  "user_skills": [
    {
      "skill_key": "usr_1",
      "skill_name": "Vue",
      "category": "technical",
      "description": "Vue 기반 프론트엔드 구현 역량",
      "proficiency": 4,
      "evidence": "지원자 입력 근거",
      "confidence": 0.85
    }
  ],
  "skill_gaps": [
    {
      "gap_key": "gap_1",
      "skill_name": "Cloud Deployment",
      "gap_level": 4,
      "priority": 1,
      "reason": "요구 대비 배포 경험 근거가 부족합니다.",
      "recommendation": "Django 서비스를 배포하고 운영 로그를 정리하세요.",
      "required_skill_key": "req_1",
      "user_skill_key": null,
      "evidence_source_keys": ["ev_1"]
    }
  ],
  "evidence_sources": [
    {
      "evidence_key": "ev_1",
      "source_type": "job_posting",
      "title": "채용공고",
      "url": "https://example.com/jobs/123",
      "summary": "클라우드 운영 경험을 우대합니다."
    }
  ],
  "warnings": []
}
```

Failure response:

```json
{
  "operation": "core_analysis",
  "status": "failed",
  "attempt": 1,
  "model": "gpt-5-nano",
  "data": null,
  "error": {
    "code": "provider_timeout",
    "message": "GMS request timed out.",
    "retryable": false
  },
  "usage": {
    "input_tokens": 0,
    "output_tokens": 0,
    "total_tokens": 0
  },
  "timing_ms": 0
}
```

### 9.3 Plan Generation

#### `POST /api/v1/generate/plan`

Receives persisted analysis outputs and returns a four-week plan.

The plan should target 4 weeks and preferably 20 business-day tasks or 28 daily tasks. A minimum of 12 tasks is acceptable only if the output remains coherent and useful.

Response data must include:

- `operation: "plan_bundle"`.
- `status`.
- `generation_method: "ai"` on success.
- `weeks[4]`.
- `tasks[].related_gap_key`.
- `image.requested`.
- `image.enabled`.
- `image.status`: `not_requested`, `disabled_server`, `disabled_request`, `succeeded`, or `failed`.
- `image.prompt`.
- `image.url`.
- `image.error_code`.

Image status is separate from `generation_method`.

### 9.4 Interview Preparation Generation

#### `POST /api/v1/generate/interview-prep`

Receives persisted analysis outputs and applicant project context. Returns questions and STAR-style answer drafts together.

Minimum output:

- 5 interview questions.
- 5 answer drafts linked to questions.
- Korean evaluation reasons.
- Confidence values.
- Related skill or gap references.

Response data must include stable `question_key`, `related_gap_key`, and `evidence_source_keys` values so Django can map AI output to persisted IDs.

### 9.5 Image Generation

#### `POST /api/v1/generate/image`

Receives plan summary context and returns an image URL or data URL.

Image generation is best-effort. Failures are returned to Django as image failures, not plan failures.

## 10. AI Contract

### 10.1 Structured Output

FastAPI must request structured JSON from GMS and validate the result before returning it to Django.

All AI operations use a common envelope:

```json
{
  "operation": "core_analysis | plan_bundle | interview_bundle",
  "status": "succeeded | failed",
  "attempt": 1,
  "model": "gpt-5-nano",
  "data": {},
  "error": {
    "code": "provider_timeout | provider_429 | provider_5xx | invalid_json | schema_validation_failed | unsafe_input | input_too_large",
    "message": "string",
    "retryable": true
  },
  "usage": {
    "input_tokens": 0,
    "output_tokens": 0,
    "total_tokens": 0
  },
  "timing_ms": 0
}
```

Validation rules:

- `generation_method` must be `ai`.
- Required skill importance must be 1-5.
- User skill proficiency must be 1-5.
- Gap level must be 1-5.
- Confidence must be 0.0-1.0.
- Skill names must be concise and normalized.
- Questions and answer drafts must include Korean `evaluation_reason`.
- Answer drafts must follow STAR structure.
- No markdown-only or freeform text responses are valid.
- Stable reference keys must resolve to persisted Django records after storage.
- If evidence is insufficient, the model must lower confidence and add a warning rather than inventing experience.

### 10.2 Failure Handling

For text-generation calls:

1. Call GMS.
2. If the request fails, times out, returns 429/5xx, or returns invalid JSON, fail closed with an explicit error. Do not automatically retry after a paid provider response.
3. Return a structured failure to Django.

No rule-based or template fallback is allowed.

Retry is not used for client-side validation errors, oversized inputs, unsafe-input failures, or valid-but-low-confidence AI responses.

For image-generation calls:

1. Call GMS image endpoint only if enabled.
2. If the call fails, return image failure metadata.
3. Do not fail the parent plan generation.

### 10.3 Token and Cost Controls

The service reduces GMS usage through:

- One full-analysis call instead of separate required-skill, user-skill, and gap calls.
- On-demand plan generation.
- Combined interview question and answer draft generation.
- Reuse of existing plan/interview outputs for the same analysis.
- Sending only analysis snapshot fields, not the full profile by default.
- Prompt instructions to keep evidence concise.
- Reasonable request timeouts.
- Deterministic truncation for oversized inputs.
- Source-specific token budgets and a documented drop order.

Context rules:

- `core_analysis` may receive job posting text, resume text, cover-letter text, technical stacks, and project experiences selected for that analysis.
- `plan_bundle` and `interview_bundle` should use persisted `core_analysis` outputs and minimal project context rather than resending full originals.
- V1 does not use web search, retrieval, or external tool calling.

### 10.4 AI Observability

The system records non-sensitive AI metadata:

- Operation name.
- Model.
- Attempt count.
- Retry reason.
- Latency.
- Token usage if returned by GMS.
- Schema validation result.
- Failure code.

The system must not log resume text, cover-letter text, access tokens, session cookies, CSRF tokens, or `GMS_KEY`.

## 11. Frontend UX Requirements

The frontend should feel like a focused career-preparation workspace, not a marketing landing page.

Required screens:

- Login screen with Google-only sign-in.
- Login rejection screen for non-`gmail.com` accounts.
- Dashboard with recent analyses and job postings.
- Profile screen.
- New analysis screen.
- Analysis result screen.
- Plan tab.
- Interview preparation tab.

UX requirements:

- Show loading states during OAuth hydration, analysis, plan generation, and interview-prep generation.
- Disable duplicate action buttons while requests are in flight.
- Clearly show GMS failure messages without fabricating results.
- Show image-generation toggle on plan creation.
- Explain when image generation is disabled by server setting.
- Show document-storage consent before saving resume or cover-letter originals.
- Provide delete action for stored originals.
- Remove all session-key UI.
- Use dense but readable layouts suitable for repeated use.
- Show pending and failed analysis states if AI generation is still running or failed.

## 12. Error Responses

Preferred Django error shape:

```json
{
  "error": "오류 메시지",
  "field": "field_name"
}
```

Common status codes:

- 401: unauthenticated.
- 403: authenticated but not allowed.
- 404: resource not found or not owned by current user.
- 400: validation error.
- 422: AI output was invalid or required input was insufficient.
- 503: GMS/FastAPI dependency failure or provider cooldown.
- 429: per-user or per-IP rate limit exceeded.
- 500: unexpected server error.

AI failure responses must not include fabricated analysis data.

## 13. Deployment and Runtime Requirements

The implementation should be runnable locally with one documented environment setup.

At minimum:

- `GMS_KEY` enables AI text generation.
- Docker Compose or equivalent startup should run Vue, Django, FastAPI, and the database.
- Local development should have clear `.env.example` files.
- Django migrations should create all required tables.
- FastAPI health check should be available.
- Django should expose a health or readiness endpoint.
- Production secrets must not be committed.
- CORS and CSRF trusted origins must be configurable.
- Frontend API base URL must be configurable.

Launch-level readiness requires:

- No hardcoded API keys.
- No client-side GMS calls.
- User resource isolation tests.
- Authentication tests.
- Core AI contract tests with mocked GMS.
- Clear failure messages when `GMS_KEY` is missing.
- Documented local startup path.
- Per-user and per-IP rate limits for AI-generating endpoints.
- Maximum input sizes for `raw_text`, `resume_text`, `cover_letter_text`, and project experience payloads.
- Structured audit logs for login, logout, consent grant, consent revocation, document deletion, authorization denial, and external AI failure.
- Encryption-at-rest strategy for stored resume and cover-letter originals.
- Database backup and restore procedure.
- GMS quota/cost monitoring.

Suggested launch defaults:

- `raw_text`: max 30,000 characters.
- `resume_text`: max 20,000 characters.
- `cover_letter_text`: max 20,000 characters.
- `project_experiences`: max 20 items.
- AI-generating endpoints: per-user rate limit and burst limit configured by environment.

## 14. Acceptance Criteria

### 14.1 Authentication

- A non-authenticated user cannot access profile, job posting, analysis, plan, or interview-prep APIs.
- A Google account whose email domain is not exactly `gmail.com` is rejected before session creation.
- Google OAuth login requires `email_verified=true`.
- A successful Gmail login creates a Django session.
- `GET /api/auth/me/` returns the current user and profile summary.
- Logout clears the session.
- CSRF-less mutating API requests fail with 403 even if the user has a valid session cookie.

### 14.2 Ownership

- A user sees only their own job postings.
- A user sees only their own analyses.
- A user cannot fetch, generate from, or delete another user's resources.
- Cross-user resource access does not leak private data.
- Clients cannot assign or override ownership with `user_id`, `owner_user_id`, or any replacement for `session_key`.

### 14.3 Profile and Privacy

- Profile fields can be saved and reused as form defaults.
- Resume and cover-letter originals are not saved unless explicit consent is provided.
- Attempts to save originals without consent fail.
- Stored originals can be deleted by the user.
- Deleting originals clears profile-level document text and active consent.
- Stored originals are not sent to GMS unless included in a user-requested analysis.
- Consent timestamp and consent version are stored when originals are saved.
- Resume and cover-letter originals are absent from logs, error reports, and frontend bundles.

### 14.4 Analysis

- The analysis request does not include `session_key`.
- The analysis creates a user-owned input snapshot.
- Full analysis uses one FastAPI full-analysis request.
- FastAPI uses GMS with `GMS_KEY` and `gpt-5-nano` by default.
- Full analysis uses the `core_analysis` operation envelope.
- Successful analysis returns required skills, user skills, skill gaps, evidence sources, summary, recommendation, and next actions.
- `generation_method` is `ai`.
- No response uses `rule_based`, `mock`, `template`, or fabricated fallback data.
- GMS text failure retries once, then returns a failure response.
- `gap_key`, `skill_key`, and `evidence_key` values resolve to persisted records.

### 14.5 Plan and Image Generation

- Plan generation is on-demand.
- Repeated plan generation for the same analysis returns existing data.
- Plan generation uses AI output, not templates.
- Image generation runs only when `ENABLE_IMAGE_GENERATION=true` and request `generate_image=true`.
- Image failure does not fail plan generation.
- Plan output uses `related_gap_key` before Django maps it to `related_gap_id`.
- Image state is represented separately from `generation_method`.

### 14.6 Interview Preparation

- Interview questions and answer drafts are generated together.
- At least 5 questions and 5 linked answer drafts are returned.
- Each question includes intent, related skill/gap reference, confidence, and evaluation reason.
- Each answer draft includes STAR-style content, source project, highlight skill, confidence, evidence references, and evaluation reason.
- Repeated interview-prep generation for the same analysis returns existing data.
- Interview-prep output uses `question_key`, `related_gap_key`, and `evidence_source_keys` before Django maps them to persisted IDs.

### 14.7 Runtime

- With a valid `GMS_KEY` and configured Google OAuth credentials, local startup can perform an authenticated analysis flow.
- Without `GMS_KEY`, the app starts but AI endpoints return a clear dependency configuration error.
- Vue never calls FastAPI or GMS directly.
- Django is the only database writer.
- FastAPI has no database dependency.
- Browser network logs during normal use show calls only to Django, never to FastAPI or GMS.
- AI operation metrics include success rate, retry rate, schema validation failures, latency, and token usage when available.

## 15. Out of Scope

- Non-Google login.
- Non-Gmail Google accounts.
- Password reset.
- Shared job posting pool.
- Admin curation workflow.
- Payment.
- Calendar integration.
- Automatic job posting crawling.
- Model training on user documents.
- Rule-based, mock, or template fallback analysis/generation.
- User-editable version history for generated outputs.

## 16. Open Implementation Notes

- OAuth library choice is an implementation detail, but must support Gmail-domain enforcement before session creation.
- JSON fields are acceptable for MVP profile and snapshot structures.
- More normalized project/skill tables can be introduced if implementation complexity remains controlled.
- Existing generated outputs should be reused by default to reduce GMS usage.
- Regeneration can be added later with explicit user action and clear GMS usage implications.
