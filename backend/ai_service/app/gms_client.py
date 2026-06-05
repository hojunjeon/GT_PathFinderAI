from __future__ import annotations

import json
from time import perf_counter
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from .schemas import AIEnvelope, AIError, UsageStats
from .settings import IMAGE_ENDPOINT, IMAGE_MODEL, TEXT_ENDPOINT, Settings


class ImageGenerationResult(BaseModel):
    status: str
    attempt: int
    url: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    timing_ms: int = 0


class GMSClient:
    def __init__(
        self,
        settings: Settings,
        *,
        timeout: float | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.settings = settings
        self.timeout = timeout or settings.request_timeout_seconds
        self.transport = transport

    def _build_http_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=self.timeout, transport=self.transport)

    def _text_failure(
        self,
        *,
        operation: str,
        attempt: int,
        code: str,
        message: str,
        usage: UsageStats,
        started_at: float,
        retryable: bool = False,
    ) -> AIEnvelope[Any]:
        return AIEnvelope(
            operation=operation,
            status="failed",
            attempt=attempt,
            model=self.settings.text_model,
            error=AIError(
                code=code,
                message=message,
                retryable=retryable,
            ),
            usage=usage,
            timing_ms=_elapsed_ms(started_at),
        )

    async def chat_json(
        self,
        messages: list[dict[str, str]],
        *,
        response_model: type[BaseModel],
        operation: str,
        validation_context: dict[str, Any] | None = None,
    ) -> AIEnvelope[Any]:
        started_at = perf_counter()
        usage = UsageStats()

        if _message_chars(messages) > self.settings.max_text_input_chars:
            return self._text_failure(
                operation=operation,
                attempt=0,
                code="input_too_large",
                message="Input exceeds the configured GMS preflight limit.",
                usage=usage,
                started_at=started_at,
            )

        for attempt in (1,):
            try:
                async with self._build_http_client() as client:
                    response = await client.post(
                        TEXT_ENDPOINT,
                        headers={
                            "Content-Type": "application/json",
                            "Authorization": f"Bearer {self.settings.gms_key}",
                        },
                        json={
                            "model": self.settings.text_model,
                            "messages": messages,
                        },
                    )
            except httpx.TimeoutException:
                return self._text_failure(
                    operation=operation,
                    attempt=attempt,
                    code="provider_timeout",
                    message="GMS request timed out.",
                    usage=usage,
                    started_at=started_at,
                )

            if response.status_code == 429:
                return self._text_failure(
                    operation=operation,
                    attempt=attempt,
                    code="provider_429",
                    message="GMS rate limited the request.",
                    usage=usage,
                    started_at=started_at,
                )

            if 500 <= response.status_code <= 599:
                return self._text_failure(
                    operation=operation,
                    attempt=attempt,
                    code="provider_5xx",
                    message="GMS returned a server error.",
                    usage=usage,
                    started_at=started_at,
                )

            if response.status_code == 413:
                return self._text_failure(
                    operation=operation,
                    attempt=attempt,
                    code="input_too_large",
                    message="Input exceeds the configured provider limits.",
                    usage=usage,
                    started_at=started_at,
                )

            if response.status_code >= 400:
                return self._text_failure(
                    operation=operation,
                    attempt=attempt,
                    code="unsafe_input",
                    message=f"GMS rejected the request with status {response.status_code}.",
                    usage=usage,
                    started_at=started_at,
                )

            try:
                payload = response.json()
            except ValueError:
                return self._text_failure(
                    operation=operation,
                    attempt=attempt,
                    code="invalid_json",
                    message="GMS returned an invalid JSON payload.",
                    usage=usage,
                    started_at=started_at,
                )

            usage = _extract_usage(payload)
            content = _extract_text_content(payload)

            try:
                parsed_content = json.loads(content)
            except (TypeError, json.JSONDecodeError):
                return self._text_failure(
                    operation=operation,
                    attempt=attempt,
                    code="invalid_json",
                    message="GMS returned non-JSON content.",
                    usage=usage,
                    started_at=started_at,
                )

            try:
                data = response_model.model_validate(
                    parsed_content,
                    context=validation_context,
                )
            except ValidationError as exc:
                return self._text_failure(
                    operation=operation,
                    attempt=attempt,
                    code="schema_validation_failed",
                    message=_schema_validation_message(exc),
                    usage=usage,
                    started_at=started_at,
                )

            return AIEnvelope(
                operation=operation,
                status="succeeded",
                attempt=attempt,
                model=self.settings.text_model,
                data=data,
                usage=usage,
                timing_ms=_elapsed_ms(started_at),
            )

        raise RuntimeError("unreachable")

    async def generate_image(self, prompt: str) -> ImageGenerationResult:
        started_at = perf_counter()
        if len(prompt) > self.settings.max_image_prompt_chars:
            return ImageGenerationResult(
                status="failed",
                attempt=0,
                error_code="input_too_large",
                error_message="Image prompt exceeds the configured GMS preflight limit.",
                timing_ms=_elapsed_ms(started_at),
            )

        try:
            async with self._build_http_client() as client:
                response = await client.post(
                    IMAGE_ENDPOINT,
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": str(self.settings.gms_key),
                    },
                    json={
                        "contents": [
                            {
                                "parts": [
                                    {
                                        "text": prompt,
                                    }
                                ]
                            }
                        ],
                        "generationConfig": {
                            "responseModalities": ["Text", "Image"],
                        },
                    },
                )
        except httpx.TimeoutException:
            return ImageGenerationResult(
                status="failed",
                attempt=1,
                error_code="provider_timeout",
                error_message="GMS image request timed out.",
                timing_ms=_elapsed_ms(started_at),
            )

        if response.status_code == 429:
            return ImageGenerationResult(
                status="failed",
                attempt=1,
                error_code="provider_429",
                error_message="GMS image request was rate limited.",
                timing_ms=_elapsed_ms(started_at),
            )

        if response.status_code >= 500:
            return ImageGenerationResult(
                status="failed",
                attempt=1,
                error_code="provider_5xx",
                error_message="GMS image endpoint returned a server error.",
                timing_ms=_elapsed_ms(started_at),
            )

        if response.status_code >= 400:
            return ImageGenerationResult(
                status="failed",
                attempt=1,
                error_code="image_request_failed",
                error_message=(
                    f"GMS image endpoint rejected the request with status "
                    f"{response.status_code}."
                ),
                timing_ms=_elapsed_ms(started_at),
            )

        try:
            payload = response.json()
        except ValueError:
            return ImageGenerationResult(
                status="failed",
                attempt=1,
                error_code="invalid_image_response",
                error_message="GMS image endpoint returned invalid JSON.",
                timing_ms=_elapsed_ms(started_at),
            )

        image_url = _extract_image_url(payload)
        if image_url is None:
            return ImageGenerationResult(
                status="failed",
                attempt=1,
                error_code="invalid_image_response",
                error_message="GMS image endpoint did not return image data.",
                timing_ms=_elapsed_ms(started_at),
            )

        return ImageGenerationResult(
            status="succeeded",
            attempt=1,
            url=image_url,
            timing_ms=_elapsed_ms(started_at),
        )


