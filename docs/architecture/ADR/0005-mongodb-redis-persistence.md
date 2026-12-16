# ADR-0005: MongoDB Atlas for long-term memory, Redis for short-term memory

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | C-TEC-01, OBJ-5, FR-MEM-*, FR-HIST-* |

## Context

User memory has two shapes: durable records (history, feedback, preferences, aggregates, embeddings) and fast, expiring state (cache, sessions, rate limits, queues, live progress). Analysis results are heterogeneous nested documents.

## Decision

Use **MongoDB Atlas** as the system of record (documents per DATABASE_SCHEMA, Atlas Vector Search for embeddings) and **Redis** for everything ephemeral (cache-aside results, session secondary storage, sliding-window limits, quotas, BullMQ, pub/sub, recent-scans list, suppression snapshot, transient code). Nothing exists only in Redis unless losing it is acceptable. Separate DB users per service with collection-level roles.

## Alternatives Considered

- PostgreSQL (+ pgvector): strong integrity, but the stack is fixed to MongoDB (C-TEC-01).
- Redis only: not durable enough for history.
- MongoDB only (no Redis): slower hot paths, no good queue/pub-sub.

## Consequences

- (+) Natural fit for nested results; flexible schema evolution with `schemaVersion`.
- (+) Sub-millisecond hot paths; queues and pub/sub for free.
- (−) Two stores to operate and secure.
- (−) Redis must run `noeviction` for BullMQ, so every other key needs a TTL (monitored).

## Related

[DATABASE_SCHEMA](../DATABASE_SCHEMA.md), [SCALABILITY §4.5–4.6](../SCALABILITY.md)
