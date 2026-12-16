# ADR-0020: Product analytics in a MongoDB events collection

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OQ-21, SUCCESS_METRICS §8, NFR-PRIV-03 |

## Context

Success metrics SM-18 to SM-24 need a few product events. A third-party analytics tool adds a provider, a script and privacy questions.

## Decision

Write events to an `events` collection (TTL 180 days) via `POST /client-errors`-style beacons and server-side emitters. Events carry an event name, a **hashed** user ID (secret salt) or anonymous ID, and coarse properties only. Metrics are computed with aggregation pipelines and shown in the admin Product dashboard.

## Alternatives Considered

- Self-hosted or SaaS product analytics: richer, but another service/script.

## Consequences

- (+) No new provider; full control; privacy-friendly.
- (−) Basic analysis only (no funnels UI out of the box).

## Related

[DATABASE_SCHEMA §6.14](../DATABASE_SCHEMA.md)
