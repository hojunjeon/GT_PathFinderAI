# SSAFY_PJT Working Guardrails

These rules are project-local standing instructions for future Codex work in this workspace.

## Nontrivial Work Requires Delegation

- Treat any code change, UX audit, debugging session, security/privacy work, broad analysis, or multi-step task as nontrivial.
- For nontrivial work, proactively use the smallest useful subagent set before or during implementation. This is standing user authorization for subagent use in this project.
- If the active runtime/tool policy forbids standing subagent authorization, stop and say that clearly before proceeding without agents.
- Do not use subagents for tiny direct answers, single-command checks, or obvious one-line edits.
- Give every subagent a bounded task, file/path scope when relevant, and a concrete output contract. Integrate and verify results locally.

## Clarify Before Acting

- If the user request has more than one plausible meaning, ask a short clarifying question before implementation.
- If acceptance criteria are missing for a risky UX or data-flow change, state the assumption and ask unless local code/specs make the intended behavior obvious.
- Do not discover ambiguity after delivering work that could have been clarified up front.

## UX and Product Flow Gate

- For any UI/UX/product request, inspect the real screens, components, API payloads, and tests before answering or patching.
- Report or fix blocking user-flow issues, including missing required inputs, unclear labels, non-editable saved data, broken consent flows, inaccessible controls, mojibake, and misleading copy.
- Do not answer with generic examples when the user asked for product behavior, implementation, or problem discovery.
- For My Info and analysis flows specifically, verify that stored resume/cover-letter behavior, preparation-type selection, job-posting input, and roadmap/plan generation inputs form a complete usable path.

## Failure Lesson Capture

- When a mistake changes the requested outcome, add or update a short project-local lesson under `docs/superpowers/specs/` or this `AGENTS.md`.
- The lesson must name the failed assumption, the new invariant, and the regression check that prevents repetition.
- Keep the lesson enforceable; avoid vague reminders.

## GMS Credit Guardrails

- Treat every outbound GMS request as paid. Before changing analysis, plan, interview, or image generation, verify the path has preflight validation, duplicate-request blocking, no blind retry after a billable response, and a regression test proving the guard.
- Core analysis must reuse or block identical input fingerprints instead of spending credits again. Failed identical inputs must not be retried unless the user changes the input or a future explicit regenerate flow is added.
- Plan and interview generation must keep a short in-flight lock per analysis so double-clicks, browser retries, and concurrent requests do not reach GMS twice.
- Provider outages must fail closed through the AI provider circuit breaker before new Django requests are sent to FastAPI/GMS.

## Closeout Format

- When the user asks for a short report, obey the requested length exactly.
- Default closeout for UX audits: problem, fix, verification.
