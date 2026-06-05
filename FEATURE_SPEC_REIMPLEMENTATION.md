# PathFinder AI 재구현 기능 명세서

## 1. 목적

PathFinder AI는 채용공고와 지원자 정보를 비교해 취업 준비에 필요한 역량 Gap을 진단하고, Gap 기반 산출물까지 생성하는 웹 서비스다. 새 구현체는 기술 스택을 바꿀 수 있지만, 이 문서의 사용자 기능, 데이터 계약, API 흐름, 개인정보 원칙, fallback 동작은 동일하게 유지해야 한다.

## 2. 범위

### 2.1 포함 기능

- 채용공고 등록 및 목록 조회
- 지원자 분석 입력 등록
- 이력서/자기소개서 텍스트 Guardrail 검사
- 채용공고 기반 요구역량 추출
- 지원자 입력 기반 보유역량 추출
- 요구역량과 보유역량 비교를 통한 Skill Gap 분석
- 분석 상세 조회 및 세션 기반 히스토리 조회
- Gap 기반 4주 준비 플랜 생성
- Gap 기반 면접 예상 질문 생성
- 면접 질문 기반 답변 초안 생성
- 4주 플랜용 이미지 생성 또는 fallback 이미지 제공
- AI 호출 실패 시 mock/rule/template fallback 제공

### 2.2 제외 기능

- 회원가입, 로그인, 권한 관리
- 채용공고 URL 본문 자동 크롤링
- 이력서/자기소개서 원문 영구 저장
- 결제, 알림, 외부 캘린더 연동
- 생성 결과 수동 편집 및 버전 관리

## 3. 사용자 시나리오

### 3.1 신규 분석 실행

1. 사용자는 채용공고 정보를 입력한다.
   - 회사명
   - 직무명
   - 출처 URL
   - 채용공고 원문
2. 사용자는 지원자 정보를 입력한다.
   - 세션 키
   - 기술 스택
   - 이력서 텍스트
   - 자기소개서 텍스트
   - 프로젝트 경험
   - 준비 전형 유형
3. 사용자가 분석 실행을 누른다.
4. 시스템은 채용공고를 저장한다.
5. 시스템은 이력서/자기소개서 텍스트를 Guardrail로 검사한다.
6. Guardrail 통과 시 지원자 입력을 저장하되, 이력서/자기소개서 원문은 저장하지 않는다.
7. 시스템은 보유역량을 추출한다.
8. 시스템은 요구역량이 없으면 채용공고에서 자동 추출한다.
9. 시스템은 요구역량과 보유역량을 비교해 Gap을 생성한다.
10. 시스템은 분석 결과 화면으로 이동하고, 요구역량 수, 보유역량 수, Gap 수, 생성 방식을 표시한다.

현재 UI 호환 기준:

- 사용자는 `분석 실행` 버튼 한 번으로 위 흐름을 실행한다.
- README의 단계 설명과 달리 현재 UI는 공고 등록, 요구역량 분석, 보유역량 분석 버튼을 분리하지 않는다.
- 화면의 API 상태 문구는 실제 health check 결과가 아니라 로딩 상태 기반 문구다.

### 3.2 생성 산출물 요청

분석이 완료된 사용자는 다음 산출물을 개별 버튼으로 생성할 수 있다.

- 4주 플랜
- 면접 예상 질문
- 답변 초안

답변 초안 생성 시 면접 질문이 아직 없으면 질문을 먼저 생성한 뒤 답변 초안을 생성해야 한다.

### 3.3 히스토리 조회

1. 사용자는 히스토리 화면에서 분석 목록을 조회한다.
2. 세션 키가 있으면 해당 세션의 분석만 조회한다.
3. 히스토리 항목을 선택하면 분석 상세, 플랜, 질문, 답변 초안을 다시 불러온다.

## 4. 화면 명세

### 4.1 입력 화면

입력 화면은 채용공고 입력 영역과 지원자 정보 입력 영역으로 구성한다.

채용공고 입력 필드:

- 회사명: 선택
- 직무명: 선택
- 출처 URL: 선택, URL 형식 권장
- 채용공고 원문: 필수

지원자 입력 필드:

