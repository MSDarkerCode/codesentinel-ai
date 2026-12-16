# Rate Limiting and Abuse Prevention

| Field | Value |
|---|---|
| Document ID | SEC-04 |
| Version | 1.0 (Draft) |
| Owner | DA-BE (implementation) · DA-SEC (policy) · Manav Sharma (values, OQ-08) |
| Date | 2026-12-16 |
| Related | [REDIS_DESIGN §5.1](../architecture/REDIS_DESIGN.md) (Lua limiter) · [BUSINESS_LOGIC §8](../backend/BUSINESS_LOGIC.md) (quotas) · [backend/API_SPECIFICATION §2](../backend/API_SPECIFICATION.md) (tier per route) · FR-SYS-04, FR-GST-01 · NFR-SEC-11 · T12, T14, T32 |

This document is authoritative for limit tiers, quotas, IP blocks and abuse responses. Values marked † come from config (`RATE_LIMIT_*`, `QUOTA_*`) and are interim until OQ-08 is closed.

---

## 1. Layers

| Layer | Where | What it limits |
|---|---|---|
| L-1 Edge | Vercel / host platform | Volumetric attacks (provider defaults) |
| L-2 BFF | Web (Better Auth limiter for `/api/auth/*`) | Sign-in attempts |
| L-3 Rate limits | Gateway middleware, sliding window in Redis | Requests per subject per tier (§2) |
| L-4 Quotas | Gateway service layer | Analyses per user per UTC day (§3) |
| L-5 Concurrency | Gateway (active jobs), ML (in-flight requests) | Parallel heavy work |
| L-6 Abuse blocks | Gateway | Temporary IP blocks (§4) |
| L-7 AI budgets | Assist module | Spend per user/day and globally per month ([AI_COST_OPTIMIZATION](../ai/AI_COST_OPTIMIZATION.md)) |

## 2. Rate-Limit Tiers †

Subject = `u:{userId}` for signed-in users, `ip:{sha256(ip + daily salt)}` for guests and unauthenticated routes.

| Tier | Limit / window | Subject | Used by |
|---|---|---|---|
| `read` | 120 / 60 s | user | GET endpoints |
| `write` | 30 / 60 s | user | Mutations, token issuance |
| `analyze` | 10 / 60 s | user | #3, #17 |
| `guest-analyze` | 5 / 24 h | IP | #3 as guest (FR-GST-01) |
| `explain` | 20 / 60 s | user | #20 |
| `export` | 10 / 60 s | user | #19 |
| `search` | 20 / 60 s | user | #28 |
| `assist` | 10 / 60 s (+ AI budgets) | user | A3–A5 |
| `stream` | 10 connections / 60 s | user | #8 |
| `beacon` | 20 / 60 s, body ≤ 4 KB | IP | #35 |
| `webhook` | 120 / 60 s | installation | Webhooks |
| `admin` | 60 / 60 s | admin | Admin routes |
| auth (Better Auth) | 10 / 60 s per IP on `/api/auth/sign-in/*` | IP | Sign-in |

FR-SYS-04's "30 requests/min per user" applies to **writes**; reads get a higher tier because one page view fans out to several reads (interpretation recorded in BUSINESS_LOGIC §8 for owner confirmation, OQ-08). Route → tier mapping is declared in the route registry and generated into [backend/API_SPECIFICATION §2](../backend/API_SPECIFICATION.md).

## 3. Quotas and Concurrency †

| Limit | Value | Reset | Error |
|---|---|---|---|
| Analyses per user per day (snippets + rescans) | 100 (`QUOTA_DAILY_FREE`) | 00:00 UTC | 429 `QUOTA_EXCEEDED` with `resetAt` |
| Guest analyses per IP | 5 / 24 h (`GUEST_SCANS_PER_DAY`) | Rolling | 429 `GUEST_LIMIT_REACHED` |
| Active jobs per user (upload + repo) | 1 running + 2 queued (BR-9.4) | On job end | 409 `CONFLICT` (`ACTIVE_JOB_LIMIT`) |
| Files per upload / repo scan | 50 / 500 | — | 413 / skipped |
| ML in-flight requests per worker | Gunicorn backlog + semaphore ([MODEL_SERVING §4](../ml/MODEL_SERVING.md)) | — | 503 `ML_OVERLOADED` |
| SSE connections per user | 5 concurrent | On close | 429 |
| Admin-raised user quota | Per user via `PATCH /admin/users/:id` (audited) | — | — |

## 4. Abuse Detection and Blocks

| Signal | Threshold † | Response | Duration |
|---|---|---|---|
| Repeated `PARSE_ERROR` / `PAYLOAD_TOO_LARGE` / `VALIDATION_ERROR` from one IP | > 50 / h | IP block: all requests 429 `RATE_LIMITED` with `Retry-After` | 1 h |
| Rate-limit rejections from one IP across subjects | > 200 / 10 min | IP block | 1 h, doubling up to 24 h |
| Auth failures from one IP | > 50 / 10 min | Better Auth limiter + `AuthFailureSpike` alert | Provider default |
| Invalid webhook signatures from one source | > 20 / h | Drop without processing; alert | 1 h |
| Guest scans from many IPs with identical code | Watch only | Consider bot check (OQ-15) | — |

Blocks are stored as `cs:block:ip:{hash}` with TTL; admins can view and clear blocks (`DELETE /admin/blocks/{hash}` is **not** built in R1: clear via `redis-cli DEL` by the owner, recorded in audit notes).

## 5. Response Format

All rejections use the error envelope ([API_RESPONSE_FORMAT](../backend/API_RESPONSE_FORMAT.md)) and headers:

```
HTTP/1.1 429 Too Many Requests
Retry-After: 17
RateLimit-Limit: 30
RateLimit-Remaining: 0
RateLimit-Reset: 17
```

Successful responses on limited routes also send `RateLimit-*` so the Web can disable buttons ahead of time.

## 6. Failure Behaviour

If Redis is unavailable: guest tiers fail **closed**; signed-in tiers fail **open** with a log line `rate_limit_bypassed` and in-process counters per replica; quotas count in process memory (REDIS_DESIGN §9).

## 7. Observability

Metrics `rate_limit_rejections_total{route_group,subject_type}`, `quota_exhausted_total`, `ip_blocks_active`; alerts `RateLimitSpike`, `AuthFailureSpike` ([LOGGING_MONITORING §6.2](../architecture/LOGGING_MONITORING.md)).

## 8. Tests and Commands

| Test | Where |
|---|---|
| Lua limiter edges with fake clock | IT-GW-07 |
| Tier per route (registry) | API-G-08 |
| Load behaviour at 2× limit | L5 ([PERFORMANCE_TEST_PLAN](../testing/PERFORMANCE_TEST_PLAN.md)) |
| Guest flood / IP block | SEC-12 |

Inspect a subject: `redis-cli -u "$REDIS_URL" --tls ZCARD "cs:rl:u:<uid>:write"` · list blocks: `redis-cli --scan --pattern 'cs:block:ip:*'`.
