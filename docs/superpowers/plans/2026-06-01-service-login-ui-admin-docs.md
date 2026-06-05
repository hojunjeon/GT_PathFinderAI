# Service Login UI Admin Docs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace Google-only authentication with service-owned email/password login, refresh the Vue UI using researched UX rules, and add root administrator documentation.

**Architecture:** Keep Django session authentication and CSRF. Add JSON login/register endpoints backed by Django users and `UserProfile`, remove exposed Google/allauth routes, and update Vue auth state to call service endpoints. Refresh copy/layout in existing Vue views and CSS without introducing a new UI framework.

**Tech Stack:** Django 5, DRF, Django sessions, Vue 3, Pinia, Vue Router, Vitest, pytest.

---

### Task 1: Service-Owned Authentication API

**Files:**
- Modify: `backend/django_api/apps/accounts/serializers.py`
- Modify: `backend/django_api/apps/accounts/views.py`
- Modify: `backend/django_api/apps/accounts/urls.py`
- Modify: `backend/django_api/apps/accounts/permissions.py`
- Modify: `backend/django_api/pathfinder/settings.py`
- Modify: `backend/django_api/pathfinder/urls.py`
- Test: `backend/django_api/apps/accounts/tests/test_auth_policy.py`

- [x] **Step 1: Write failing tests**

Added tests proving `/api/auth/google/*` is not available, `/api/auth/register/` creates a profile and session, `/api/auth/login/` creates a session, invalid login returns a generic Korean message, and normal service users can use `auth/me` and logout.

- [x] **Step 2: Run tests to verify failure**

Run: `python -m pytest apps\accounts\tests\test_auth_policy.py -q`
Expected: FAIL because Google routes exist, service auth routes are missing, and permissions require Google metadata.

- [ ] **Step 3: Implement minimal API**

Add `ServiceRegisterSerializer`, `ServiceLoginSerializer`, `ServiceLoginView`, `ServiceRegisterView`, and a generic `IsServiceUser` permission. Use `django.contrib.auth.login` for session creation. Preserve CSRF behavior by keeping `auth/me` decorated with `ensure_csrf_cookie`.

- [ ] **Step 4: Run tests to verify pass**

Run: `python -m pytest apps\accounts\tests\test_auth_policy.py -q`
Expected: PASS.

### Task 2: Frontend Login And Session Flow

**Files:**
- Modify: `frontend/src/stores/auth.ts`
- Modify: `frontend/src/views/LoginView.vue`
- Modify: `frontend/src/App.vue`
- Modify: `frontend/src/router.ts`
- Test: `frontend/src/stores/auth.test.ts`

- [x] **Step 1: Write failing tests**

Added store tests for `login()` and `register()` calling service auth endpoints and storing the returned user/profile.

- [x] **Step 2: Run tests to verify failure**

Run: `npm.cmd test -- src/stores/auth.test.ts`
Expected: FAIL because store actions do not exist.

- [ ] **Step 3: Implement minimal frontend auth**

Add `login` and `register` Pinia actions. Replace Google login link with an accessible email/password form and account creation toggle. Keep entered values on errors and use a generic invalid credential message.

- [ ] **Step 4: Run tests to verify pass**

Run: `npm.cmd test -- src/stores/auth.test.ts`
Expected: PASS.

### Task 3: UI/UX Refresh

**Files:**
- Modify: `frontend/src/App.vue`
- Modify: `frontend/src/views/DashboardView.vue`
- Modify: `frontend/src/views/LoginView.vue`
- Modify: `frontend/src/styles.css`

- [ ] **Step 1: Apply research-backed UI changes**

Use the external research findings: clear labels, `aria-describedby`, field-level errors, password visibility toggle, button loading states, actionable empty states, responsive navigation, and dashboard summary-first information architecture.

- [ ] **Step 2: Verify build and responsive rendering**

Run: `npm.cmd run build`
Expected: PASS.

### Task 4: Root Administrator Guide

**Files:**
- Create: `ADMIN_GUIDE.md`

- [ ] **Step 1: Document operator workflows**

Document administrator account bootstrap, server launcher usage, GMS key integration, environment variables, smoke checks, and troubleshooting.

- [ ] **Step 2: Verify referenced commands exist**

Run: `Test-Path start-servers.cmd; Test-Path scripts\start-dev.ps1; Test-Path gms.md`
Expected: all `True`.

### Task 5: Final Verification

**Files:**
- All changed files.

- [ ] **Step 1: Run backend tests**

Run: `python -m pytest`
Expected: PASS from `backend/django_api`.

- [ ] **Step 2: Run frontend tests and build**

Run: `npm.cmd test`
Run: `npm.cmd run build`
Expected: PASS from `frontend`.

- [ ] **Step 3: Review requirements**

Search for exposed Google login UI/API, verify root `ADMIN_GUIDE.md`, and ask verifier/reviewer subagents to audit the final implementation.
