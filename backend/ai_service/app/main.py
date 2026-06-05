from __future__ import annotations

from fastapi import Depends, FastAPI, Header, HTTPException, Response, status

from .gms_client import GMSClient
from .operations import (
    dependency_failure,
    run_core_analysis,
    run_image_bundle,
    run_interview_bundle,
    run_plan_bundle,
)
from .schemas import (
    AIEnvelope,
    CoreAnalysisData,
    CoreAnalysisRequest,
    ImageBundleData,
    ImageBundleRequest,
    InterviewBundleData,
    InterviewBundleRequest,
    PlanBundleData,
    PlanBundleRequest,
)
from .settings import IMAGE_MODEL, Settings, get_settings


def get_gms_client(settings: Settings = Depends(get_settings)) -> GMSClient:
    return GMSClient(settings)


def verify_service_auth(
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    expected = f"Bearer {settings.ai_service_token}"
    if not settings.ai_service_token or authorization != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Django service authentication is required.",
        )


def _missing_dependency(
    response: Response,
    *,
    operation: str,
    model: str,
) -> AIEnvelope[object]:
    response.status_code = 503
    return dependency_failure(operation=operation, model=model)


def create_app() -> FastAPI:
    app = FastAPI(title="PathFinder AI Service")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post(
        "/api/v1/analyze/full",
        response_model=AIEnvelope[CoreAnalysisData],
        dependencies=[Depends(verify_service_auth)],
    )
    async def analyze_full(
        request: CoreAnalysisRequest,
        response: Response,
        settings: Settings = Depends(get_settings),
        client: GMSClient = Depends(get_gms_client),
    ) -> AIEnvelope[CoreAnalysisData]:
        if not settings.gms_key:
            return _missing_dependency(
                response,
                operation="core_analysis",
                model=settings.text_model,
            )
        return await run_core_analysis(request, client)

    @app.post(
        "/api/v1/generate/plan",
        response_model=AIEnvelope[PlanBundleData],
        dependencies=[Depends(verify_service_auth)],
    )
    async def generate_plan(
        request: PlanBundleRequest,
        response: Response,
        settings: Settings = Depends(get_settings),
        client: GMSClient = Depends(get_gms_client),
    ) -> AIEnvelope[PlanBundleData]:
        if not settings.gms_key:
            return _missing_dependency(
                response,
                operation="plan_bundle",
                model=settings.text_model,
            )
        return await run_plan_bundle(request, client, settings)

    @app.post(
        "/api/v1/generate/interview-prep",
        response_model=AIEnvelope[InterviewBundleData],
        dependencies=[Depends(verify_service_auth)],
    )
    async def generate_interview_prep(
        request: InterviewBundleRequest,
        response: Response,
        settings: Settings = Depends(get_settings),
        client: GMSClient = Depends(get_gms_client),
    ) -> AIEnvelope[InterviewBundleData]:
        if not settings.gms_key:
            return _missing_dependency(
                response,
                operation="interview_bundle",
                model=settings.text_model,
            )
        return await run_interview_bundle(request, client)

    @app.post(
        "/api/v1/generate/image",
        response_model=AIEnvelope[ImageBundleData],
        dependencies=[Depends(verify_service_auth)],
    )
    async def generate_image(
        request: ImageBundleRequest,
        response: Response,
        settings: Settings = Depends(get_settings),
        client: GMSClient = Depends(get_gms_client),
    ) -> AIEnvelope[ImageBundleData]:
        if not settings.gms_key:
            return _missing_dependency(
                response,
                operation="image_bundle",
                model=IMAGE_MODEL,
            )
        return await run_image_bundle(request, client, settings)

    return app


app = create_app()