- 세션 키: 선택
- 기술 스택: 쉼표 구분 문자열 또는 배열
- 이력서 텍스트: 선택
- 자기소개서 텍스트: 선택
- 프로젝트 경험: 텍스트 또는 구조화 객체
- 전형 유형: 하나 이상 선택
  - `interview`
  - `coding_test`
  - `job_test`
  - `assignment`

필수 UI 동작:

- 분석 실행 중 로딩 상태 표시
- 요청 중 주요 액션 버튼 비활성화
- API 오류 또는 Guardrail 차단 시 사용자에게 오류 메시지 표시
- 성공/실패 메시지는 짧게 표시한 뒤 자동으로 사라짐
- 분석 성공 시 결과 화면으로 이동
- 페이지 진입 시 히스토리 자동 조회

### 4.2 결과 화면

결과 화면은 다음 정보를 표시한다.

- 요구역량 개수
- 보유역량 개수
- Gap 개수
- 분석 생성 방식
- Gap 목록
  - 역량명
  - 우선순위
  - Gap 사유
  - 추천 학습 방향

생성 결과 영역은 탭 또는 동등한 탐색 구조로 제공한다.

- 플랜
- 질문
- 답변

### 4.3 히스토리 화면

히스토리 화면은 분석 목록을 최신순으로 표시한다.

항목별 표시 정보:

- 분석 ID
- 회사명
- 직무명
- 세션 키
- 생성일시

항목 선택 시 분석 상세를 조회해 결과 화면에 복원한다.

## 4.4 기본 프론트엔드 API 설정

기존 프론트엔드의 기본 API 대상은 다음 값이다.

```text
http://127.0.0.1:8080/api
```

재구현 시 같은 화면을 유지한다면 사용자가 이 값을 수정할 수 있는 입력 필드를 제공한다.

## 5. 데이터 모델 명세

구현 기술과 DB는 변경할 수 있으나 아래 엔티티 관계와 저장 데이터는 유지한다.

### 5.1 JobPosting

채용공고 원문과 메타데이터를 저장한다.

필드:

- `id`
- `company_name`
- `job_title`
- `source_url`
- `raw_text`
- `created_at`

관계:

- `JobPosting` 1:N `RequiredSkill`
- `JobPosting` 1:N `AnalysisInput`
- `JobPosting` 1:N `Analysis`

### 5.2 AnalysisInput

지원자 분석 입력의 저장 가능한 부분만 저장한다.

필드:

- `id`
- `job_posting_id`
- `session_key`
- `extracted_summary`
- `tech_stacks`
- `project_experiences`
- `process_types`
- `created_at`

저장 금지 필드:

- `resume_text`
- `cover_letter_text`

관계:

- `AnalysisInput` 1:N `UserSkill`
- `AnalysisInput` 1:N `Analysis`

### 5.3 Skill

요구역량과 보유역량이 공유하는 기술 마스터다.

필드:

- `id`
- `name`
- `category`
- `description`

`name`은 중복 저장을 피해야 한다.

### 5.4 RequiredSkill

채용공고에서 추출한 요구역량이다.

필드:

- `id`
- `job_posting_id`
- `skill_id`
- `importance`: 1-5
- `evidence`
- `generation_method`: `ai`, `mock`, `rule_based`, `template` 중 하나
- `confidence`: 0.0-1.0

### 5.5 UserSkill

지원자 입력에서 추출한 보유역량이다.

필드:

- `id`
- `analysis_input_id`
- `skill_id`
- `proficiency`: 1-5
- `evidence`
- `generation_method`
- `confidence`

### 5.6 Analysis

하나의 Gap 분석 세션이다.

필드:

- `id`
- `job_posting_id`
- `analysis_input_id`
- `session_key`
- `generation_method`
- `created_at`

관계:

- `Analysis` 1:N `SkillGap`
- `Analysis` 1:N `EvidenceSource`
- `Analysis` 1:N `PreparationPlan`
- `Analysis` 1:N `InterviewQuestion`
- `Analysis` 1:N `AnswerDraft`

### 5.7 EvidenceSource

Gap 분석의 근거 자료다.

필드:

- `id`
- `analysis_id`
- `source_type`
- `title`
- `url`
- `summary`

### 5.8 SkillGap

요구역량 대비 부족한 역량이다.

필드:

