from __future__ import annotations

import json
from collections.abc import Callable, Iterator

import httpx
import pytest
from fastapi.testclient import TestClient

from app.gms_client import GMSClient
from app.main import create_app, get_gms_client
from app.settings import IMAGE_ENDPOINT, TEXT_ENDPOINT, get_settings


SERVICE_HEADERS = {"Authorization": "Bearer dev-ai-service-token"}


@pytest.fixture(autouse=True)
def clear_settings_cache() -> Iterator[None]:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.delenv("GMS_KEY", raising=False)
    get_settings.cache_clear()
    with TestClient(create_app()) as test_client:
        yield test_client


def core_analysis_payload() -> dict[str, object]:
    return {
        "job_posting": {
            "raw_text": "Django 기반 API 설계와 운영 경험이 필요합니다.",
        },
        "applicant": {
            "tech_stacks": ["Python", "Django"],
            "project_experiences": [],
            "resume_text": "Django API 프로젝트 경험이 있습니다.",
            "cover_letter_text": "백엔드 개발 역량을 강화해 왔습니다.",
            "desired_roles": ["백엔드 개발자"],
            "desired_industries": ["AI"],
            "career_level": "junior",
            "process_types": ["interview"],
        },
        "language": "ko",
    }


def sample_core_analysis_data() -> dict[str, object]:
    return {
        "generation_method": "ai",
        "summary": "공고는 Django 기반 백엔드 경험을 요구합니다.",
        "recommendation": "배포 경험 보강이 우선입니다.",
        "required_skills": [
            {
                "skill_key": "req_1",
                "skill_name": "Django",
                "category": "technical",
                "description": "Django API 개발",
                "importance": 5,
                "evidence": "공고에 Django 요구가 명시되어 있습니다.",
                "confidence": 0.9,
            }
        ],
        "user_skills": [
            {
                "skill_key": "usr_1",
                "skill_name": "Python",
                "category": "technical",
                "description": "Python API 개발",
                "proficiency": 4,
                "evidence": "이력서에 Python 프로젝트 경험이 있습니다.",
                "confidence": 0.82,
            }
        ],
        "skill_gaps": [
            {
                "gap_key": "gap_1",
                "skill_name": "Cloud Deployment",
                "gap_level": 4,
                "priority": 1,
                "reason": "배포 경험의 근거가 부족합니다.",
                "recommendation": "클라우드 배포 실습 결과를 추가하세요.",
                "required_skill_key": "req_1",
                "user_skill_key": "usr_1",
                "evidence_source_keys": ["ev_1"],
            }
        ],
        "evidence_sources": [
            {
                "evidence_key": "ev_1",
                "source_type": "job_posting",
                "title": "채용 공고",
                "url": "https://example.com/jobs/123",
                "summary": "배포 및 운영 경험을 요구합니다.",
            }
        ],
        "warnings": ["배포 경험 증거가 부족합니다."],
    }


def sample_plan_data() -> dict[str, object]:
    weeks = [
        {"week_no": 1, "goal": "Django 기초 보강", "focus_gap_keys": ["gap_1"]},
        {"week_no": 2, "goal": "API 설계 훈련", "focus_gap_keys": ["gap_1"]},
        {"week_no": 3, "goal": "테스트 자동화", "focus_gap_keys": ["gap_1"]},
        {"week_no": 4, "goal": "배포 리허설", "focus_gap_keys": ["gap_1"]},
    ]
    tasks: list[dict[str, object]] = []
    for week_no in range(1, 5):
        for day_no in range(1, 4):
            tasks.append(
                {
                    "week_no": week_no,
                    "day_no": day_no,
                    "title": f"{week_no}주차 {day_no}일차 과제",
                    "description": "갭 보완 과제를 수행합니다.",
                    "related_gap_key": "gap_1",
                }
            )
    return {
        "generation_method": "ai",
        "weeks": weeks,
        "tasks": tasks,
        "warnings": [],
    }


def sample_interview_data() -> dict[str, object]:
    questions = []
    answer_drafts = []
    for index in range(1, 6):
        question_key = f"q_{index}"
        questions.append(
            {
                "question_key": question_key,
                "question": f"Django 프로젝트에서 맡은 역할을 설명해 주세요. {index}",
                "intent": "사용자 보유 기술 근거를 확인합니다.",
                "related_skill_key": "usr_1",
                "related_gap_key": None,
                "confidence": 0.8,
                "evidence_source_keys": ["ev_1"],
                "evaluation_reason": "사용자 기술 경험과 공고 요구사항의 연결을 평가합니다.",
            }
        )
        answer_drafts.append(
            {
                "question_key": question_key,
                "draft": (
                    "STAR 구조로 답변합니다. 상황: Django API 개선이 필요했습니다. "
                    "과제: 안정적인 백엔드 기능을 구현해야 했습니다. "
                    "행동: 테스트와 리뷰를 통해 문제를 해결했습니다. "
                    "결과: 서비스 안정성이 개선되었습니다."
                ),
                "source_project": "Django API 프로젝트",
                "highlight_skill": "Python",
                "related_gap_key": "gap_1",
                "confidence": 0.78,
                "evidence_source_keys": ["ev_1"],
                "evaluation_reason": "구체적인 행동과 결과를 포함해 답변 완성도를 높입니다.",
            }
        )
    return {
        "generation_method": "ai",
        "questions": questions,
        "answer_drafts": answer_drafts,
        "warnings": [],
    }


def wrap_chat_response(data: dict[str, object]) -> dict[str, object]:
    return {
        "choices": [
            {
                "message": {
                    "content": json.dumps(data, ensure_ascii=False),
                }
            }
        ],
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 20,
            "total_tokens": 30,
        },
    }


