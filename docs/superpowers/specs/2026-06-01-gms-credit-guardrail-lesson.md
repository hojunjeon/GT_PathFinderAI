# GMS Credit Guardrail Lesson

## Failed Assumption

Retrying or re-submitting an AI request is not free. A response that fails JSON parsing or schema validation may already have consumed GMS credits, and duplicate browser/API submissions can create multiple paid calls for the same logical work.

## New Invariant

All paid GMS paths must fail closed before spending when the request is duplicate, already in progress, over the local prompt budget, or during a provider cooldown. After a billable GMS response, the system must not automatically retry invalid JSON or schema-invalid content.

## Regression Check

Keep tests that prove:

- Invalid JSON, schema failure, timeout, 429, and 5xx text responses make at most one GMS request.
- Oversized aggregate text input and oversized image prompts fail before any GMS request.
- Duplicate core-analysis input reuses the completed analysis or blocks the already-failed/in-progress one without another AI call.
- Plan and interview generation return `generation_in_progress` without an AI call when an in-flight lock exists.
- Repeated provider failures open the Django AI provider circuit so the next request does not call FastAPI/GMS.
