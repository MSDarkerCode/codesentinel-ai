# Failure Handling: Service Outages and Recovery

| Field | Value |
|---|---|
| Document ID | OPS-01 |
| Version | 1.0 (Draft) |
| Owner | DA-INFRA (runbooks) · Manav Sharma (operator) |
| Date | 2026-12-16 |
| Related | [ERROR_HANDLING §5–6](../architecture/ERROR_HANDLING.md) (retry policy, degradation matrix: what the code does) · [LOGGING_MONITORING §6.2](../architecture/LOGGING_MONITORING.md) (alerts) · [ROLLBACK_PLAN](ROLLBACK_PLAN.md) · [BACKUP_AND_RECOVERY](BACKUP_AND_RECOVERY.md) · C-OPS-01 (no on-call) |

ERROR_HANDLING defines how the code behaves when something fails. This document is the **operator runbook**: how each failure is detected, what users see, and the exact steps to recover. There is no on-call; alerts are handled best-effort (C-OPS-01).

---

## 1. Failure Catalogue

| ID | Failure | Detected by | Automatic behaviour | User impact |
|---|---|---|---|---|
| FH-01 | ML service down / crash-looping | `MLBreakerOpen`, `ContainerRestarting`, `/readyz` | Breaker opens; degraded results (rules only), not cached | Banner "Partial results" |
| FH-02 | ML slow / overloaded | `LatencySLOBurn`, `ML_OVERLOADED` rate | Timeouts → retry once → degraded | Slower or partial results |
| FH-03 | ML not ready after deploy (model hash mismatch) | `/readyz` false; deploy health check fails | Host keeps old revision (if health-gated) | None if gated |
| FH-04 | Redis unavailable | Gateway `/readyz`, `ServiceDown` | Cache bypassed; rate limits fail **closed** for guests, open (logged) for signed-in users; uploads/repo scans return `DEPENDENCY_UNAVAILABLE`; sessions fall back to MongoDB (ERROR_HANDLING §6, REDIS_DESIGN §9) | Uploads/repo scans and live progress unavailable; snippets slower |
| FH-05 | Redis memory high | `RedisMemoryHigh` | Cache writes shed at 80%, stopped at 90% ([CACHE_STRATEGY](../data/CACHE_STRATEGY.md)) | Fewer cache hits |
| FH-06 | MongoDB unavailable / Atlas maintenance | `/readyz`, `HighErrorRate` | Gateway returns 503 `DEPENDENCY_UNAVAILABLE`; guest analysis continues without persistence | Sign-in, history unavailable |
| FH-07 | MongoDB storage near limit | `StorageHigh` | None | Writes fail at limit |
| FH-08 | Worker down | `QueueBacklog`, no `job_*` events | Jobs wait in queue; stalled jobs re-delivered on restart | Upload/repo progress stalls |
| FH-09 | Jobs failing repeatedly | `DLQGrowing` | Retries (3, exponential) then DLQ | Job `failed` with code |
| FH-10 | Stuck scans (`running` > 30 min) | Sweeper log `scan_stuck` | Sweeper marks `failed` with `JOB_TIMEOUT` | Scan shows failed |
| FH-11 | Web (Vercel) outage or bad deploy | `ServiceDown` (web probe) | — | Site unavailable |
| FH-12 | Google OAuth outage | `auth_failed` spike with provider errors | Existing sessions continue | New sign-ins fail |
| FH-13 | JWKS fetch failing | `JwksFetchFailing` | Cached keys used; unknown `kid` fails closed | New sessions after key rotation fail |
| FH-14 | GitHub API rate limit / outage | Job failures `GITHUB_RATE_LIMITED`/`UPSTREAM_ERROR` | Retry with backoff; then fail | Repo scans fail |
| FH-15 | AI provider outage / budget cap | `ai_fallback_total` spike | Deterministic explanation fallback ([MODEL_FALLBACK](../ai/MODEL_FALLBACK.md)) | Template explanations |
| FH-16 | Abuse / traffic spike | `RateLimitSpike`, `AuthFailureSpike` | 429s; IP blocks ([RATE_LIMITING](../security/RATE_LIMITING.md)) | Legitimate users mostly unaffected |
| FH-17 | Secret leaked | Gitleaks, provider alert, report | — | Depends on secret |
| FH-18 | Host region outage | All probes | — | Full outage |

---

## 2. Runbooks

Each runbook: **check → fix → verify → record**. Record every incident in `docs/delivery/BLOCKERS.md` (or an incident note for user-visible outages > 30 min).

