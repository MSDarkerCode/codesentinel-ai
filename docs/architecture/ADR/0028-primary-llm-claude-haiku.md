# ADR-0028: Claude Haiku 5.5 as primary LLM; Claude Sonnet 5.5 for escalation and judging

| Field | Value |
|---|---|
| Status | **Proposed** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | LR-1–LR-7, NFR-AI-03, C-BUD-01 |

## Context

As of 2026-12-16, Anthropic lists Claude Haiku 5.5 at $0.10 / $0.50 per million input/output tokens (prompts up to 100k tokens) and Claude Sonnet 5.5 at $2 / $10, both with 1M-token context, structured outputs, tool use, effort control and prompt caching. Fable/Mythos models require 30-day data retention. A Gemini Flash model costs $0.75 / $3.75 until 2026-12-31 and $1.50 / $7.50 afterwards.

## Decision

Use `claude-haiku-5-5` for all interactive tasks (explain, fix attempts, summary, triage, chat, classifiers) at `low`/`medium` effort; `claude-sonnet-5-5` for fix escalation after failed verification, offline lessons and LLM-as-judge. Exclude Covered Models (Fable/Mythos) and Opus. Cap prompts at 32k tokens (below Haiku's 100k long-prompt price threshold). Model IDs are pinned snapshots; changes are eval-gated. A second provider is optional and limited to non-code tasks (ADR-0035, OQ-25).

## Alternatives Considered

- Sonnet-first: ~20× higher cost per call with no evidence it's needed for explanations.
- Gemini-first: higher price than Haiku 5.5; second provider adds consent complexity.
- Self-hosted open model: needs GPU (C-TEC-04).

## Consequences

- (+) Monthly AI spend projected at ~USD 5 for beta (AI_COST_OPTIMIZATION).
- (+) One provider simplifies consent and data handling.
- (−) Single-provider dependency, mitigated by deterministic fallbacks.
- (−) Must validate Haiku quality on evals (A-24).

## Related

[LLM_SPECIFICATION](../../ai/LLM_SPECIFICATION.md), [MODEL_CONFIG](../../ai/MODEL_CONFIG.md)
