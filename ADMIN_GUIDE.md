# PathFinder AI 관리자 사용설명서

이 문서는 로컬 운영자가 서버를 실행하고, 관리자 계정을 관리하고, SSAFY GMS 키를 연결할 때 보는 운영 안내서입니다.

## 1. 환경 설정

1. 저장소 루트에서 환경 파일을 만듭니다.

   ```powershell
   Copy-Item .env.example .env
   ```

2. 공유 환경 또는 시연 환경을 시작하기 전에 `.env`를 열어 값을 확인합니다.

   ```text
   DJANGO_SUPERUSER_USERNAME=admin
   DJANGO_SUPERUSER_EMAIL=admin@pathfinder.local
   DJANGO_SUPERUSER_PASSWORD=
   AI_SERVICE_TOKEN=dev-ai-service-token
   GMS_KEY=
   ```

3. `DJANGO_SUPERUSER_PASSWORD`에는 강한 비밀번호를 직접 넣습니다. `start-servers.cmd`로 실행하면 비어 있는 값을 자동 생성하지만, `docker compose up`을 직접 실행할 때는 `.env`에 비밀번호가 이미 있어야 합니다.

`GMS_KEY`, `AI_SERVICE_TOKEN`, 관리자 비밀번호는 서버 측 비밀값입니다. 프론트엔드 코드, 브라우저 노출 환경변수, 문서 예시의 실제 값으로 넣지 마세요.

## 2. 서버 실행기

Windows에서 가장 간단한 실행 방법은 저장소 루트의 실행기입니다.

```powershell
.\start-servers.cmd
```

이 파일은 내부적으로 `scripts\start-dev.ps1`을 실행합니다. `.env`가 없으면 `.env.example`에서 복사하고, Docker Compose를 사용할 수 있으면 Docker로 실행하며, 준비가 끝나면 프론트엔드를 엽니다. 로컬 모드에서는 FastAPI, Django, Vue를 별도 터미널로 띄우지 않고 하나의 터미널 안에서 함께 실행합니다. Ctrl+C를 누르거나 실행기 터미널을 닫으면 실행 중인 서버가 함께 종료됩니다.

필요할 때 직접 실행할 수 있는 명령입니다.

```powershell
.\scripts\start-dev.ps1 -Mode docker
.\scripts\start-dev.ps1 -Mode local
.\scripts\start-dev.ps1 -Mode docker -Detached
.\scripts\start-dev.ps1 -NoBrowser
```

로컬 주소:

- 프론트엔드: `http://localhost:5173`
- Django API: `http://localhost:8080`
- Django 관리자: `http://localhost:8080/admin/`
- FastAPI AI 서비스: 로컬 모드 `http://localhost:8001`, Docker 내부 `http://ai:8001`

## 3. 관리자 계정 관리

Docker 시작 과정과 로컬 실행기는 아래 명령을 실행합니다.

```powershell
cd backend\django_api
python manage.py migrate
python manage.py bootstrap_admin_user
```

관리자 계정 명령은 다음 환경변수를 읽습니다.

- `DJANGO_SUPERUSER_USERNAME`
- `DJANGO_SUPERUSER_EMAIL`
- `DJANGO_SUPERUSER_PASSWORD`

같은 계정으로 Django 관리자 페이지와 서비스 로그인 화면에 로그인할 수 있습니다. 앱을 다른 사람에게 공유하기 전에는 반드시 기본 비밀번호를 바꾸세요. 실행기는 비밀번호를 화면에 출력하지 않으므로 `.env`에서 확인하거나 새 값으로 갱신한 뒤 `python manage.py bootstrap_admin_user`를 다시 실행하세요.

## 4. 서비스 전용 로그인

이 앱은 더 이상 Google 로그인을 사용하지 않습니다. 사용자 인증은 Django 세션 기반 엔드포인트가 담당합니다.

- `POST /api/auth/register/`
- `POST /api/auth/login/`
- `GET /api/auth/me/`
- `POST /api/auth/logout/`

브라우저 요청은 쿠키와 CSRF 보호를 사용합니다. FastAPI는 브라우저 사용자를 직접 인증하지 않습니다.

## 5. GMS 키 연동

AI 모델 호출을 사용하려면 `.env`에 `GMS_KEY`를 설정합니다.

```text
GMS_KEY=발급받은_GMS_키
TEXT_MODEL=gpt-5-nano
ENABLE_IMAGE_GENERATION=false
```

`GMS_KEY`가 비어 있어도 서버는 시작됩니다. 다만 AI 생성 엔드포인트는 키가 설정될 때까지 서비스 오류를 반환합니다.

요청 예시는 `gms.md`에 있습니다. `GMS_KEY`를 프론트엔드 코드나 브라우저에서 볼 수 있는 설정에 넣지 마세요.

## 6. 검증 절차

시연 전 권장 점검입니다.

```powershell
cd backend\django_api
python -m pytest -q

cd ..\..\frontend
npm.cmd test
npm.cmd run build

cd ..
.\scripts\smoke.ps1
```

수동 점검:

1. `http://localhost:5173/login`을 엽니다.
2. 서비스 계정을 새로 만들거나 기존 계정으로 로그인합니다.
3. 대시보드가 Google 로그인 안내 없이 열리는지 확인합니다.
4. `http://localhost:8080/admin/`에서 부트스트랩 관리자 계정으로 로그인합니다.
5. `GMS_KEY`가 있으면 분석을 한 번 실행하고, 키가 없으면 오류 문구가 이해 가능한지 확인합니다.

## 7. 문제 해결

- 포트 충돌: `5173`, `8080`을 쓰는 기존 프로세스를 종료하거나 Docker/로컬 모드를 명시합니다.
- 관리자 로그인 실패: `.env`의 관리자 값을 수정한 뒤 `python manage.py bootstrap_admin_user`를 다시 실행합니다.
- AI 요청 실패: `GMS_KEY`, `AI_SERVICE_TOKEN`, `FASTAPI_BASE_URL` 값을 확인합니다.
- CSRF 오류: `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_CORS_ALLOWED_ORIGINS`, `VITE_API_BASE_URL`이 실제 프론트엔드/API 주소와 맞는지 확인합니다.
