from django.http import Http404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsServiceUser
from apps.analyses.models import Analysis
from apps.analyses.serializers import (
    AnalysisCreateSerializer,
    AnalysisDetailSerializer,
    AnalysisListSerializer,
    AnswerDraftSerializer,
    EmptyRequestSerializer,
    InterviewPrepSerializer,
    InterviewQuestionSerializer,
    PlanGenerationOptionsSerializer,
    PreparationPlanSerializer,
)
from apps.analyses.services import (
    _analysis_queryset,
    _plan_queryset,
    create_analysis_for_user,
    generate_or_get_interview_prep_for_analysis,
    generate_or_get_plan_for_analysis,
)
from apps.core.audit import record_audit_event
from apps.core.rate_limits import ai_rate_limit_exceeded


class SessionAuthentication401(SessionAuthentication):
    def authenticate_header(self, request):
        return "Session"


class AnalysisListCreateView(APIView):
    authentication_classes = [SessionAuthentication401]
    permission_classes = [IsServiceUser]

    def get_queryset(self):
        return _analysis_queryset().filter(user=self.request.user)

    def get(self, request):
        serializer = AnalysisListSerializer(self.get_queryset(), many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = AnalysisCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        if ai_rate_limit_exceeded(user=request.user, route="analysis"):
            return Response({"error": "Rate limit exceeded"}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        analysis, error = create_analysis_for_user(
            user=request.user,
            validated_data=serializer.validated_data,
        )
        if error is not None:
            record_audit_event(
                event_type="ai_failure",
                user=request.user,
                resource_type="analysis",
                resource_id=analysis.id,
                metadata={
                    "operation": "core_analysis",
                    "error_code": error.error_code,
                },
            )
            return Response(
                {
                    "analysis_id": analysis.id,
                    "status": "failed",
                    "error": {
                        "code": error.error_code,
                        "message": error.message,
                    },
                },
                status=error.status_code,
            )
        return Response(AnalysisDetailSerializer(analysis).data, status=status.HTTP_201_CREATED)


class AnalysisDetailView(APIView):
    authentication_classes = [SessionAuthentication401]
    permission_classes = [IsServiceUser]

    def get_object(self):
        try:
            return _analysis_queryset().get(id=self.kwargs["analysis_id"], user=self.request.user)
        except Analysis.DoesNotExist as exc:
            record_analysis_authz_denial(
                user=self.request.user,
                analysis_id=self.kwargs["analysis_id"],
            )
            raise Http404 from exc

    def get(self, request, analysis_id):
        analysis = self.get_object()
        return Response(AnalysisDetailSerializer(analysis).data)


class AnalysisOwnedResourceMixin:
    authentication_classes = [SessionAuthentication401]
    permission_classes = [IsServiceUser]

    def get_analysis(self):
        try:
            return _analysis_queryset().get(id=self.kwargs["analysis_id"], user=self.request.user)
        except Analysis.DoesNotExist as exc:
            record_analysis_authz_denial(
                user=self.request.user,
                analysis_id=self.kwargs["analysis_id"],
            )
            raise Http404 from exc


class AnalysisPlanView(AnalysisOwnedResourceMixin, APIView):
    def get(self, request, analysis_id):
        analysis = self.get_analysis()
        plan = _plan_queryset().filter(analysis=analysis).first()
        if plan is None:
            raise Http404
        return Response(PreparationPlanSerializer(plan).data)

    def post(self, request, analysis_id):
        analysis = self.get_analysis()
        serializer = PlanGenerationOptionsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        existing_plan = _plan_queryset().filter(analysis=analysis).first()
        if existing_plan is not None:
            return Response(PreparationPlanSerializer(existing_plan).data)
        if ai_rate_limit_exceeded(user=request.user, route="plan"):
            return Response({"error": "Rate limit exceeded"}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        plan, error = generate_or_get_plan_for_analysis(
            analysis=analysis,
            generate_image=serializer.validated_data["generate_image"],
        )
        if error is not None:
            record_audit_event(
                event_type="ai_failure",
                user=request.user,
                resource_type="analysis",
                resource_id=analysis.id,
                metadata={
                    "operation": "plan_bundle",
                    "error_code": error.error_code,
                },
            )
            return Response(
                {
                    "analysis_id": analysis.id,
                    "status": "failed",
                    "error": {
                        "code": error.error_code,
                        "message": error.message,
                    },
                },
                status=error.status_code,
            )
        return Response(PreparationPlanSerializer(plan).data, status=status.HTTP_201_CREATED)


class InterviewPrepView(AnalysisOwnedResourceMixin, APIView):
    def post(self, request, analysis_id):
        analysis = self.get_analysis()
        serializer = EmptyRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if analysis.interview_questions.exists() and analysis.answer_drafts.exists():
            return Response(InterviewPrepSerializer(analysis).data)
        if ai_rate_limit_exceeded(user=request.user, route="interview-prep"):
            return Response({"error": "Rate limit exceeded"}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        analysis, error = generate_or_get_interview_prep_for_analysis(analysis=analysis)
        if error is not None:
            record_audit_event(
                event_type="ai_failure",
                user=request.user,
                resource_type="analysis",
                resource_id=analysis.id,
                metadata={
                    "operation": "interview_bundle",
                    "error_code": error.error_code,
                },
            )
            return Response(
                {
                    "analysis_id": analysis.id,
                    "status": "failed",
                    "error": {
                        "code": error.error_code,
                        "message": error.message,
                    },
                },
                status=error.status_code,
            )
        return Response(InterviewPrepSerializer(analysis).data, status=status.HTTP_201_CREATED)


class InterviewQuestionsView(AnalysisOwnedResourceMixin, APIView):
    def get(self, request, analysis_id):
        analysis = self.get_analysis()
        queryset = analysis.interview_questions.select_related(
            "related_skill",
            "related_gap",
        ).prefetch_related("evidence_sources")
        return Response(InterviewQuestionSerializer(queryset, many=True).data)


class AnswerDraftsView(AnalysisOwnedResourceMixin, APIView):
    def get(self, request, analysis_id):
        analysis = self.get_analysis()
        queryset = analysis.answer_drafts.select_related(
            "question",
            "related_gap",
        ).prefetch_related("evidence_sources")
        return Response(AnswerDraftSerializer(queryset, many=True).data)


def record_analysis_authz_denial(*, user, analysis_id):
    if Analysis.objects.filter(id=analysis_id).exists():
        record_audit_event(
            event_type="authz_denied",
            user=user,
            resource_type="analysis",
            resource_id=analysis_id,
        )
