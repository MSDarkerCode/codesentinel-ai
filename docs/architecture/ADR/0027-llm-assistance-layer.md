# ADR-0027: Add an LLM assistance layer ("CodeSentinel Assist") behind feature flags

| Field | Value |
|---|---|
| Status | **Proposed** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OBJ-6, FR-AI-01–12, FR-OPT-01, OQ-24 |

## Context

Phase 1 kept generative AI to one optional R3 item (FR-OPT-01). Explanations from rule metadata are accurate but generic; users (P1) want explanations tied to their own code, and fixes that are safe. LLM costs at the low end of the market have fallen far enough that grounded explanations cost well under a US cent each.

## Decision

Add a second AI layer (L2) for **assistance only**: explain findings (AF-1), suggest verified fixes (AF-2), summarize scans (AF-3), triage repos (AF-4), answer scan questions (AF-5) and publish weakness lessons (AF-6). L1 detection remains the sole authority on findings. All L2 features are behind the `assist` flag, require sign-in, respect per-provider consent for code, have budgets and deterministic fallbacks, and are evaluation-gated. Explanations plus the safety/budget requirements are proposed for R2 (OQ-24); the rest are R3.

## Alternatives Considered

- Keep FR-OPT-01 only: least work, little value.
- LLM-based detection: non-deterministic verdicts would undermine reproducibility and the benchmarked models.
- Full autonomous agent that edits repos: too risky and out of scope (OOS-02).

## Consequences

- (+) Clear user value; strong portfolio story (RAG, agents, evals, guardrails).
- (+) Bounded risk: advisory outputs, verification, fallbacks.
- (−) New external dependency, privacy questions (consent) and evaluation work.
- (−) Scope growth: managed by moving semantic search to R3 if OQ-24 is accepted.

## Related

[AI_SYSTEM_DESIGN](../../ai/AI_SYSTEM_DESIGN.md), [FUNCTIONAL_REQUIREMENTS §18a](../../requirements/FUNCTIONAL_REQUIREMENTS.md)
