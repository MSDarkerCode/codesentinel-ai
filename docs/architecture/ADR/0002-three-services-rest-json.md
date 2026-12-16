# ADR-0002: Three services communicating over REST/JSON

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | C-TEC-01, C-TEC-02, OBJ-1 |

## Context

The platform must demonstrate a multi-service architecture (Next.js, Node.js/Express, Python FastAPI). ML needs Python's ecosystem; orchestration and integrations fit Node's I/O model; the UI needs React with SSR.

## Decision

Build three independently deployable services: **Web** (Next.js), **Gateway** (Express API + a worker process from the same codebase), **ML** (FastAPI). Service-to-service APIs are **REST with JSON**, described in OpenAPI 3.1. Background work uses a Redis-backed queue (ADR-0007) but every service API remains REST.

## Alternatives Considered

- Monolith (Next.js API routes + Python subprocess): simpler but fails the stated architecture and couples ML to web scaling.
- gRPC between Gateway and ML: faster for batches but violates C-TEC-02 and adds tooling.
- Message bus for all communication: unnecessary complexity at this scale.

## Consequences

- (+) Each service scales and deploys independently; ML can be scaled on CPU alone.
- (+) Clear boundaries for testing (contract tests).
- (−) Network hops add latency (~tens of ms) and failure modes, mitigated by timeouts, retries and circuit breaker (ERROR_HANDLING).
- (−) More deployment units to operate.

## Related

[ARCHITECTURE §5](../ARCHITECTURE.md), [API_SPECIFICATION](../API_SPECIFICATION.md)
