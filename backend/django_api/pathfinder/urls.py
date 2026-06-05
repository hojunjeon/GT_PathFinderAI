from django.contrib import admin
from django.conf import settings
from django.urls import include, path


urlpatterns = [
    path("api/", include("apps.core.urls")),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.jobs.urls")),
    path("api/", include("apps.analyses.urls")),
]

if settings.ENABLE_DJANGO_ADMIN:
    urlpatterns.append(path("admin/", admin.site.urls))
