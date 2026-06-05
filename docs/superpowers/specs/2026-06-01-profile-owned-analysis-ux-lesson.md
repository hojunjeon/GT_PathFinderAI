# Profile-Owned Analysis UX Lesson

Date: 2026-06-01

## Invariant

New Analysis collects only job-posting text. Company name, applied role, and source URL are not user-entered inputs unless the product proves they directly change the analysis or roadmap output. Applicant information belongs in My Info.

## Product Rules

- `/analyses/new` may show profile readiness, but it must not render applicant fields, document fields, resume text, cover letter text, project fields, or process-type inputs.
- `/analyses/new` must not render company-name, applied-role, or posting-URL fields. If that information matters, the AI should infer it from the pasted posting text or the backend should derive it without asking the user to duplicate work.
- `/profile` is the single owner for applicant context: skills, career level, desired roles, projects, preferred preparation types, links, stored documents, and document consent.
- Stored resume and cover-letter originals must be editable from `/profile`; a saved/exists-only status is not enough for a usable profile editor.
- Preparation-type selection must make the selected state and downstream meaning obvious. If it affects roadmap, interview, coding-test, job-test, or assignment outputs, the UI copy must say that plainly.
- `/analyses/new` must collect enough job-posting context for useful analysis and roadmap generation. The required input is the posting text because it contains duties, requirements, preferred qualifications, and process hints that drive skill gaps and plans.
- Analysis creation must work with `{ job_posting_id }` and resolve applicant context from the stored profile on the backend.
- `POST /api/job-postings/` should accept `raw_text` only. Reject company-name, job-title, URL, owner, session, and other metadata fields rather than silently storing data the product does not use.
- User-facing Korean copy must be checked for mojibake before completion.
- Backend enum or internal field names such as `raw_text`, `process_types`, and `generation_method` must not appear as user-facing labels.
- For future work in this area, do not produce sample content or generic advice until the actual profile, analysis, and roadmap flow has been inspected.

## Required Regression Checks

Run these before closing future work in this area:

```powershell
cd frontend
npm.cmd test -- NewAnalysisView.test.ts ProfileView.test.ts JobPostingForm.test.ts AnalysisDetailView.test.ts
npm.cmd test -- PreparationPanels.test.ts
npm.cmd run build
rg -n "raw_text|generation_method|Service Account|gap_" src/views src/components -g "*.vue"
rg -n "회사명|지원 직무|채용공고 URL|직무 미입력|회사 미입력|company_name|job_title|source_url" frontend/src backend/django_api/apps/jobs backend/django_api/apps/analyses backend/ai_service/app
```

```powershell
cd backend/django_api
pytest apps/jobs/tests/test_jobs_api.py apps/accounts/tests/test_profile_documents.py apps/analyses/tests/test_analysis_flow.py -q
python manage.py showmigrations jobs
```

```powershell
cd backend/ai_service
pytest tests/test_ai_contracts.py -q
```

## 2026-06-01 Migration Follow-Up

Failed assumption: Adding the migration file and passing test databases was enough to make the local product flow work.

New invariant: Any model field removal that affects an active user flow must be followed by applying the migration to the active development database before the flow is considered fixed.

Regression check: `python manage.py showmigrations jobs` must show `0002_remove_jobposting_metadata_fields` as applied, and a shell smoke create with `JobPosting.objects.create(user=user, raw_text="...")` must succeed without metadata fields.

## 2026-06-01 Invalid Profile Process-Type Follow-Up

Failed assumption: Stored profile values can be trusted because the profile UI only renders known preparation-type checkboxes.

New invariant: Profile-backed analysis must sanitize legacy `preferred_process_types` values before display and before analysis creation; new profile saves must reject unsupported values.

Regression check: A profile containing `["zv", "interview"]` must render and submit only `["interview"]`, while `PATCH /api/profile/` with `["zv"]` must return 400.
