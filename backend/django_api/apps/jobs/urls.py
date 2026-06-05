from django.urls import path

from apps.jobs.views import JobPostingListCreateView


urlpatterns = [
    path("job-postings/", JobPostingListCreateView.as_view(), name="job-posting-list"),
]
