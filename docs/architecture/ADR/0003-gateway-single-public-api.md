# ADR-0003: Gateway is the only public business API; ML is private

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | SP-03, NFR-SEC-03, AP-1 |

## Context

Exposing the ML service directly would duplicate auth, rate limiting and validation, and would put the most expensive resource (CPU inference) on the internet.

## Decision

The **Gateway** is the single public entry point for business operations. The **ML service has no public ingress**: it is reachable only on the host's private network and additionally requires a service JWT. The Web service calls the Gateway server-side (BFF) and never calls ML. The browser talks to the Gateway directly only for SSE and uploads, using short-lived scoped tokens.

## Alternatives Considered

- Public ML with API keys: larger attack surface, duplicated policy.
- API gateway product (Kong etc.): too heavy for the budget.

## Consequences

- (+) One place for auth, limits, quotas, caching and audit.
- (+) ML can be replaced or scaled without client changes.
- (−) Gateway becomes a critical path; it must stay stateless and horizontally scalable.

## Related

[ARCHITECTURE §3](../ARCHITECTURE.md), [SECURITY §2](../SECURITY.md)
