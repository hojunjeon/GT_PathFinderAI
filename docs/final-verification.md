# PathFinder AI 최종 검증

검증일: 2026-06-01

## 실행 구조

- Vue 프론트엔드는 `http://127.0.0.1:5173`에서 실행됩니다.
- Django API는 `http://127.0.0.1:8080`에서 실행됩니다.
- Vue는 Django만 호출합니다.
- Django가 서비스 전용 이메일/비밀번호 세션 인증, CSRF, 데이터베이스 쓰기, 사용자 소유권, 동의 기록, 감사 로그, AI 오케스트레이션을 담당합니다.
- FastAPI는 상태를 저장하지 않으며 AI 라우트는 `AI_SERVICE_TOKEN`으로 보호됩니다.
- Docker는 프론트엔드와 Django만 호스트에 공개합니다. PostgreSQL, Redis, FastAPI는 내부 네트워크에 둡니다.

## 요구사항 확인

- 서비스 로그인 전용: Google OAuth와 allauth 라우트는 설치하지 않으며, 사용자 인증은 서비스 회원가입/로그인/세션 엔드포인트를 사용합니다.
- 로그인 사용자 전용: 대시보드, 프로필, 새 분석, 분석 상세, 채용공고 API, 분석 API는 인증된 서비스 사용자만 접근합니다.
- 세션 키 제거: 테스트/명세 문서를 제외한 앱 소스에서 `session_key`가 발견되지 않습니다.
- 규칙 기반 생성 제거: 백엔드 앱 소스에서 `rule_based`, `template_fallback`, `mock_result`, `fake_result`가 발견되지 않습니다.
- GMS 전용: FastAPI는 모델 호출에 `GMS_KEY`를 사용합니다.
- LLM 사용 최소화: 전체 분석은 핵심 LLM 호출 1회로 실행하고, 계획/면접 생성은 사용자가 요청할 때 멱등적으로 실행됩니다.
- 실패 동작: 텍스트 AI 실패는 재시도 가능한 경우 한 번만 재시도한 뒤 명확한 오류를 반환합니다. 이미지 실패는 계획 실패로 전파하지 않고 계획 결과에 상태를 표시합니다.
- 이미지 생성 제어: 전역 `ENABLE_IMAGE_GENERATION`과 요청별 `generate_image`를 함께 사용합니다.
- 문서 동의: 분석 스냅샷에는 원문을 저장하지 않습니다. 프로필 저장은 명시적 동의가 필요하며 삭제할 수 있습니다.

## 검증 명령

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\smoke.ps1
```

결과:

- Django 시스템 체크: 통과
- Django 테스트: 101개 통과
- FastAPI 테스트: 12개 통과
- 프론트엔드 테스트: 14개 통과
- 프론트엔드 프로덕션 빌드: 통과
- `npm audit --audit-level=moderate`: 취약점 0개
- 소스 가드: 통과

추가 확인:

- `python manage.py makemigrations --check --dry-run`: 변경 없음
- `codex.cmd login status`: ChatGPT 로그인 상태 확인
- `codex.cmd doctor --summary --ascii`: 17개 통과, 실패 0개

## 브라우저 확인

- 로그아웃 상태의 데스크톱 대시보드는 실제 앱 셸과 로그인 필요 상태를 렌더링합니다.
- `/analyses/new`, `/profile`은 로그아웃 상태에서 로그인 필요 상태를 보여줍니다.
- `/login`은 서비스 전용 이메일/비밀번호 로그인 및 회원가입 폼을 보여줍니다.
- `/login/rejected`는 일반적인 서비스 로그인 복구 안내를 보여줍니다.
- 모바일 로그인 화면은 주요 컨트롤 겹침 없이 렌더링됩니다.

## 참고

- 실제 AI 생성에는 `GMS_KEY`가 필요합니다.
- `AI_SERVICE_TOKEN`은 서비스 간 인증 토큰이므로 로컬 개발 환경 밖에서는 강한 값으로 바꿔야 합니다.
- 최종 검증은 요구사항, 보안, UX 체크리스트와 자동 테스트를 함께 기준으로 삼았습니다.

## GMS Credit Guardrails

- Text generation makes at most one outbound GMS request per operation.
- Oversized aggregate text input and image prompts fail locally before GMS.
- Duplicate core-analysis inputs do not create another paid call.
- Plan and interview generation are protected by in-flight locks.
- Provider cooldown opens after repeated provider failures and blocks new Django requests before FastAPI/GMS.