- `id`
- `analysis_id`
- `skill_id`
- `gap_level`: 1-5
- `priority`: 숫자가 낮을수록 우선순위가 높음
- `reason`
- `recommendation`
- `related_evidence_ids`

### 5.9 PreparationPlan

분석 결과 기반 준비 플랜이다.

필드:

- `id`
- `analysis_id`
- `title`
- `summary`
- `image_url`
- `generation_method`
- `created_at`

`image_url`은 일반 URL과 `data:image/jpeg;base64,...` 형식의 인라인 데이터 URL을 모두 저장할 수 있어야 한다.

### 5.10 PlanTask

플랜의 일별 과제다.

필드:

- `id`
- `plan_id`
- `week_no`
- `day_no`
- `title`
- `description`
- `related_gap_id`
- `generation_method`

### 5.11 InterviewQuestion

Gap 기반 면접 예상 질문이다.

필드:

- `id`
- `analysis_id`
- `question`
- `intent`
- `related_skill_id`
- `related_gap_id`
- `evaluation_reason`
- `generation_method`
- `confidence`
- `evidence_source_ids`

### 5.12 AnswerDraft

면접 질문에 대한 답변 초안이다.

필드:

- `id`
- `analysis_id`
- `question_id`
- `draft`
- `source_project`
- `highlight_skill`
- `evaluation_reason`
- `generation_method`
- `confidence`
- `related_gap_id`
- `evidence_source_ids`

## 6. 외부 API 명세

외부 클라이언트는 기본적으로 Django 호환 API만 호출한다. Base URL은 `/api`다.

### 6.1 채용공고 등록

`POST /api/job-postings/`

Request:

```json
{
  "company_name": "삼성전자",
  "job_title": "AX 분야 개발자",
  "source_url": "https://example.com/jobs/123",
  "raw_text": "담당업무: AI 기반 업무 자동화 서비스 개발..."
}
```

Response 201:

```json
{
  "message": "채용공고 저장 성공",
  "job_posting_id": 1,
  "company_name": "삼성전자",
  "job_title": "AX 분야 개발자"
}
```

검증:

- `raw_text`가 없거나 빈 문자열이면 400 반환
- 오류 응답은 최소 `{ "error": "...", "field": "raw_text" }` 포함

### 6.2 채용공고 목록 조회

`GET /api/job-postings/`

Response 200:

```json
{
  "job_postings": [
    {
      "id": 1,
      "company_name": "삼성전자",
      "job_title": "AX 분야 개발자",
      "source_url": "https://example.com/jobs/123",
      "created_at": "2026-05-15T10:00:00+09:00"
    }
  ]
}
```

### 6.3 사용자 분석 입력 등록

`POST /api/analysis-inputs/`

Request:

```json
{
  "job_posting_id": 1,
  "session_key": "pf_demo_session",
  "resume_text": "Python, Django 기반 프로젝트 경험...",
  "cover_letter_text": "데이터 기반 문제 해결에 관심이 있습니다...",
  "tech_stacks": ["Python", "Django", "Vue", "SQL"],
  "project_experiences": [
    {
      "title": "AI 면접 질문 생성 서비스",
      "description": "채용공고를 기반으로 면접 질문을 생성하는 웹 서비스 개발",
      "tech_stacks": ["Django", "Vue"]
    }
  ],
  "process_types": ["interview", "coding_test"]
}
```

Response 201:

```json
{
  "message": "사용자 분석 입력 저장 성공",
  "analysis_input_id": 1,
  "user_skills_count": 5,
  "generation_method": "rule_based"
}
```

검증:

- `job_posting_id`가 존재하지 않으면 404
- `process_types`는 하나 이상이어야 한다.
- 허용되지 않은 `process_types` 값이 있으면 400과 `field: "process_types"` 반환
- `resume_text`, `cover_letter_text` 중 값이 있는 항목은 Guardrail 검사 대상
- Guardrail이 실패하면 400을 반환하고 `AnalysisInput`을 저장하지 않는다.
- Guardrail 서버 호출 자체가 실패하면 기존 구현과 동일하게 fail-open으로 처리한다. 즉, 경고만 남기고 분석 입력 저장을 계속 진행한다.

### 6.4 요구역량 재추출

`POST /api/job-postings/{job_posting_id}/required-skills/`

Response 201:

