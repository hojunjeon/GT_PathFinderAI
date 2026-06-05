from django.urls import path

from apps.accounts.views import (
    AuthMeView,
    LogoutView,
    ProfileDocumentsDeleteView,
    ProfileView,
    ServiceLoginView,
    ServiceRegisterView,
)


urlpatterns = [
    path("auth/register/", ServiceRegisterView.as_view(), name="auth-register"),
    path("auth/login/", ServiceLoginView.as_view(), name="auth-login"),
    path("auth/me/", AuthMeView.as_view(), name="auth-me"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("profile/", ProfileView.as_view(), name="profile-detail"),
    path("profile/documents/", ProfileDocumentsDeleteView.as_view(), name="profile-documents"),
]
