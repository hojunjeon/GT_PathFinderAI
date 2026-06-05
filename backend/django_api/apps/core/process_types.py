ALLOWED_PROCESS_TYPES = {"interview", "coding_test", "job_test", "assignment"}


def allowed_process_types(values):
    return [value for value in values if value in ALLOWED_PROCESS_TYPES]


def unsupported_process_types(values):
    return sorted({value for value in values if value not in ALLOWED_PROCESS_TYPES})
