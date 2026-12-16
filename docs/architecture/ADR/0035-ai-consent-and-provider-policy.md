# ADR-0035: Per-provider consent for code; second provider only for code-free tasks

| Field | Value |
|---|---|
| Status | **Proposed** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | FR-AI-07, NFR-AI-08, NFR-PRIV-06, OQ-25 |

## Context

Sending user code to external AI providers is the most sensitive data flow in the system. A cross-provider fallback improves availability but would send code to a provider the user did not agree to.

## Decision

Require explicit, revocable consent naming each provider before code is sent (Anthropic for LLM calls; MongoDB/Voyage for code embeddings). Code-bearing tasks (explain, fix, chat with code tools) never fall back to a provider the user has not consented to; a second LLM provider (Gemini Flash, paid tier) may serve only code-free tasks (summaries from statistics, deterministic-triage narratives, lessons). Without consent, users get deterministic explanations and code-free features. Prompts and completions are never logged.

## Alternatives Considered

- Implicit consent via terms of service: weaker privacy.
- No second provider: simpler; reduces availability of code-free features (acceptable fallback is deterministic).

## Consequences

- (+) Clear, auditable data flows.
- (−) Some users will not consent; AI value lower for them (A-26).

## Related

[GUARDRAILS §3](../../ai/GUARDRAILS.md), [MODEL_FALLBACK §3.7](../../ai/MODEL_FALLBACK.md)
