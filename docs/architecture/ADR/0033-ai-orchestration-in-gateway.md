# ADR-0033: AI orchestration runs in the Gateway; the ML service provides analyzer and embedding tools

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | C-TEC-02, AIC-2, AIC-7 |

## Context

AI requests need user identity, consent, budgets, scan data, Redis and SSE streaming (all in the Gateway), and also need analyzers and local embeddings (in the ML service). A new service would break the three-service constraint.

## Decision

Implement the assist orchestrator, LLM client, retrieval queries and tool handlers in the Gateway (`modules/assist/`, `@anthropic-ai/sdk`, `voyageai` client), with long runs in the existing worker (`assist` queue). The ML service adds `/v1/verify-patch` and `/v1/embed/text` (voyage-4-nano) endpoints. No new deployable.

## Alternatives Considered

- Orchestrate in the ML service (Python): richer ML tooling, but it would need user data, budgets and streaming it doesn't have.
- New AI service: violates C-TEC-02.

## Consequences

- (+) Reuses auth, limits, SSE, observability.
- (−) Gateway grows; module boundaries enforced by lint rules.

## Related

[AI_SYSTEM_DESIGN §4.3](../../ai/AI_SYSTEM_DESIGN.md)