```json
{
  "job_posting_id": 1,
  "generation_method": "ai",
  "required_skills": [
    {
      "id": 1,
      "name": "Python",
      "category": "technical",
      "description": "Python 기반 개발 역량",
      "importance": 5,
      "evidence": "Python 기반 백엔드 서비스 개발 경험",
      "generation_method": "ai",
      "confidence": 0.95
    }
  ]
}
```

동작:

- 이미 요구역량이 존재하면 기존 결과를 재사용할 수 있다.
- 일반 분석 흐름에서는 이 API를 별도로 호출하지 않아도 `POST /api/analyses/`에서 자동 추출한다.

### 6.5 보유역량 조회

`GET /api/analysis-inputs/{analysis_input_id}/user-skills/`

Response 200:

```json
{
  "analysis_input_id": 1,
  "user_skills": [
    {
      "id": 1,
      "name": "Django",
      "category": "technical",
      "description": "Django REST API 구현 역량",
      "proficiency": 4,
      "evidence": "Django 기반 REST API 프로젝트 개발",
      "generation_method": "ai",
      "confidence": 0.8
    }
  ]
}
```

### 6.6 Gap 분석 실행

`POST /api/analyses/`

Request:

```json
{
  "job_posting_id": 1,
  "analysis_input_id": 1,
  "session_key": "pf_demo_session"
}
```

Response 201:

```json
{
  "analysis_id": 1,
  "status": "completed",
  "generation_method": "ai",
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
      "type": "generate_interview_questions",
      "method": "POST",
      "endpoint": "/api/analyses/1/interview-questions/"
    },
    {
      "type": "generate_answer_drafts",
      "method": "POST",
      "endpoint": "/api/analyses/1/answer-drafts/"
    }
  ]
}
```

검증:

- `job_posting_id`와 `analysis_input_id`가 모두 존재해야 한다.
- `analysis_input.job_posting_id`가 요청의 `job_posting_id`와 다르면 400과 `field: "analysis_input_id"` 반환
- 요구역량이 없으면 자동 추출
- 보유역량이 없으면 자동 추출
- 정상 응답에는 `next_actions`를 포함

### 6.7 분석 목록 조회

`GET /api/analyses/`

`GET /api/analyses/?session_key=pf_demo_session`

Response 200:

```json
{
  "analyses": [
    {
      "analysis_id": 1,
      "company_name": "삼성전자",
      "job_title": "AX 분야 개발자",
      "session_key": "pf_demo_session",
      "created_at": "2026-05-15T10:30:00+09:00"
    }
  ]
}
```

MVP 정책:

- 인증은 없다.
- `session_key`가 없으면 전체 목록을 반환한다.
- `session_key`가 있으면 해당 세션만 반환한다.

### 6.8 분석 상세 조회

`GET /api/analyses/{analysis_id}/`

Response 200:

```json
{
  "analysis_id": 1,
  "status": "completed",
  "generation_method": "ai",
  "job_posting": {},
  "required_skills": [],
  "user_skills": [],
  "skill_gaps": [],
  "evidence_sources": [],
  "plans": [],
  "interview_questions": [],
  "answer_drafts": [],
  "next_actions": []
}
```

### 6.9 4주 플랜 생성 및 조회

`POST /api/analyses/{analysis_id}/plans/`

Response 201:

```json
{
  "plan_id": 1,
  "generation_method": "ai",
  "image_url": "data:image/jpeg;base64,...",
  "weeks": [
    {
      "week_no": 1,
      "goal": "1주차 Gap 보완",
      "tasks": [
        {
          "day_no": 1,
          "title": "Django REST API 실습",
          "description": "Django API 서버를 구현하고 요청/응답을 검증한다.",
          "related_gap_id": 1,
          "generation_method": "ai"
        }
      ]
    }
  ]
}
```

`GET /api/analyses/{analysis_id}/plans/`

Response 200:

```json
{
  "plans": [],
  "weeks": []
}
```

동작:

- 같은 분석에 이미 플랜과 태스크가 있으면 기존 플랜을 반환한다.
- AI 플랜 생성 성공 후 이미지 생성을 시도한다.
- 이미지 생성 실패는 플랜 생성 실패로 처리하지 않는다.
- 기존 직렬화 기준으로 외부 응답의 주차 목표는 AI가 반환한 `week.goal`을 그대로 보존하지 않고 `N주차 Gap 보완` 형식으로 재구성될 수 있다.