def mock_gms_client(
    monkeypatch: pytest.MonkeyPatch,
    *,
    enable_image_generation: bool = False,
    handler: Callable[[httpx.Request], httpx.Response],
) -> tuple[TestClient, list[str]]:
    monkeypatch.setenv("GMS_KEY", "test-key")
    monkeypatch.setenv(
        "ENABLE_IMAGE_GENERATION",
        "true" if enable_image_generation else "false",
    )
    get_settings.cache_clear()

    app = create_app()
    calls: list[str] = []

    def transport_handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return handler(request)

    app.dependency_overrides[get_gms_client] = lambda: GMSClient(
        get_settings(),
        transport=httpx.MockTransport(transport_handler),
    )
    return TestClient(app), calls


def test_contract_routes_exist() -> None:
    app = create_app()
    routes = {(route.path, tuple(sorted(route.methods or []))) for route in app.routes}

    assert ("/health", ("GET",)) in routes
    assert ("/api/v1/analyze/full", ("POST",)) in routes
    assert ("/api/v1/generate/plan", ("POST",)) in routes
    assert ("/api/v1/generate/interview-prep", ("POST",)) in routes
    assert ("/api/v1/generate/image", ("POST",)) in routes


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_missing_gms_key_returns_dependency_error(client: TestClient) -> None:
    health_response = client.get("/health")
    response = client.post(
        "/api/v1/analyze/full",
        json=core_analysis_payload(),
        headers=SERVICE_HEADERS,
    )

    assert health_response.status_code == 200
    assert response.status_code == 503
    body = response.json()
    assert body["operation"] == "core_analysis"
    assert body["status"] == "failed"
    assert body["attempt"] == 0
    assert body["data"] is None
    assert body["error"] == {
        "code": "dependency_not_configured",
        "message": "GMS_KEY is not configured.",
        "retryable": False,
    }


def test_ai_routes_require_django_service_auth(client: TestClient) -> None:
    response = client.post("/api/v1/analyze/full", json=core_analysis_payload())

    assert response.status_code == 401
    assert response.json()["detail"] == "Django service authentication is required."


def test_successful_core_analysis_response_validates_stable_keys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == TEXT_ENDPOINT
        assert request.headers["authorization"] == "Bearer test-key"

        payload = json.loads(request.content.decode("utf-8"))
        assert payload["model"] == "gpt-5-nano"
        assert payload["messages"][0]["role"] == "developer"
        assert "한국어" in payload["messages"][0]["content"]
        assert "JSON 객체만" in payload["messages"][0]["content"]
        assert "마크다운" in payload["messages"][0]["content"]
        assert "없는 경험" in payload["messages"][0]["content"]
        assert "confidence를 낮게" in payload["messages"][0]["content"]
        return httpx.Response(200, json=wrap_chat_response(sample_core_analysis_data()))

    client, calls = mock_gms_client(monkeypatch, handler=handler)
    with client:
        response = client.post(
            "/api/v1/analyze/full",
            json=core_analysis_payload(),
            headers=SERVICE_HEADERS,
        )

    assert response.status_code == 200
    assert calls == [TEXT_ENDPOINT]
    body = response.json()
    assert body["status"] == "succeeded"
    assert body["model"] == "gpt-5-nano"
    assert body["usage"]["total_tokens"] == 30
    assert body["data"]["generation_method"] == "ai"
    assert body["data"]["required_skills"][0]["skill_key"] == "req_1"
    assert body["data"]["user_skills"][0]["skill_key"] == "usr_1"
    assert body["data"]["skill_gaps"][0]["gap_key"] == "gap_1"
    assert body["data"]["skill_gaps"][0]["required_skill_key"] == "req_1"
    assert body["data"]["skill_gaps"][0]["evidence_source_keys"] == ["ev_1"]
    assert body["data"]["evidence_sources"][0]["evidence_key"] == "ev_1"


def test_interview_prep_accepts_user_skill_reference(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == TEXT_ENDPOINT
        return httpx.Response(200, json=wrap_chat_response(sample_interview_data()))

    payload = core_analysis_payload()
    client, calls = mock_gms_client(monkeypatch, handler=handler)
    with client:
        response = client.post(
            "/api/v1/generate/interview-prep",
            json={
                "analysis": sample_core_analysis_data(),
                "applicant": payload["applicant"],
                "language": "ko",
            },
            headers=SERVICE_HEADERS,
        )

    assert response.status_code == 200
    assert calls == [TEXT_ENDPOINT]
    body = response.json()
    assert body["status"] == "succeeded"
    assert body["data"]["questions"][0]["related_skill_key"] == "usr_1"


def test_plan_image_disabled_by_server_never_calls_image_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == TEXT_ENDPOINT:
            return httpx.Response(200, json=wrap_chat_response(sample_plan_data()))
        if str(request.url) == IMAGE_ENDPOINT:
            raise AssertionError("image endpoint should not be called")
        raise AssertionError(f"unexpected url: {request.url}")

    client, calls = mock_gms_client(
        monkeypatch,
        enable_image_generation=False,
        handler=handler,
    )
    with client:
        response = client.post(
            "/api/v1/generate/plan",
            json={
                "analysis": sample_core_analysis_data(),
                "generate_image": True,
                "language": "ko",
            },
            headers=SERVICE_HEADERS,
        )

    assert response.status_code == 200
    assert calls.count(TEXT_ENDPOINT) == 1
    assert calls.count(IMAGE_ENDPOINT) == 0
    body = response.json()
    assert body["status"] == "succeeded"
    assert body["data"]["image"]["requested"] is True
    assert body["data"]["image"]["enabled"] is False
    assert body["data"]["image"]["status"] == "disabled_server"
    assert body["data"]["image"]["error_code"] == "image_generation_disabled"