### RB-01 ML down or crash-looping (FH-01, FH-03)

1. Check: host logs for the `ml` service (`<host-cli> logs ml --since 30m`); look for OOM, `model_verify_failed`, import errors.
2. OOM → reduce `ML_WORKERS` to 1 or move to a larger instance; restart.
3. Model verification failure → redeploy the previous image ([ROLLBACK_PLAN §3](ROLLBACK_PLAN.md)).
4. Verify: `curl -fsS https://<ml-internal>/readyz` via the Gateway's `/readyz` (`ml: ok`), breaker closes (`ml_breaker_state == 0`).
5. Degraded results stored during the outage are marked `degraded`; users can re-analyze. No data repair needed.

### RB-02 Redis unavailable (FH-04, FH-05)

1. Check provider status page and `redis-cli -u "$REDIS_URL" --tls ping` from the host shell.
2. Memory high: `redis-cli --bigkeys`, check keys without TTL (`SCAN` + `TTL` script `pnpm --filter gateway ops:redis-ttl-audit`); never `FLUSHALL` (queues live in Redis).
3. Provider outage: wait; jobs resume automatically (BullMQ). For outages > 30 min turn on the status banner (`FLAGS=…,statusBanner=on`, text in `STATUS_BANNER_TEXT`).
4. Verify: Gateway `/readyz` `redis: ok`; queue depth draining.

### RB-03 MongoDB unavailable or full (FH-06, FH-07)

1. Check Atlas status and the cluster metrics page.
2. Storage high: run retention sweep now (`pnpm --filter gateway ops:retention --now`), check largest collections (`db.stats()` via `mongosh`), consider stored-code clean-up; upgrade tier only with owner approval (cost).
3. Restore needed (corruption, bad migration) → [BACKUP_AND_RECOVERY §4](BACKUP_AND_RECOVERY.md).

### RB-04 Jobs stalled or failing (FH-08 – FH-10)

1. `pnpm --filter gateway ops:queues` (counts per state per queue).
2. Worker down → restart the worker service; stalled jobs are re-delivered.
3. DLQ: inspect via Admin → Jobs; retry after fixing the cause, or discard with a reason (audited).
4. Systematic failure after a deploy → [ROLLBACK_PLAN](ROLLBACK_PLAN.md).

### RB-05 Authentication problems (FH-12, FH-13)

1. Google outage: nothing to do; banner if prolonged.
2. JWKS failing: check Web `/api/auth/jwks` responds; check Gateway egress to Web. After a signing-key rotation, keep the old key published until all tokens expire ([AUTHENTICATION §5.3](../architecture/AUTHENTICATION.md)).

### RB-06 Leaked secret (FH-17)

1. Rotate immediately in the secret store (order in [ENVIRONMENT_CONFIGURATION §5](ENVIRONMENT_CONFIGURATION.md)), redeploy affected services.
2. Revoke at the provider (GitHub App key, Google secret, Atlas user password).
3. Remove from git history only if never pushed publicly; otherwise treat as compromised regardless.
4. Review logs for misuse; record per [SECURITY §9](../architecture/SECURITY.md).

### RB-07 Region outage (FH-18)

Accepted risk for the demo (single region). Wait for provider recovery. If > 24 h and the owner decides, redeploy to another region from images + latest backup ([BACKUP_AND_RECOVERY §5](BACKUP_AND_RECOVERY.md)).

---

## 3. Recovery Objectives

| Objective | Target | Basis |
|---|---|---|
| RTO (service back) | ≤ 4 h during the owner's waking hours | No on-call (C-OPS-01) |
| RPO (data loss) | ≤ 7 days (weekly dump) or Atlas backup interval if available | [BACKUP_AND_RECOVERY](BACKUP_AND_RECOVERY.md) |
| Degraded analysis available | Whenever Gateway is up | ERROR_HANDLING §6 |

## 4. Game Days

Before R1 and R2, run once on staging and record results in `reports/gameday-<date>.md`:

| Drill | How |
|---|---|
| Kill ML | `docker compose stop ml` (local) / stop service (staging) during L1 |
| Kill Redis | Stop Redis container during an upload job |
| Kill worker mid-job | Stop worker; restart; check checkpoint resume |
| Restore drill | [BACKUP_AND_RECOVERY §6](BACKUP_AND_RECOVERY.md) |
| Rollback drill | [ROLLBACK_PLAN §6](ROLLBACK_PLAN.md) |
