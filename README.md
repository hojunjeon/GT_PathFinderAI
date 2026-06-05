# PathFinder AI

PathFinder AI는 Vue 프론트엔드, Django API 서버, FastAPI AI 서버, PostgreSQL로 구성된 서비스입니다. 브라우저는 Django API만 호출하고, Django가 로그인 세션, CSRF, 데이터베이스 접근, 사용자별 권한을 관리합니다. FastAPI는 내부 AI 처리 전용 서비스이며 GMS 호출에는 서버의 `GMS_KEY`만 사용합니다.

구현 기준은 `docs/superpowers/plans/2026-05-31-pathfinder-ai-launch-implementation.md`에 정리된 출시 계획입니다.

## 로컬 주소

- 프론트엔드: `http://localhost:5173`
- Django API: `http://localhost:8080`
- FastAPI AI 서비스: Docker 내부 주소 `http://ai:8001`
- PostgreSQL: Docker 내부 호스트 `db:5432`

## 빠른 실행

Windows에서는 저장소 루트의 `start-servers.cmd`를 실행하는 방법이 가장 간단합니다.

```powershell
.\start-servers.cmd
```

이 실행기는 `.env`가 없으면 `.env.example`에서 복사하고, `DJANGO_SUPERUSER_PASSWORD`가 비어 있으면 로컬용 강한 비밀번호를 `.env`에 생성합니다. Docker Compose를 사용할 수 있으면 Docker로 실행하고, 아니면 FastAPI, Django, Vue 개발 서버를 하나의 터미널 안에서 함께 실행합니다. Ctrl+C를 누르거나 실행기 터미널을 닫으면 함께 실행된 서버가 모두 종료됩니다.

## 수동 Docker 실행

1. 환경 파일을 만듭니다.

   ```powershell
   Copy-Item .env.example .env
   ```

2. `.env` 파일을 열어 관리자 비밀번호를 반드시 입력합니다.

   ```text
   DJANGO_SUPERUSER_PASSWORD=직접_정한_강한_비밀번호
   ```

   `docker compose up`을 직접 실행할 때 이 값이 비어 있으면 Compose가 시작 단계에서 중단됩니다. 자동 실행기(`start-servers.cmd`)는 비어 있는 값을 자동 생성하지만, 수동 실행은 `.env`에 값을 직접 넣어야 합니다.

3. AI 생성을 사용할 때는 `.env`에 GMS 키를 넣습니다.

   ```text
   GMS_KEY=발급받은_GMS_키
   ```

   `GMS_KEY`가 없어도 서버는 시작됩니다. 다만 AI 생성 API는 키가 설정될 때까지 명확한 오류를 반환합니다.

4. 스택을 빌드하고 실행합니다.

   ```powershell
   docker compose up --build
   ```

   PostgreSQL, Redis, FastAPI는 기본적으로 호스트에 공개하지 않습니다.

## 관리자 계정

관리자 페이지는 `http://localhost:8080/admin/`입니다.

```text
사용자명: .env의 DJANGO_SUPERUSER_USERNAME 값
비밀번호: .env의 DJANGO_SUPERUSER_PASSWORD 값
```

Docker 시작 과정은 마이그레이션 뒤 `python manage.py bootstrap_admin_user`를 실행합니다. 실행기는 관리자 사용자명만 출력하고 비밀번호는 출력하지 않습니다. 비밀번호 확인 또는 변경은 `.env`에서 직접 관리하세요.

## 보안 모델

- 브라우저는 `VITE_API_BASE_URL`을 통해 Django만 호출합니다.
- Django가 인증, 세션, CSRF, CORS, 데이터베이스 접근, 사용자별 소유권 검사를 담당합니다.
- 사용자용 인증은 서비스 전용 이메일/비밀번호 엔드포인트를 사용합니다: `/api/auth/register/`, `/api/auth/login/`, `/api/auth/me/`, `/api/auth/logout/`.
- FastAPI는 인증과 영속 데이터를 직접 소유하지 않습니다. Django가 `FASTAPI_BASE_URL`을 통해 내부 호출합니다.
- FastAPI AI 라우트는 Django 서비스 토큰인 `AI_SERVICE_TOKEN`이 있어야 호출됩니다.
- `GMS_KEY`는 모델 제공자 키이며 서버 측 비밀값으로만 보관해야 합니다.
- Django 관리자 계정은 `python manage.py bootstrap_admin_user`로 생성 또는 갱신되며, 서비스 로그인 화면에서도 사용할 수 있습니다.
- `.env`와 로컬 비밀값은 커밋하지 않습니다.

## 테스트

`.env.example`은 Docker 기준 파일이라 `db`, `ai` 같은 내부 서비스 호스트를 사용합니다. Docker 밖의 로컬 가상환경에서 실행할 때는 `DATABASE_URL`, `FASTAPI_BASE_URL`을 `localhost` 기준으로 덮어쓰세요.

Django 테스트:

```powershell
cd backend\django_api
python -m pytest -q
```

FastAPI 테스트:

```powershell
cd backend\ai_service
python -m pytest -q
```

프론트엔드 테스트:

```powershell
cd frontend
npm.cmd test
```

프론트엔드 빌드:

```powershell
cd frontend
npm.cmd run build
```

전체 로컬 스모크 테스트:

```powershell
.\scripts\smoke.ps1
```

PowerShell 실행 정책 때문에 `npm.ps1`이 막히면 `npm.cmd`를 사용하세요. 출시 전 점검 항목은 `docs/launch-checklist.md`에 있습니다.
