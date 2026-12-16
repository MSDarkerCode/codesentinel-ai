# ADR-0024: API conventions: versioned REST, cursor pagination, one error envelope

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | FR-SYS-02, FR-SYS-05–07, NFR-CMP-03 |

## Context

Consistent APIs reduce client code and make contract testing possible.

## Decision

Path versioning `/api/v1` (Gateway) and `/v1` (ML); JSON camelCase at the Gateway, snake_case inside ML (converted at the boundary); prefixed opaque IDs; ISO-8601 UTC times; cursor pagination `{items, nextCursor}`; allow-listed sorting/filters; `Idempotency-Key` on creating POSTs; IETF `RateLimit-*` headers; one error envelope with stable codes and a `retryable` flag; OpenAPI 3.1 in `packages/contracts` as the source of truth with generated TypeScript types and contract tests.

## Alternatives Considered

- Offset pagination: unstable under inserts, slow for deep pages.
- GraphQL: flexible but heavier, and the REST constraint applies.
- RFC 9457 problem+json: considered; the custom envelope adds `retryable` and `requestId` (a problem+json mapping can be added later).

## Consequences

- (+) Predictable APIs; safe retries; generated clients.
- (−) Custom envelope instead of a standard media type.

## Related

[API_SPECIFICATION](../API_SPECIFICATION.md), [ERROR_HANDLING](../ERROR_HANDLING.md)
