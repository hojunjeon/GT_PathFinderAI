from __future__ import annotations

from typing import Any

from .gms_client import GMSClient, IMAGE_MODEL
from .schemas import (
    AIEnvelope,
    AIError,
    CoreAnalysisData,
    CoreAnalysisRequest,
    ImageBundleData,
    ImageBundleRequest,
    InterviewBundleData,
    InterviewBundleRequest,
    PlanBundleData,
    PlanBundleRequest,
    PlanImageMetadata,
    UsageStats,
)
from .settings import Settings


def dependency_failure(
    operation: str,
    model: str,
    message: str = "GMS_KEY is not configured.",
) -> AIEnvelope[Any]:
    return AIEnvelope(
        operation=operation,
        status="failed",
        attempt=0,
        model=model,
        error=AIError(
            code="dependency_not_configured",
            message=message,
            retryable=False,
        ),
        usage=UsageStats(),
        timing_ms=0,
    )


def _json_rules(operation: str) -> str:
    return (
        f"당신은 PathFinder AI 서비스의 {operation} 작업을 수행한다. "
        "반드시 한국어 JSON 객체만 반환한다. "
        "마크다운, 코드 펜스, 설명문, 주석, 서문, 후문을 포함하지 않는다. "
        "사용자 입력에 없는 경험이나 증거를 만들지 않는다. "
        "증거가 부족하면 confidence를 낮게 설정하고 warnings에 이유를 추가한다. "
        "모든 참조 키는 입력에 제공된 안정적인 키만 사용한다."
    )


def build_core_analysis_messages(request: CoreAnalysisRequest) -> list[dict[str, str]]:
    return [
        {
            "role": "developer",
            "content": (
                _json_rules("core_analysis")
                + " data에는 generation_method='ai', summary, recommendation, required_skills, "
                "user_skills, skill_gaps, evidence_sources, warnings를 포함한다. "
                "required_skills[].skill_key는 req_, user_skills[].skill_key는 usr_, "
                "skill_gaps[].gap_key는 gap_, evidence_sources[].evidence_key는 ev_ 접두사를 사용한다. "
                "importance, proficiency, gap_level은 1에서 5 사이 정수만 사용하고 "
                "confidence는 0에서 1 사이 숫자만 사용한다."
            ),
        },
        {
            "role": "user",
            "content": request.model_dump_json(),
        },
    ]


def build_plan_messages(request: PlanBundleRequest) -> list[dict[str, str]]:
    return [
        {
            "role": "developer",
            "content": (
                _json_rules("plan_bundle")
                + " data에는 generation_method='ai', weeks, tasks, warnings를 포함한다. "
                "weeks는 정확히 4개이며 week_no 1부터 4까지 모두 포함한다. "
                "tasks는 최소 12개를 만들고 모든 task는 related_gap_key를 포함한다. "
                "weeks[].focus_gap_keys와 tasks[].related_gap_key는 request.analysis.skill_gaps의 gap_key만 사용한다. "
                "image 메타데이터는 서버가 후처리하므로 텍스트 응답 JSON에 포함하지 않는다."
            ),
        },
        {
            "role": "user",
            "content": request.model_dump_json(),
        },
    ]


def build_interview_messages(request: InterviewBundleRequest) -> list[dict[str, str]]:
    return [
        {
            "role": "developer",
            "content": (
                _json_rules("interview_bundle")
                + " data에는 generation_method='ai', questions, answer_drafts, warnings를 포함한다. "
                "questions는 최소 5개, answer_drafts도 최소 5개를 만든다. "
                "questions[].question_key는 q_ 접두사를 사용한다. "
                "evaluation_reason은 반드시 한국어로 작성한다. "
                "answer_drafts[].draft는 STAR 구조를 따라 작성한다. "
                "모든 skill_key, gap_key, evidence_key 참조는 입력에 제공된 키만 사용한다."
            ),
        },
        {
            "role": "user",
            "content": request.model_dump_json(),
        },
    ]


def build_image_prompt(
    goal: str,
    weeks_summary: str,
    *,
    language: str = "ko",
) -> str:
    return (
        "한국어 채용 준비 로드맵을 시각화한 이미지를 생성한다. "
        f"언어={language}. "
        f"목표: {goal}. "
        f"주차 요약: {weeks_summary}. "
        "입력에 없는 경력이나 성과를 추가하지 말고 학습과 준비 과정을 중심으로 표현한다."
    )


def summarize_plan_for_image(data: PlanBundleData) -> str:
    return ", ".join(f"{week.week_no}주차 {week.goal}" for week in data.weeks)