### 6.10 면접 예상 질문 생성 및 조회

`POST /api/analyses/{analysis_id}/interview-questions/`

Response 201:

```json
{
  "analysis_id": 1,
  "generation_method": "ai",
  "questions": [
    {
      "id": 1,
      "question": "Django REST API 프로젝트에서 인증과 권한 처리를 어떻게 설계했나요?",
      "intent": "백엔드 설계 경험 확인",
      "related_skill_id": 1,
      "related_gap_id": 2,
      "generation_method": "ai",
      "confidence": 0.73,
      "evidence_source_ids": [1],
      "evaluation_reason": "직무 요구역량과 후보자의 경험 연결성을 검증하기 좋음"
    }
  ]
}
```

`GET /api/analyses/{analysis_id}/interview-questions/`

Response 200:

```json
{
  "questions": []
}
```

호환성 기준:

- AI 서버는 기본적으로 5개 질문을 생성할 수 있다.
- template fallback은 기존 구현 기준 10개 질문을 생성한다.
- 새 구현체는 최소 5개 이상의 질문을 반환해야 하며, 기존 fallback 호환을 위해 template 모드에서는 10개 반환을 권장한다.

### 6.11 답변 초안 생성 및 조회

`POST /api/analyses/{analysis_id}/answer-drafts/`

Request:

```json
{
  "question_id": 1
}
```

`question_id`는 선택이다. 없으면 분석의 상위 질문들을 대상으로 답변 초안을 생성한다.

Response 201:

```json
{
  "analysis_id": 1,
  "generation_method": "ai",
  "answer_drafts": [
    {
      "id": 1,
      "question_id": 1,
      "draft": "STAR 구조 기반 답변 초안...",
      "source_project": "AI 면접 질문 생성 서비스",
      "highlight_skill": "API 설계",
      "generation_method": "ai",
      "confidence": 0.7,
      "related_gap_id": 2,
      "evidence_source_ids": [1],
      "evaluation_reason": "행동과 결과가 명확하게 연결됨"
    }
  ]
}
```

`GET /api/analyses/{analysis_id}/answer-drafts/`

Response 200:

```json
{
  "answer_drafts": []
}
```

동작:

- 질문이 없으면 먼저 질문을 생성한다.
- `question_id`가 주어지고 해당 질문의 답변 초안이 이미 있으면 기존 초안을 반환한다.
- 선택 질문이 적더라도 기존 동작과 호환되도록 최대 5개 초안을 생성할 수 있다.
- 현재 구현은 존재하지 않는 `question_id`에 대해 엄격한 400을 반환하지 않을 수 있다. 동일 호환을 원하면 상위 질문 기반 생성으로 fallback하고, 더 엄격한 새 구현을 원하면 별도 호환 변경으로 기록한다.

### 6.12 근거 자료 추가

`POST /api/analyses/{analysis_id}/evidence-sources/`

Request:

```json
{
  "source_type": "tech_trend",
  "title": "Django REST Framework 공식 문서",
  "url": "https://www.django-rest-framework.org/",
  "summary": "Serializer와 ViewSet 사용 참고 자료"
}
```

Response 201:

```json
{
  "evidence_source_id": 1
}
```

## 7. 내부 AI API 명세

내부 AI API는 외부 클라이언트가 직접 호출하지 않아도 된다. 새 구현체가 단일 서버로 합쳐지더라도 동일한 기능 경계를 유지해야 한다.

### 7.1 Guardrail

`POST /api/v1/chat/guardrail`

Request:

```json
{
  "text": "사용자 입력 텍스트"
}
```

Response:

```json
{
  "result": true,
  "reason": "Input text passed all safety, content, and professional standard guardrails."
}
```

부적절한 입력이면 `result: false`와 차단 사유를 반환한다.

### 7.1.1 Health Check

`GET /health`

Response:

```json
{
  "status": "ok"
}
```

### 7.2 요구역량 분석

`POST /api/v1/analyze/required-skills`

Request:

```json
{
  "job_posting": "채용공고 원문"
}
```

Response:

