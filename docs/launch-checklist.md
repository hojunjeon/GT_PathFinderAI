# PathFinder AI 출시 점검표

## 환경 설정

- `.env.example`을 `.env`로 복사합니다.
- 수동 Docker 실행 전 `.env`의 `DJANGO_SUPERUSER_PASSWORD`를 비어 있지 않은 강한 값으로 설정합니다.
- GMS를 통한 텍스트/이미지 모델 호출이 필요하면 `GMS_KEY`를 설정합니다.
- 로컬 개발 환경 밖에서는 `AI_SERVICE_TOKEN`을 강한 값으로 바꿉니다.
- 이미지 생성 기능을 전체적으로 켜야 하는 경우에만 `ENABLE_IMAGE_GENERATION=true`로 설정합니다.
- 로컬 관리자 접근이 필요하면 `ENABLE_DJANGO_ADMIN=true`를 유지하고, 환경을 공유하기 전 관리자 비밀번호를 변경합니다.
- 운영 환경에서는 `DJANGO_DEBUG=false`, 강한 `DJANGO_SECRET_KEY`, 실제 `DJANGO_ALLOWED_HOSTS`, HTTPS 기준 CSRF/CORS 출처, 보안 쿠키, PostgreSQL, Redis `CACHE_URL`을 사용합니다.

## 필수 실행 구조

- 브라우저는 Vue 앱(`http://localhost:5173`)을 엽니다.
- Vue는 `VITE_API_BASE_URL`을 통해 Django만 호출합니다.
- Django가 인증, 세션, CSRF, CORS, 데이터베이스 쓰기, 사용자 소유권, 동의 기록, 감사 로그, 레이트 리밋을 담당합니다.
- FastAPI는 상태를 저장하지 않고, Django가 `AI_SERVICE_TOKEN`으로 호출한 AI 요청만 처리합니다.
- `GMS_KEY`는 모델 제공자 키입니다. `AI_SERVICE_TOKEN`은 서비스 간 인증 토큰이며 모델 제공자 키가 아닙니다.
- 사용자 인증은 서비스 전용 엔드포인트가 담당합니다: `/api/auth/register/`, `/api/auth/login/`, `/api/auth/me/`, `/api/auth/logout/`.
- Django 관리자 계정은 `/admin/`에서 사용할 수 있고 서비스 로그인 화면에서도 로그인할 수 있습니다.

## 로컬 검증

Windows PowerShell에서 저장소 루트 기준으로 실행합니다.

```powershell
.\scripts\smoke.ps1
```

스크립트 실행 정책 때문에 막히면 아래처럼 실행합니다.

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\scripts\smoke.ps1
```

또는 `README.md`의 명령을 하나씩 실행합니다. PowerShell에서 `.ps1` 실행이 차단될 때는 `npm.cmd`, `codex.cmd`처럼 `.cmd` 명령을 사용하세요.

## 브라우저 수동 점검

- 로그아웃 사용자는 대시보드, 프로필, 새 분석, 분석 상세에서 로그인 필요 상태만 봅니다.
- 로그인 진입점은 서비스 전용 이메일/비밀번호 폼을 사용합니다.
- 로그인 거부 페이지는 계정 존재 여부를 노출하지 않는 일반 복구 안내를 보여줍니다.
- 새 분석 페이지에는 세션 키 입력란이 없습니다.
- 분석용 원문은 입력할 수 있지만, 프로필 저장은 명시적 동의 체크박스가 있어야 제출됩니다.
- 분석 실패 시 제공자/API 오류를 명확히 보여주고 가짜 결과를 만들지 않습니다.
- 계획 생성은 이미지 생성 켜기/끄기 상태를 보여주며, 이미지 생성이 꺼져 있거나 실패해도 계획 자체는 실패하지 않습니다.

## AI/GMS 점검

- `GMS_KEY`가 없으면 FastAPI AI 엔드포인트가 제공자 미설정 오류를 명확히 반환합니다.
- `GMS_KEY`가 있으면 전체 분석은 핵심 LLM 호출 1회로 실행됩니다.
- 계획 생성은 사용자가 요청할 때만 실행되며, 이미 생성된 계획에는 멱등적으로 동작합니다.
- 면접 질문과 답변 초안은 함께 생성되고, 첫 성공 뒤에는 멱등적으로 동작합니다.
- 텍스트 호출은 재시도 가능한 실패에 한해 한 번만 재시도한 뒤 명확히 실패합니다.

## Codex 세션 복구 참고

Codex가 컨텍스트 압축 중 `401 token_revoked`를 표시하면 이 앱의 문제가 아니라 Codex/ChatGPT OAuth 세션 문제입니다. 아래 명령으로 확인합니다.

```powershell
codex.cmd login status
codex.cmd doctor --summary --ascii
```

반복되면 로컬 Codex 로그인을 갱신합니다.

```powershell
codex.cmd logout
codex.cmd login --device-auth
codex.cmd resume 019e7d50-cd9c-7151-91a1-35b80a386d7a
```

설치된 토큰 저장 훅은 로컬에서 큰 명령 출력을 SQLite에 저장할 뿐, 원격 컨텍스트 압축 API를 호출하지 않습니다.

## GMS Credit Guardrails

- Text generation does not auto-retry after a paid GMS response.
- Oversized aggregate text input and image prompts fail before any GMS request.
- Duplicate core-analysis inputs reuse completed output or block an already failed/in-progress request.
- Plan and interview generation use short in-flight locks per analysis.
- Repeated provider failures open a short Django-side cooldown circuit before new requests reach FastAPI/GMS.