def _elapsed_ms(started_at: float) -> int:
    return int((perf_counter() - started_at) * 1000)


def _message_chars(messages: list[dict[str, str]]) -> int:
    return sum(len(str(message.get("content") or "")) for message in messages)


def _schema_validation_message(exc: ValidationError) -> str:
    first_error = exc.errors()[0]
    location = ".".join(str(part) for part in first_error.get("loc", ()))
    detail = first_error.get("msg", "schema validation failed")
    if location:
        return f"GMS response failed schema validation at {location}: {detail}"
    return f"GMS response failed schema validation: {detail}"


def _extract_usage(payload: dict[str, Any]) -> UsageStats:
    usage = payload.get("usage", {})
    return UsageStats(
        input_tokens=int(usage.get("prompt_tokens", 0) or 0),
        output_tokens=int(usage.get("completion_tokens", 0) or 0),
        total_tokens=int(usage.get("total_tokens", 0) or 0),
    )


def _extract_text_content(payload: dict[str, Any]) -> str | None:
    try:
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return None

    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
                continue
            if isinstance(item, dict):
                text = item.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "".join(parts) or None
    return None


def _extract_image_url(payload: dict[str, Any]) -> str | None:
    candidates = payload.get("candidates", [])
    for candidate in candidates:
        parts = candidate.get("content", {}).get("parts", [])
        for part in parts:
            inline_data = part.get("inlineData")
            if isinstance(inline_data, dict):
                data = inline_data.get("data")
                mime_type = inline_data.get("mimeType", "image/png")
                if data:
                    return f"data:{mime_type};base64,{data}"
            file_data = part.get("fileData")
            if isinstance(file_data, dict):
                file_uri = file_data.get("fileUri")
                if isinstance(file_uri, str) and file_uri:
                    return file_uri
    return None


__all__ = ["GMSClient", "IMAGE_MODEL", "ImageGenerationResult"]