```json
{
  "required_skills": [
    {
      "skill_name": "Python",
      "importance": 5,
      "evidence": "공고 내 근거 문장",
      "confidence": 0.95
    }
  ],
  "generation_method": "ai"
}
```

### 7.3 보유역량 분석

`POST /api/v1/analyze/user-skills`

Request:

```json
{
  "analysis_input": "이력서와 자기소개서 임시 결합 텍스트",
  "tech_stacks": ["Python", "Django"],
  "project_experiences": []
}
```

Response:

```json
{
  "user_skills": [
    {
      "skill_name": "Django",
      "proficiency": 4,
      "evidence": "프로젝트 기반 근거",
      "confidence": 0.9
    }
  ],
  "generation_method": "ai"
}
```

### 7.4 Gap 분석

`POST /api/v1/analyze/gaps`

Request:

```json
{
  "required_skills": [],
  "user_skills": []
}
```

Response:

```json
{
  "skill_gaps": [
    {
      "skill_name": "Cloud Deployment",
      "gap_level": 4,
      "priority": 1,
      "reason": "요구 대비 경험 근거 부족",
      "recommendation": "배포 실습과 운영 로그 정리"
    }
  ],
  "evidence_sources": [
    {
      "source_type": "job_posting",
      "title": "채용공고 원문",
      "url": "https://example.com/jobs/123",
      "summary": "클라우드 운영 경험 우대"
    }
  ],
  "generation_method": "ai"
}
```

### 7.5 플랜 생성

`POST /api/v1/generate/plan`

Request:

```json
{
  "skill_gaps": []
}
```

Response:

```json
{
  "weeks": [
    {
      "week_no": 1,
      "goal": "백엔드 핵심 Gap 보완",
      "days": [
        {
          "day_no": 1,
          "title": "Django REST API 복습",
          "description": "실습 과제 설명",
          "related_gap_name": "Django"
        }
      ]
    }
  ],
  "generation_method": "ai"
}
```

품질 기준:

- 목표는 4주 분량이다.
- AI 생성은 Day 1-28 일별 과제를 목표로 한다.
- 기존 template fallback은 주당 3개, 총 12개 태스크를 생성한다. 호환성 검증에서는 최소 12개 이상을 허용한다.

### 7.6 질문 생성

`POST /api/v1/generate/questions`

Request:

```json
{
  "job_title": "AX 분야 개발자",
  "skill_gaps": []
}
```

Response:

```json
{
  "questions": [
    {
      "question": "질문 본문",
      "intent": "평가 의도",
      "related_skill_name": "Django",
      "confidence": 0.9,
      "evaluation_reason": "한국어 평가 이유"
    }
  ],
  "generation_method": "ai"
}
```

### 7.7 답변 초안 생성

`POST /api/v1/generate/drafts`

Request:

```json
{
  "questions": [
    {
      "id": 1,
      "question": "질문 본문",
      "intent": "평가 의도",
      "related_skill_name": "Django"
    }
  ],
  "project_experiences": []
}
```

Response:

```json
{
  "drafts": [
    {
      "question_id": 1,
      "draft": "STAR 방식 한국어 답변 초안",
      "source_project": "PathFinder",
      "highlight_skill": "Django",
      "confidence": 0.88,
      "evaluation_reason": "설득력 있는 이유"
    }
  ],
  "generation_method": "ai"
}
```

### 7.8 이미지 생성

`POST /api/v1/generate/image`

Request:

```json
{
  "plan_id": 1,
  "goal": "4주 준비 플랜",
  "weeks_summary": "1주차: Django, 2주차: Testing"
}
```

Response:

```json
{
  "image_url": "data:image/jpeg;base64,...",
  "generation_method": "ai"
}
```

fallback 응답은 외부 이미지 URL과 `generation_method: "fallback"`을 사용할 수 있다.

## 8. AI 및 Fallback 요구사항

### 8.1 생성 방식 값

모든 분석/생성 결과는 가능한 경우 `generation_method`를 포함한다.

허용 값:

- `ai`: 실제 LLM 또는 이미지 모델 호출 성공
- `mock`: AI 서버 내부 mock fallback
- `rule_based`: Django 호환 계층의 키워드 기반 분석
- `template`: Django 호환 계층의 템플릿 기반 생성
- `fallback`: 이미지 생성 실패 시 맥락 기반 이미지 대체

