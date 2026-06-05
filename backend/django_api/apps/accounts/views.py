from django.contrib.auth import login, logout
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserProfile
from apps.accounts.permissions import IsServiceUser
from apps.accounts.serializers import (
    AuthSessionSerializer,
    CurrentUserSerializer,
    ServiceLoginSerializer,
    ServiceRegisterSerializer,
    UserProfileSerializer,
    UserProfileSummarySerializer,
)
from apps.core.audit import record_audit_event


def get_or_create_profile(user):
    profile, created = UserProfile.objects.get_or_create(
        user=user,
        defaults={
            "email": user.email or "",
            "name": user.get_full_name(),
        },
    )
    if created:
        record_audit_event(
            event_type="profile_created",
            user=user,
            resource_type="user_profile",
            resource_id=profile.id,
        )
    return profile


class SessionAuthentication401(SessionAuthentication):
    def authenticate_header(self, request):
        return "Session"


def build_auth_session_response(user, status_code=status.HTTP_200_OK):
    profile = get_or_create_profile(user)
    return Response(
        AuthSessionSerializer(
            {
                "user": user,
                "profile": profile,
            }
        ).data,
        status=status_code,
    )


@method_decorator(ensure_csrf_cookie, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class ServiceRegisterView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ServiceRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        login(request, user)
        record_audit_event(
            event_type="service_user_registered",
            user=user,
            resource_type="user",
            resource_id=user.id,
        )
        return build_auth_session_response(user, status.HTTP_201_CREATED)


@method_decorator(ensure_csrf_cookie, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class ServiceLoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ServiceLoginSerializer(
            data=request.data,
            context={"request": request},
        )
        if not serializer.is_valid():
            detail = serializer.errors.get("detail")
            if isinstance(detail, list) and detail:
                detail = detail[0]
            return Response(
                {"detail": detail or "이메일 또는 비밀번호를 확인해 주세요."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = serializer.validated_data["user"]
        login(request, user)
        return build_auth_session_response(user)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class AuthMeView(APIView):
    authentication_classes = [SessionAuthentication401]
    permission_classes = [IsServiceUser]

    def get(self, request):
        profile = get_or_create_profile(request.user)
        return Response(
            {
                "user": CurrentUserSerializer(request.user).data,
                "profile": UserProfileSummarySerializer(profile).data,
            }
        )


class LogoutView(APIView):
    authentication_classes = [SessionAuthentication401]
    permission_classes = [IsServiceUser]

    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class ProfileView(APIView):
    authentication_classes = [SessionAuthentication401]
    permission_classes = [IsServiceUser]

    def get(self, request):
        profile = get_or_create_profile(request.user)
        return Response(UserProfileSerializer(profile).data)

    def patch(self, request):
        profile = get_or_create_profile(request.user)
        was_consented = profile.document_storage_consented
        serializer = UserProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated_profile = serializer.save()
        if not was_consented and updated_profile.document_storage_consented:
            record_audit_event(
                event_type="document_consent_granted",
                user=request.user,
                resource_type="user_profile",
                resource_id=updated_profile.id,
                metadata={
                    "consent_version": updated_profile.document_storage_consent_version,
                    "included_resume": bool(request.data.get("resume_text")),
                    "included_cover_letter": bool(request.data.get("cover_letter_text")),
                },
            )
        elif was_consented and not updated_profile.document_storage_consented:
            record_audit_event(
                event_type="document_consent_revoked",
                user=request.user,
                resource_type="user_profile",
                resource_id=updated_profile.id,
            )
        return Response(serializer.data)


class ProfileDocumentsDeleteView(APIView):
    authentication_classes = [SessionAuthentication401]
    permission_classes = [IsServiceUser]

    def delete(self, request):
        profile = get_or_create_profile(request.user)
        was_consented = profile.document_storage_consented
        profile.resume_text = ""
        profile.cover_letter_text = ""
        profile.document_storage_consented = False
        profile.document_storage_consented_at = None
        profile.document_storage_consent_version = None
        profile.documents_deleted_at = timezone.now()
        profile.save(
            update_fields=[
                "resume_text",
                "cover_letter_text",
                "document_storage_consented",
                "document_storage_consented_at",
                "document_storage_consent_version",
                "documents_deleted_at",
                "updated_at",
            ]
        )
        if was_consented:
            record_audit_event(
                event_type="document_consent_revoked",
                user=request.user,
                resource_type="user_profile",
                resource_id=profile.id,
            )
        record_audit_event(
            event_type="documents_deleted",
            user=request.user,
            resource_type="user_profile",
            resource_id=profile.id,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
