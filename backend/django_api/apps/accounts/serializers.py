from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import UserProfile
from apps.core.process_types import allowed_process_types, unsupported_process_types

User = get_user_model()


class UserProfileSummarySerializer(serializers.ModelSerializer):
    has_resume_text = serializers.SerializerMethodField()
    has_cover_letter_text = serializers.SerializerMethodField()
    preferred_process_types = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = [
            "email",
            "name",
            "avatar_url",
            "tech_stacks",
            "project_experiences",
            "desired_roles",
            "desired_companies",
            "desired_industries",
            "career_level",
            "preferred_process_types",
            "portfolio_url",
            "github_url",
            "document_storage_consented",
            "document_storage_consented_at",
            "document_storage_consent_version",
            "has_resume_text",
            "has_cover_letter_text",
            "updated_at",
        ]
        read_only_fields = fields

    def get_has_resume_text(self, obj):
        return bool(obj.resume_text)

    def get_has_cover_letter_text(self, obj):
        return bool(obj.cover_letter_text)

    def get_preferred_process_types(self, obj):
        return allowed_process_types(obj.preferred_process_types or [])


class CurrentUserSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(read_only=True)
    email = serializers.EmailField(read_only=True)
    name = serializers.SerializerMethodField()

    def get_name(self, obj):
        full_name = obj.get_full_name()
        if full_name:
            return full_name
        try:
            return obj.profile.name
        except UserProfile.DoesNotExist:
            return ""


class AuthSessionSerializer(serializers.Serializer):
    user = CurrentUserSerializer(read_only=True)
    profile = UserProfileSummarySerializer(read_only=True)


class ServiceRegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    name = serializers.CharField(required=False, allow_blank=True, max_length=255)

    def validate_email(self, value):
        email = value.strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError("이미 가입된 이메일입니다.")
        return email

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        name = validated_data.get("name", "").strip()
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=validated_data["email"],
                    email=validated_data["email"],
                    password=validated_data["password"],
                    first_name=name,
                )
                UserProfile.objects.create(
                    user=user,
                    email=user.email,
                    name=name,
                )
        except IntegrityError as exc:
            raise serializers.ValidationError(
                {"email": ["이미 가입된 이메일입니다."]}
            ) from exc
        return user


class ServiceLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    default_error_messages = {
        "invalid_credentials": "이메일 또는 비밀번호를 확인해 주세요.",
    }

    def validate(self, attrs):
        email = attrs["email"].strip().lower()
        user = User.objects.filter(email__iexact=email).first()
        username = user.get_username() if user else email
        authenticated_user = authenticate(
            request=self.context.get("request"),
            username=username,
            password=attrs["password"],
        )
        if authenticated_user is None:
            raise serializers.ValidationError(
                {"detail": self.error_messages["invalid_credentials"]}
            )
        attrs["user"] = authenticated_user
        return attrs


class UserProfileSerializer(serializers.ModelSerializer):
    tech_stacks = serializers.ListField(child=serializers.CharField(), required=False)
    project_experiences = serializers.ListField(child=serializers.DictField(), required=False)
    desired_roles = serializers.ListField(child=serializers.CharField(), required=False)
    desired_companies = serializers.ListField(child=serializers.CharField(), required=False)
    desired_industries = serializers.ListField(child=serializers.CharField(), required=False)
    preferred_process_types = serializers.ListField(child=serializers.CharField(), required=False)
    document_storage_consent_version = serializers.CharField(read_only=True)

    class Meta:
        model = UserProfile
        fields = [
            "email",
            "name",
            "avatar_url",
            "tech_stacks",
            "project_experiences",
            "desired_roles",
            "desired_companies",
            "desired_industries",
            "career_level",
            "preferred_process_types",
            "portfolio_url",
            "github_url",
            "resume_text",
            "cover_letter_text",
            "document_storage_consented",
            "document_storage_consented_at",
            "document_storage_consent_version",
            "documents_deleted_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "email",
            "name",
            "avatar_url",
            "document_storage_consented_at",
            "documents_deleted_at",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        instance = self.instance
        document_values = [
            attrs.get("resume_text", serializers.empty),
            attrs.get("cover_letter_text", serializers.empty),
        ]
        stores_originals = any(
            value not in (serializers.empty, None, "")
            for value in document_values
        )
        touches_documents = any(value is not serializers.empty for value in document_values)
        post_resume_text = (
            attrs["resume_text"]
            if attrs.get("resume_text", serializers.empty) is not serializers.empty
            else instance.resume_text if instance else ""
        )
        post_cover_letter_text = (
            attrs["cover_letter_text"]
            if attrs.get("cover_letter_text", serializers.empty) is not serializers.empty
            else instance.cover_letter_text if instance else ""
        )

        if stores_originals:
            if attrs.get("document_storage_consented") is not True:
                raise serializers.ValidationError(
                    {
                        "document_storage_consented": (
                            "Explicit consent is required to store resume or cover letter originals."
                        )
                    }
                )
        elif attrs.get("document_storage_consented") is True:
            raise serializers.ValidationError(
                {
                    "document_storage_consented": (
                        "Document storage consent can only be granted while storing resume or cover letter originals."
                    )
                }
            )

        if touches_documents and instance and (instance.resume_text or instance.cover_letter_text):
            if not post_resume_text and not post_cover_letter_text:
                raise serializers.ValidationError(
                    {
                        "document_storage_consented": (
                            "Use DELETE /api/profile/documents/ to clear stored originals and revoke consent."
                        )
                    }
                )

        if attrs.get("document_storage_consented") is False:
            existing_documents = bool(instance and (instance.resume_text or instance.cover_letter_text))
            if stores_originals or existing_documents:
                raise serializers.ValidationError(
                    {
                        "document_storage_consented": (
                            "Use DELETE /api/profile/documents/ to revoke consent and clear stored originals."
                        )
                    }
                )

        return attrs

    def validate_preferred_process_types(self, value):
        invalid_values = unsupported_process_types(value)
        if invalid_values:
            raise serializers.ValidationError(
                f"Unsupported process types: {', '.join(invalid_values)}."
            )
        return value

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["preferred_process_types"] = allowed_process_types(
            instance.preferred_process_types or []
        )
        return data

    def update(self, instance, validated_data):
        stores_originals = any(
            validated_data.get(field) not in (None, "")
            for field in ("resume_text", "cover_letter_text")
            if field in validated_data
        )

        for field_name, value in validated_data.items():
            setattr(instance, field_name, value)

        if stores_originals:
            instance.document_storage_consented = True
            instance.document_storage_consented_at = timezone.now()
            instance.document_storage_consent_version = settings.DOCUMENT_CONSENT_VERSION
            instance.documents_deleted_at = None
        elif validated_data.get("document_storage_consented") is False:
            instance.document_storage_consented = False
            instance.document_storage_consented_at = None
            instance.document_storage_consent_version = None

        instance.save()
        return instance