### 8.2 LLM 구조화 출력

AI 응답은 자연어 문장만 반환하면 안 된다. 각 기능은 명세된 JSON 구조에 맞는 필드를 반환해야 한다.

필수 공통 품질:

- 역량명은 표준화된 이름 사용
- 중요도, 숙련도, Gap 수준은 1-5 범위
- 신뢰도는 0.0-1.0 범위
- 질문과 답변 초안에는 한국어 `evaluation_reason` 포함
- 답변 초안은 STAR 방식의 구조를 반영

### 8.3 장애 허용

AI 서버, 모델 API, 이미지 API가 실패해도 전체 서비스는 중단되면 안 된다.

필수 fallback:

- 요구역량 추출 실패: rule-based 최소 5개 요구역량 생성
- 보유역량 추출 실패: rule-based 최소 5개 보유역량 생성
- Gap 분석 실패: rule-based 최소 3개 Gap 생성
- 플랜 생성 실패: template 플랜 생성
- 질문 생성 실패: template 질문 생성
- 답변 초안 생성 실패: template 답변 생성
- 이미지 생성 실패: 빈 문자열 또는 맥락 기반 fallback 이미지 URL 허용

### 8.4 캐시 및 중복 생성 정책

- `POST /api/job-postings/`는 호출마다 새 채용공고를 생성한다.
- `POST /api/analysis-inputs/`는 호출마다 새 분석 입력을 생성한다.
- `POST /api/analyses/`는 호출마다 새 분석 세션을 생성한다.
- 요구역량과 보유역량은 기존 추출 결과가 있으면 재사용할 수 있다.
- 플랜, 질문, 답변 초안은 같은 분석에 기존 하위 리소스가 있으면 기존 데이터를 재사용한다.
- 이 정책은 엄밀한 HTTP idempotency가 아니라 기존 구현의 캐시형 동작이다.

## 9. 개인정보 및 안전성 요구사항

- 이력서 원문과 자기소개서 원문은 DB에 저장하지 않는다.
- 원문은 Guardrail 및 역량 추출 요청 처리 중에만 메모리에서 사용한다.
- DB에는 추출 결과, 요약, 역량, Gap, 근거, 플랜, 질문, 답변 초안만 저장한다.
- Guardrail이 `result: false`를 반환하면 분석 입력을 저장하지 않는다.
- LLM API Key 또는 GMS Key는 서버 환경변수에서만 읽고 클라이언트에 노출하지 않는다.
- 프론트엔드는 AI 서버를 직접 호출하지 않고 외부 API 계층만 호출하는 구조를 기본으로 한다.

## 10. 오류 응답 기준

대표 오류 형식:

```json
{
  "error": "오류 메시지",
  "field": "문제가 있는 필드명"
}
```

상태 코드:

- 400: 필수값 누락, 유효하지 않은 전형 유형, Guardrail 차단, 공고와 분석 입력 불일치
- 404: 존재하지 않는 리소스
- 422: 분석에 필요한 데이터 부족
- 500: fallback으로도 처리할 수 없는 서버 내부 오류

주의:

- 현재 구현의 일부 404/검증 오류는 `{ "error": ... }`가 아니라 프레임워크 기본 `{ "detail": ... }` 형식일 수 있다.
- 새 구현에서 오류 형식을 통일해도 되지만, 기존 프론트엔드와 테스트 호환이 필요한 필드는 `error`, `field`를 유지한다.

## 11. 인수 기준

### 11.1 핵심 API

- `raw_text` 없이 채용공고 등록 시 400을 반환한다.
- 정상 채용공고 등록 시 `job_posting_id`를 반환한다.
- 지원자 분석 입력 등록 시 보유역량을 5개 이상 생성한다.
- 지원자 분석 입력 저장 후 DB 모델에 `resume_text`, `cover_letter_text` 원문 필드가 없어야 한다.
- Guardrail 차단 시 400을 반환하고 분석 입력을 저장하지 않는다.
- Gap 분석 실행 시 요구역량이 없으면 자동 추출한다.
- Gap 분석 정상 응답은 요구역량 5개 이상, 보유역량 5개 이상, Gap 3개 이상을 포함한다.
- Gap 분석 응답은 `next_actions`를 포함한다.
- 공고와 분석 입력이 서로 다른 공고에 연결되어 있으면 400을 반환한다.