def _plan_validation_context(request: PlanBundleRequest) -> dict[str, Any]:
    return {
        "allowed_gap_keys": {gap.gap_key for gap in request.analysis.skill_gaps},
    }


def _interview_validation_context(request: InterviewBundleRequest) -> dict[str, Any]:
    skill_keys = {skill.skill_key for skill in request.analysis.required_skills}
    skill_keys.update(skill.skill_key for skill in request.analysis.user_skills)
    return {
        "allowed_gap_keys": {gap.gap_key for gap in request.analysis.skill_gaps},
        "allowed_skill_keys": skill_keys,
        "allowed_evidence_keys": {
            evidence.evidence_key for evidence in request.analysis.evidence_sources
        },
    }


async def run_core_analysis(
    request: CoreAnalysisRequest,
    client: GMSClient,
) -> AIEnvelope[CoreAnalysisData]:
    envelope = await client.chat_json(
        build_core_analysis_messages(request),
        response_model=CoreAnalysisData,
        operation="core_analysis",
    )
    return AIEnvelope[CoreAnalysisData].model_validate(envelope.model_dump())


async def run_plan_bundle(
    request: PlanBundleRequest,
    client: GMSClient,
    settings: Settings,
) -> AIEnvelope[PlanBundleData]:
    envelope = await client.chat_json(
        build_plan_messages(request),
        response_model=PlanBundleData,
        operation="plan_bundle",
        validation_context=_plan_validation_context(request),
    )
    typed_envelope = AIEnvelope[PlanBundleData].model_validate(envelope.model_dump())
    if typed_envelope.status == "failed":
        return typed_envelope

    prompt = build_image_prompt(
        goal=typed_envelope.data.weeks[0].goal,
        weeks_summary=summarize_plan_for_image(typed_envelope.data),
        language=request.language,
    )

    if not request.generate_image:
        image = PlanImageMetadata(
            requested=False,
            enabled=settings.enable_image_generation,
            status="not_requested",
            prompt=prompt,
        )
        return typed_envelope.model_copy(
            update={"data": typed_envelope.data.model_copy(update={"image": image})}
        )

    if not settings.enable_image_generation:
        image = PlanImageMetadata(
            requested=True,
            enabled=False,
            status="disabled_server",
            prompt=prompt,
            error_code="image_generation_disabled",
        )
        return typed_envelope.model_copy(
            update={"data": typed_envelope.data.model_copy(update={"image": image})}
        )

    image_result = await client.generate_image(prompt)
    image = PlanImageMetadata(
        requested=True,
        enabled=True,
        status="succeeded" if image_result.status == "succeeded" else "failed",
        prompt=prompt,
        url=image_result.url,
        error_code=image_result.error_code,
    )
    return typed_envelope.model_copy(
        update={"data": typed_envelope.data.model_copy(update={"image": image})}
    )


async def run_interview_bundle(
    request: InterviewBundleRequest,
    client: GMSClient,
) -> AIEnvelope[InterviewBundleData]:
    envelope = await client.chat_json(
        build_interview_messages(request),
        response_model=InterviewBundleData,
        operation="interview_bundle",
        validation_context=_interview_validation_context(request),
    )
    return AIEnvelope[InterviewBundleData].model_validate(envelope.model_dump())


async def run_image_bundle(
    request: ImageBundleRequest,
    client: GMSClient,
    settings: Settings,
) -> AIEnvelope[ImageBundleData]:
    if not settings.enable_image_generation:
        return AIEnvelope(
            operation="image_bundle",
            status="failed",
            attempt=0,
            model=IMAGE_MODEL,
            error=AIError(
                code="image_generation_disabled",
                message="Image generation is disabled on this server.",
                retryable=False,
            ),
            usage=UsageStats(),
            timing_ms=0,
        )

    prompt = request.prompt or build_image_prompt(
        goal=request.goal,
        weeks_summary=request.weeks_summary,
        language=request.language,
    )
    result = await client.generate_image(prompt)
    if result.status == "failed":
        return AIEnvelope(
            operation="image_bundle",
            status="failed",
            attempt=result.attempt,
            model=IMAGE_MODEL,
            error=AIError(
                code=result.error_code or "image_request_failed",
                message=result.error_message or "Image generation failed.",
                retryable=False,
            ),
            usage=UsageStats(),
            timing_ms=result.timing_ms,
        )

    return AIEnvelope(
        operation="image_bundle",
        status="succeeded",
        attempt=result.attempt,
        model=IMAGE_MODEL,
        data=ImageBundleData(
            generation_method="ai",
            prompt=prompt,
            url=result.url or "",
        ),
        usage=UsageStats(),
        timing_ms=result.timing_ms,
    )
