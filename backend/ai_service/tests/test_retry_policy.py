from __future__ import annotations

import asyncio
import json

import httpx
import respx
from httpx import Response

from app.gms_client import GMSClient
from app.schemas import CoreAnalysisData
from app.settings import IMAGE_ENDPOINT, Settings, TEXT_ENDPOINT
from tests.test_ai_contracts import sample_core_analysis_data


def client_with_key() -> GMSClient:
    return GMSClient(Settings(GMS_KEY="test-key"))


@respx.mock
def test_invalid_json_does_not_retry_after_billable_response() -> None:
    route = respx.post(TEXT_ENDPOINT).mock(
        return_value=Response(
            200,
            json={
                "choices": [{"message": {"content": "not-json"}}],
                "usage": {},
            },
        )
    )

    response = asyncio.run(
        client_with_key().chat_json(
            [{"role": "user", "content": "{}"}],
            response_model=CoreAnalysisData,
            operation="core_analysis",
        )
    )

    assert route.call_count == 1
    assert response.status == "failed"
    assert response.attempt == 1
    assert response.data is None
    assert response.error.code == "invalid_json"
    assert response.error.retryable is False


@respx.mock
def test_provider_5xx_does_not_retry_automatically() -> None:
    route = respx.post(TEXT_ENDPOINT).mock(
        return_value=Response(500, json={"error": "server"})
    )

    response = asyncio.run(
        client_with_key().chat_json(
            [{"role": "user", "content": "{}"}],
            response_model=CoreAnalysisData,
            operation="core_analysis",
        )
    )

    assert route.call_count == 1
    assert response.status == "failed"
    assert response.attempt == 1
    assert response.data is None
    assert response.error.code == "provider_5xx"
    assert response.error.retryable is False


@respx.mock
def test_schema_validation_failure_does_not_retry_after_billable_response() -> None:
    bad_payload = sample_core_analysis_data()
    bad_payload["required_skills"][0]["skill_key"] = "wrong_key"
    route = respx.post(TEXT_ENDPOINT).mock(
        return_value=Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(bad_payload, ensure_ascii=False),
                        }
                    }
                ],
                "usage": {},
            },
        )
    )

    response = asyncio.run(
        client_with_key().chat_json(
            [{"role": "user", "content": "{}"}],
            response_model=CoreAnalysisData,
            operation="core_analysis",
        )
    )

    assert route.call_count == 1
    assert response.status == "failed"
    assert response.attempt == 1
    assert response.data is None
    assert response.error.code == "schema_validation_failed"
    assert response.error.retryable is False


@respx.mock
def test_timeout_does_not_retry_automatically() -> None:
    route = respx.post(TEXT_ENDPOINT).mock(
        side_effect=httpx.ReadTimeout("timed out")
    )

    response = asyncio.run(
        client_with_key().chat_json(
            [{"role": "user", "content": "{}"}],
            response_model=CoreAnalysisData,
            operation="core_analysis",
        )
    )

    assert route.call_count == 1
    assert response.status == "failed"
    assert response.attempt == 1
    assert response.data is None
    assert response.error.code == "provider_timeout"
    assert response.error.retryable is False


@respx.mock
def test_rate_limit_does_not_retry_automatically() -> None:
    route = respx.post(TEXT_ENDPOINT).mock(
        return_value=Response(429, json={"error": "rate_limit"})
    )

    response = asyncio.run(
        client_with_key().chat_json(
            [{"role": "user", "content": "{}"}],
            response_model=CoreAnalysisData,
            operation="core_analysis",
        )
    )

    assert route.call_count == 1
    assert response.status == "failed"
    assert response.attempt == 1
    assert response.data is None
    assert response.error.code == "provider_429"
    assert response.error.retryable is False


@respx.mock
def test_text_input_preflight_blocks_call_before_gms_credit_use() -> None:
    route = respx.post(TEXT_ENDPOINT).mock(return_value=Response(200, json={}))

    response = asyncio.run(
        GMSClient(Settings(GMS_KEY="test-key", MAX_TEXT_INPUT_CHARS=10)).chat_json(
            [{"role": "user", "content": "x" * 11}],
            response_model=CoreAnalysisData,
            operation="core_analysis",
        )
    )

    assert route.call_count == 0
    assert response.status == "failed"
    assert response.attempt == 0
    assert response.data is None
    assert response.error.code == "input_too_large"
    assert response.error.retryable is False


@respx.mock
def test_image_prompt_preflight_blocks_call_before_gms_credit_use() -> None:
    route = respx.post(IMAGE_ENDPOINT).mock(return_value=Response(200, json={}))

    response = asyncio.run(
        GMSClient(Settings(GMS_KEY="test-key", MAX_IMAGE_PROMPT_CHARS=10)).generate_image(
            "x" * 11
        )
    )

    assert route.call_count == 0
    assert response.status == "failed"
    assert response.attempt == 0
    assert response.error_code == "input_too_large"
