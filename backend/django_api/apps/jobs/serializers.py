from django.conf import settings
from rest_framework import serializers

from apps.jobs.models import JobPosting


class JobPostingSerializer(serializers.ModelSerializer):
    raw_text = serializers.CharField(required=True, allow_blank=False)
    writable_fields = {"raw_text"}

    class Meta:
        model = JobPosting
        fields = [
            "id",
            "raw_text",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            unexpected_fields = sorted(set(data.keys()) - self.writable_fields)
            if unexpected_fields:
                raise serializers.ValidationError(
                    {field: "This field is not allowed." for field in unexpected_fields}
                )
        return super().to_internal_value(data)

    def validate_raw_text(self, value):
        if not value.strip():
            raise serializers.ValidationError("모집공고 원문을 입력해 주세요.")
        if len(value) > settings.MAX_JOB_TEXT_CHARS:
            raise serializers.ValidationError(
                f"Ensure this field has no more than {settings.MAX_JOB_TEXT_CHARS} characters."
            )
        return value
