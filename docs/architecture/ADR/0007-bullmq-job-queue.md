# ADR-0007: BullMQ on Redis with a separate worker process

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | FR-ANL-08, NFR-AVL-04, NFR-SCAL-03 |

## Context

Uploads, repository scans and PR reviews take minutes and must survive restarts, retry on transient failures and report progress. HTTP requests must not block on them.

## Decision

Use **BullMQ** queues (`analysis`, `pr-review`, `maintenance`) on Redis. Jobs are produced by the Gateway API and consumed by a **worker process** built from the Gateway codebase and image, started with a different command. Jobs have attempts, exponential backoff, priorities, a failed set used as the DLQ (7-day retention) and checkpointed progress. Issue writes are idempotent (unique index) so retries never duplicate data.

## Alternatives Considered

- Celery in the ML service: would make ML stateful and Python the orchestrator.
- Cloud queues (SQS/PubSub): extra provider and cost.
- In-process background tasks: lost on restart.

## Consequences

- (+) Durable, observable jobs with retries and priorities.
- (+) Worker scales independently of the API.
- (−) Requires a Redis provider that supports Lua and blocking commands (INTEGRATIONS §5).

## Related

[SYSTEM_DESIGN §5](../SYSTEM_DESIGN.md), [ERROR_HANDLING §4.2](../ERROR_HANDLING.md)
