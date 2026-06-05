from django.urls import path

from apps.analyses.views import (
    AnalysisDetailView,
    AnalysisListCreateView,
    AnalysisPlanView,
    AnswerDraftsView,
    InterviewPrepView,
    InterviewQuestionsView,
)


urlpatterns = [
    path("analyses/", AnalysisListCreateView.as_view(), name="analysis-list"),
    path("analyses/<int:analysis_id>/", AnalysisDetailView.as_view(), name="analysis-detail"),
    path("analyses/<int:analysis_id>/plans/", AnalysisPlanView.as_view(), name="analysis-plans"),
    path(
        "analyses/<int:analysis_id>/interview-prep/",
        InterviewPrepView.as_view(),
        name="analysis-interview-prep",
    ),
    path(
        "analyses/<int:analysis_id>/interview-questions/",
        InterviewQuestionsView.as_view(),
        name="analysis-interview-questions",
    ),
    path(
        "analyses/<int:analysis_id>/answer-drafts/",
        AnswerDraftsView.as_view(),
        name="analysis-answer-drafts",
    ),
]
