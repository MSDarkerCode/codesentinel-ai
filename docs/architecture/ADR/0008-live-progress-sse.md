# ADR-0008: Live progress via SSE directly to the Gateway, with polling fallback

| Field | Value |
|---|---|
| Status | **Proposed** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | FR-ANL-09, OQ-07, A-18, C-TEC-11 |

## Context

The browser needs real-time job progress. Serverless web hosting may cap execution time or buffer streaming responses, so long-lived streams through the Web service are risky.

## Decision

The browser opens an **EventSource directly to the Gateway** (`/api/v1/jobs/{id}/events?st=…`) using a **single-use, job-scoped stream token** (60 s) obtained through the BFF. The Gateway fans out events from Redis pub/sub (`cs:job:{id}:ev`), sends a catch-up state on connect, heartbeats every 15 s and honours `Last-Event-ID`. If the stream fails twice or is silent for 20 s, the client **falls back to polling** `GET /jobs/{id}` every 2 s. Proposed until the P1 spike validates A-18 on the chosen hosts.

## Alternatives Considered

- SSE through a Next.js route handler: simplest auth, but subject to function duration/buffering limits.
- WebSockets: bidirectional capability not needed; more infrastructure.
- Polling only: simpler but less responsive and more requests.

## Consequences

- (+) Real-time UX independent of the Web host's limits.
- (+) Any Gateway replica can serve any stream (pub/sub fan-out).
- (−) Token in query string (EventSource can't set headers); mitigated by single use, 60 s expiry, job binding and log redaction.
- (−) CORS needed on the SSE route.

## Related

[SYSTEM_DESIGN §3.7, §4.8](../SYSTEM_DESIGN.md), [AUTHENTICATION §5.1](../AUTHENTICATION.md)
