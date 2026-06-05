from apps.core.models import AuditEvent


SENSITIVE_METADATA_KEYS = {
    "resume_text",
    "cover_letter_text",
    "raw_text",
    "document_text",
}


def record_audit_event(
    *,
    event_type,
    user=None,
    resource_type="",
    resource_id="",
    metadata=None,
):
    safe_metadata = _sanitize_metadata(metadata or {})
    return AuditEvent.objects.create(
        event_type=event_type,
        user=user if getattr(user, "is_authenticated", False) else None,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id not in (None, "") else "",
        metadata=safe_metadata,
    )


def _sanitize_metadata(metadata):
    sanitized = {}
    for key, value in metadata.items():
        if key in SENSITIVE_METADATA_KEYS:
            sanitized[f"{key}_present"] = bool(value)
            continue
        if isinstance(value, str) and len(value) > 255:
            sanitized[key] = value[:255]
            continue
        sanitized[key] = value
    return sanitized