### 11.2 생성 기능

- 플랜 생성은 `weeks`를 반환한다.
- 플랜 응답은 `generation_method`를 포함한다.
- 플랜 이미지 URL은 일반 URL 또는 `data:image/jpeg;base64,...`를 저장할 수 있다.
- 질문 생성은 `questions`를 반환하고 각 질문에 `related_gap_id`, `confidence`, `evaluation_reason`을 포함한다.
- 답변 초안 생성은 `answer_drafts`를 반환하고 각 초안에 `evidence_source_ids`, `confidence`, `evaluation_reason`을 포함한다.
- 동일 분석에 이미 생성된 플랜/질문/답변이 있으면 중복 생성 대신 기존 데이터를 재사용할 수 있다.

### 11.3 히스토리

- `GET /api/analyses/`는 MVP에서 전체 분석 목록을 반환한다.
- `GET /api/analyses/?session_key=...`는 해당 세션 결과만 반환한다.
- 분석 상세 조회는 분석 핵심 결과와 생성 산출물을 함께 반환한다.

### 11.4 AI 설정

- `GMS_KEY`가 있으면 OpenAI 호환 GMS 게이트웨이 키로 우선 사용한다.
- `OPENAI_API_KEY`는 fallback 키로 사용할 수 있다.
- `TEXT_MODEL` 또는 `LLM_MODEL`로 텍스트 모델명을 재정의할 수 있다.
- 기본 텍스트 모델은 `gpt-5-nano` 호환값을 사용한다.
- 이미지 생성은 `GMS_KEY`, `GMS_API_KEY`, `GEMINI_API_KEY`, `OPENAI_API_KEY` 순으로 키를 확인할 수 있다.

## 12. 기존 문서와 실제 구현 차이

재구현 기준은 기존 README보다 실제 코드와 테스트에 더 가깝게 잡는다.

- README는 텍스트 모델을 GPT-4o-mini로 설명하지만, 테스트 기준 기본 모델은 `gpt-5-nano`다.
- README 흐름도 일부는 `/analyze/...`로 표기하지만 실제 내부 AI API는 `/api/v1/...` prefix를 사용한다.
- README는 질문 10개 생성을 강조하지만 FastAPI AI/mock 경로는 5개, Django template fallback은 10개를 반환한다.
- README는 4주 Day 1-28 플랜을 강조하지만 template fallback은 4주 x 주당 3개 태스크, 총 12개 태스크를 생성한다.
- 문서상 `process_types`는 분석 맥락처럼 보이지만 현재 Gap 분석 AI payload에는 직접 포함되지 않는다.
- 이미지 서비스 내부 fallback은 Unsplash URL을 반환하지만, Django에서 이미지 엔드포인트 호출 자체가 실패하면 최종 `image_url`은 빈 문자열일 수 있다.
- `EvidenceSource` 추가 API는 문서상 구조화 입력을 기대하지만 실제 구현은 모든 필드에 기본값 또는 빈 문자열을 허용한다.

## 13. 재구현 시 호환성 주의사항

- 외부 클라이언트 계약은 `/api` 기준 Django 호환 API를 유지한다.
- 내부 AI 서버를 별도로 두지 않아도 되지만, 기능 경계는 유지한다.
- `generation_method`는 UI와 테스트에서 사용하므로 누락하지 않는다.
- `confidence`, `evaluation_reason`, `evidence_source_ids`는 생성 결과 품질과 검증 기준에 포함된다.
- 분석 상세 응답의 필드명은 기존 프론트엔드가 기대하는 이름과 맞춰야 한다.
- `process_types` 허용 값은 변경하지 않는다.
- 세션 키는 인증이 아니며 MVP 히스토리 필터 용도다.
- 같은 분석에서 생성 API를 반복 호출할 때 중복 데이터가 무한히 쌓이지 않도록 캐시 또는 재사용 정책을 둔다.
- Gap, 질문, 플랜 연결은 역량명 문자열 매칭에 의존할 수 있다. 새 구현에서는 같은 이름 정규화 규칙을 두거나 명시적 ID 매핑으로 개선하되 응답의 `related_gap_id`가 최대한 채워지도록 한다.
