import httpx
from django.conf import settings
from django.core.cache import cache


PROVIDER_FAILURE_CODES = {
    "provider_timeout",
    "provider_429",
    "provider_5xx",
    "provider_unavailable",
    "provider_circuit_open",
}

INPUT_FAILURE_CODES = {
    "invalid_json",
    "schema_validation_failed",
    "invalid_request",
    "input_validation_failed",
}

SAFE_ERROR_MESSAGES = {
    "dependency_not_configured": "AI service is not configured.",
    "provider_timeout": "AI service timed out.",
    "provider_429": "AI service is rate limited.",
    "provider_5xx": "AI service is unavailable.",
    "provider_unavailable": "AI service is unavailable.",
    "provider_circuit_open": "AI service is cooling down after repeated provider failures.",
    "invalid_json": "AI service returned invalid JSON.",
    "schema_validation_failed": "AI service returned an invalid response.",
    "invalid_request": "AI service rejected the request.",
    "input_validation_failed": "AI input validation failed.",
}


class AIClientError(Exception):
    def __init__(self, *, status_code, error_code, message):
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.message = message


class AIClient:
    def __init__(self, *, base_url=None, timeout=30.0):
        self.base_url = (base_url or settings.FASTAPI_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.service_token = settings.AI_SERVICE_TOKEN

    def full_analysis(self, payload):
        return self._post("/api/v1/analyze/full", payload)

    def generate_plan(self, payload):
        return self._post("/api/v1/generate/plan", payload)

    def generate_interview_prep(self, payload):
        return self._post("/api/v1/generate/interview-prep", payload)

    def _post(self, path, payload):
        if _provider_circuit_is_open():
            raise AIClientError(
                status_code=503,
                error_code="provider_circuit_open",
                message=_safe_error_message("provider_circuit_open"),
            )

        url = f"{self.base_url}{path}"
        headers = {"Authorization": f"Bearer {self.service_token}"}
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(url, json=payload, headers=headers)
        except httpx.RequestError as exc:
            _record_provider_failure("provider_unavailable")
            raise AIClientError(
                status_code=503,
                error_code="provider_unavailable",
                message=f"AI service request failed: {exc}",
            ) from exc

        if response.status_code >= 500:
            _record_provider_failure("provider_unavailable")
            raise AIClientError(
                status_code=503,
                error_code="provider_unavailable",
                message="AI service is unavailable.",
            )
        if response.status_code == 429:
            _record_provider_failure("provider_429")
            raise AIClientError(
                status_code=503,
                error_code="provider_429",
                message=_safe_error_message("provider_429"),
            )
        if 400 <= response.status_code < 500:
            raise AIClientError(
                status_code=422,
                error_code="invalid_request",
                message=_safe_error_message("invalid_request"),
            )

        try:
            envelope = response.json()
        except ValueError as exc:
            raise AIClientError(
                status_code=422,
                error_code="invalid_json",
                message="AI service returned invalid JSON.",
            ) from exc

        if not isinstance(envelope, dict):
            raise AIClientError(
                status_code=422,
                error_code="schema_validation_failed",
                message="AI service returned an invalid response envelope.",
            )

        status = envelope.get("status")
        if status == "failed":
            error = envelope.get("error") or {}
            error_code = error.get("code") or "provider_unavailable"
            if error_code in PROVIDER_CIRCUIT_FAILURE_CODES:
                _record_provider_failure(error_code)
            raise AIClientError(
                status_code=503 if error_code in PROVIDER_FAILURE_CODES else 422,
                error_code=error_code,
                message=_safe_error_message(error_code),
            )

        data = envelope.get("data")
        if status != "succeeded" or not isinstance(data, dict):
            raise AIClientError(
                status_code=422,
                error_code="schema_validation_failed",
                message="AI service returned an invalid success payload.",
            )
        _clear_provider_failures()
        return data

def _safe_error_message(error_code):
    return SAFE_ERROR_MESSAGES.get(error_code, "AI analysis failed.")


PROVIDER_CIRCUIT_FAILURE_CODES = {
    "provider_timeout",
    "provider_429",
    "provider_5xx",
    "provider_unavailable",
}


def _provider_circuit_is_open():
    return bool(cache.get("ai-provider-circuit-open"))


def _record_provider_failure(error_code):
    threshold = max(1, settings.AI_PROVIDER_CIRCUIT_FAILURE_THRESHOLD)
    window = max(1, settings.AI_PROVIDER_CIRCUIT_WINDOW_SECONDS)
    cooldown = max(1, settings.AI_PROVIDER_CIRCUIT_COOLDOWN_SECONDS)
    cache_key = "ai-provider-failure-count"
    try:
        count = cache.incr(cache_key)
    except ValueError:
        cache.set(cache_key, 1, timeout=window)
        count = 1
    if count >= threshold:
        cache.set("ai-provider-circuit-open", error_code, timeout=cooldown)


def _clear_provider_failures():
    cache.delete("ai-provider-failure-count")
    cache.delete("ai-provider-circuit-open")
