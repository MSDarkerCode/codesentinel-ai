# Logging & Monitoring: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-10 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [ERROR_HANDLING](ERROR_HANDLING.md) · [SCALABILITY](SCALABILITY.md) · [ADR-0023](ADR/0023-observability-stack.md) · NFR-OBS-01–05 |

---

## 1. Goals

| Goal | Signal |
|---|---|
| Know when users are hurting | SLO burn alerts (§6) |
| Find *why* quickly | Distributed traces + correlated logs |
| Watch model behaviour | Prediction distributions, feedback FP rate, drift |
| Protect free-tier budgets | Redis memory, DB storage, queue depth, request volume |
| Measure success metrics | Product events ([ADR-0020](ADR/0020-product-analytics-events.md)) |

---

## 2. Telemetry Architecture

```mermaid
flowchart LR
    subgraph Services
        W[Web<br/>Next.js instrumentation]
        A[Gateway API<br/>pino + OTel + prom-client]
        K[Worker<br/>pino + OTel + prom-client]
        M[ML<br/>structlog + OTel + prometheus-client]
    end
    C[OTel Collector<br/>optional, local/self-hosted]
    B[(Observability backend<br/>traces · metrics · logs)]
    D[Dashboards & Alerts]
    U[Uptime monitor]

    W -- OTLP --> B
    A -- OTLP --> C
    K -- OTLP --> C
    M -- OTLP --> C
    C --> B
    A -- stdout JSON --> B
    B --> D
    U -- probes --> A & W
```

- **Local:** Docker Compose runs an OTel Collector, Jaeger (traces), Prometheus and Grafana from `infra/`.
- **Production:** OTLP straight to a managed backend with a free tier (choice in [ADR-0023](ADR/0023-observability-stack.md); verify limits). If the host offers log drains, stdout logs ship there too.

---

## 3. Logging

### 3.1 Format

JSON, one object per line, to stdout.

```json
{
  "ts": "2026-12-16T05:30:00.123Z",
  "level": "info",
  "service": "gateway-api",
  "env": "prod",
  "version": "1.4.2+3f2a1c9",
  "msg": "request_completed",
  "requestId": "req_01JF5W3Q8M2Z",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "userHash": "u_9c1e…",
  "http": { "method": "POST", "route": "/api/v1/analyze", "status": 200, "durationMs": 412 },
  "analysis": { "language": "c", "units": 1, "cached": false, "degraded": false, "modelSet": "2027.01.0" }
}
```

### 3.2 Standard fields

| Field | All logs | Notes |
|---|---|---|
| `ts`, `level`, `service`, `env`, `version`, `msg` | ✅ | `msg` is a stable snake_case event name |
| `requestId`, `traceId`, `spanId` | ✅ when in a request/job | From middleware / OTel context |
| `userHash` | when authenticated | `sha256(userId + LOG_SALT)` truncated, never raw IDs or emails |
| `jobId`, `queue`, `attempt` | worker | |
| `err` (`type`, `message`, `stack`, `code`) | on errors | Stack only at `error`/`fatal` |

### 3.3 Levels

| Level | Use |
|---|---|
| `fatal` | Process cannot continue (exits) |
| `error` | 5xx, failed jobs after retries, unexpected exceptions |
| `warn` | 401/403/429 spikes, degraded mode, retries, slow operations (> 2× budget) |
| `info` | Request completion, job lifecycle, startup/shutdown, admin actions |
| `debug` | Development only (off in prod) |

### 3.4 Redaction (mandatory)

| Never log | How it is enforced |
|---|---|
| Source code, snippets, diffs | Bodies are not logged; pino `redact` for `req.body`, `*.code`, `*.content`, `*.patch`, `*.snippet` |
| Tokens, cookies, secrets | `redact`: `req.headers.authorization`, `req.headers.cookie`, `res.headers["set-cookie"]`, query `st` |
| Email, name, full IP | Not passed to loggers; IP truncated to /24 (IPv4) or /48 (IPv6) when needed |
| Request/response bodies in traces | OTel HTTP instrumentation with body capture disabled |
| Secret-shaped strings anywhere in a log line | Redaction hook runs the [SECRET_DETECTION](../security/SECRET_DETECTION.md) catalogue as a second line of defence |

A unit test asserts that a request carrying code and tokens produces log lines with none of them.

### 3.5 Key log events

| Event (`msg`) | Service | Fields |
|---|---|---|
| `request_completed` | all HTTP | http.*, durationMs |
| `request_failed` | all HTTP | code, status |
| `analysis_completed` | gateway | language, units, cached, degraded, modelSet, mlMs |
| `ml_breaker_state` | gateway | state (open/half-open/closed) |
| `job_started` / `job_progress` (every 10%) / `job_completed` / `job_failed` | worker | jobId, queue, units, durationMs, code |
| `auth_failed` | gateway | reason (bad_sig, expired, wrong_aud), ipPrefix |
| `webhook_received` / `webhook_rejected` | gateway | event, deliveryId, reason |
| `admin_action` | gateway | action, targetType (mirrors `audit_logs`) |
| `model_loaded` | ml | model, version, loadMs, memoryMb |
| `inference_completed` | ml | units, windows, perModelMs |

Retention: 7–14 days in the backend (free-tier dependent); audit trails live in `audit_logs` (365 d), not in logs.

---

## 4. Metrics

Naming follows Prometheus conventions (`snake_case`, base units, `_total` for counters). Labels are **bounded** (no user, scan or request IDs).

### 4.1 Golden signals (all HTTP services)

| Metric | Type | Labels |
|---|---|---|
| `http_server_requests_total` | counter | service, method, route, status_class |
| `http_server_request_duration_seconds` | histogram (buckets 0.05…10 s) | service, method, route |
| `http_server_in_flight_requests` | gauge | service |

### 4.2 Gateway & worker

| Metric | Type | Labels | Purpose |
|---|---|---|---|
| `analysis_requests_total` | counter | source, language, cached, degraded, guest | Volume, cache hit rate (SM-13) |
| `analysis_duration_seconds` | histogram | cached | NFR-PERF-01/02 |
| `ml_client_requests_total` | counter | endpoint, outcome (ok/timeout/error/breaker_open) | Dependency health |
| `ml_client_duration_seconds` | histogram | endpoint | |
| `ml_breaker_state` | gauge (0 closed, 1 half, 2 open) | — | NFR-AVL-03 |
| `cache_operations_total` | counter | cache (analysis/explain/prefs/…), result (hit/miss/error) | |
| `rate_limit_rejections_total` | counter | route_group, subject_type | Abuse |
| `quota_exhausted_total` | counter | plan | |
| `queue_depth` | gauge | queue, state (waiting/active/delayed/failed) | NFR-SCAL-05 |
| `job_duration_seconds` | histogram | queue, job_name, outcome | NFR-PERF-06 |
| `job_units_processed_total` | counter | queue | Throughput |
| `sse_connections` | gauge | — | |
| `sse_fallback_polling_total` | counter | — | A-18 validation |
| `webhook_events_total` | counter | event, outcome | |
| `github_api_requests_total` / `github_rate_limit_remaining` | counter / gauge | — | C-BUS-03 |
| `feedback_total` | counter | verdict | SM-22 |
| `ip_blocks_active` | gauge | — | Abuse blocks ([RATE_LIMITING §4](../security/RATE_LIMITING.md)) |
| `drift_psi` | gauge | signal, language | [MODEL_DRIFT_MONITORING](../ml/MODEL_DRIFT_MONITORING.md) |
| `feedback_fp_share` | gauge | source (rule/model) | `FalsePositiveRise` |

### 4.3 ML service

| Metric | Type | Labels | Purpose |
|---|---|---|---|
| `ml_inference_duration_seconds` | histogram | model, stage (tokenize/infer/postprocess) | NFR-PERF-03 |
| `ml_units_total` | counter | language | |
| `ml_windows_per_unit` | histogram | — | Long-code behaviour |
| `ml_prediction_probability` | histogram (buckets 0.0…1.0 by 0.1) | model | Drift (NFR-OBS-05) |
| `ml_predictions_total` | counter | model, label | |
| `ml_model_info` | gauge (=1) | model, version, model_set | Version visibility |
| `ml_parse_failures_total` | counter | language, reason | A-11 validation |
| `ml_rule_findings_total` | counter | pack, severity | |
| `ml_agreement_total` | counter | agreement (0–3) | Drift DR-5 |
| `ml_model_skipped_total` | counter | model, reason | Drift DR-8 |
| `ml_explain_duration_seconds` | histogram | method (shap/ig) | NFR-PERF-08 |
| `process_resident_memory_bytes` | gauge | worker | A-10 validation |

### 4.4 Infrastructure (from providers or exporters)

| Metric | Source | Alert use |
|---|---|---|
| Redis used memory / max | Provider metrics or `INFO memory` poll job | RedisMemoryHigh |
| Redis commands per day | Provider | Free-tier budget |
| MongoDB storage size | Atlas metrics / `dbStats` poll job | StorageHigh |
| Container CPU / memory / restarts | Host | ContainerRestarting |
| Web vitals (LCP, INP, CLS) | Next.js `reportWebVitals` → `/client-errors` (beacon type `vitals`) | NFR-PERF-04/05 |

---

## 5. Tracing

| Aspect | Setting |
|---|---|
| Propagation | W3C `traceparent` / `tracestate` from Web → Gateway → ML; Worker continues traces via `traceparent` stored in job data (linked spans) |
| Sampling | Parent-based; 100% for errors and requests slower than 2 s (tail-based in the collector when available); 20% otherwise † |
| Auto-instrumentation | HTTP (undici, Express), MongoDB, ioredis, FastAPI |
| Manual spans | `analysis.normalize`, `analysis.cache_lookup`, `analysis.personalize`, `ml.detect`, `ml.parse`, `ml.rules`, `ml.features`, `ml.infer.codebert`, `ml.infer.xgboost`, `ml.infer.gboost`, `ml.ensemble`, `job.batch`, `export.pdf` |
| Span attributes | `cs.language`, `cs.units`, `cs.cached`, `cs.degraded`, `cs.model_set`, `cs.queue` (no code, no user IDs) |

QAS-9 target: one trace shows the full Web → Gateway → ML path with per-stage timing.

---

## 6. SLOs and Alerts

### 6.1 Service level objectives (demo / beta)

| SLO | Indicator | Target | Window |
|---|---|---|---|
| SLO-1 Availability | Successful (non-5xx) Gateway requests ÷ all | 99% | 30 d |
| SLO-2 Snippet latency | Uncached analyses ≤ 3 s | 95% | 7 d |
| SLO-3 Cached latency | Cached analyses ≤ 150 ms | 95% | 7 d |
| SLO-4 Job success | Jobs completed ÷ jobs finished (excl. cancelled) | 98% | 7 d |
| SLO-5 Progress freshness | SSE event lag ≤ 2 s | 95% | 7 d |

### 6.2 Alert rules

| Alert | Condition | Severity | Action |
|---|---|---|---|
| `ServiceDown` | Uptime probe fails 3× over 5 min | Page (email/push) | Check host status, restart |
| `HighErrorRate` | 5xx > 5% for 10 min | Page | Check traces for `request_failed` |
| `LatencySLOBurn` | SLO-2 burn rate > 6× over 1 h | Notify | Check ML latency, cold starts |
| `MLBreakerOpen` | `ml_breaker_state == 2` for > 5 min | Page | Check ML health / memory |
| `QueueBacklog` | `queue_depth{state="waiting"}` > 50 for 15 min | Notify | Scale worker / check ML |
| `DLQGrowing` | Failed jobs > 10 | Notify | Inspect, retry/discard |
| `RedisMemoryHigh` | Used > 80% of max | Notify | Reduce TTLs, check keys without TTL |
| `StorageHigh` | Mongo storage > 80% of tier limit | Notify | Retention / upgrade (SCALABILITY §5) |
| `AuthFailureSpike` | `auth_failed` > 50 in 10 min | Notify | Possible attack; check IPs |
| `RateLimitSpike` | Rejections > 200 in 10 min | Notify | Abuse; consider bot check (OQ-15) |
| `ContainerRestarting` | > 3 restarts in 30 min | Page | OOM? Check memory |
| `JwksFetchFailing` | Gateway JWKS refetch errors for > 5 min | Notify | [FAILURE_HANDLING RB-05](../operations/FAILURE_HANDLING.md) |
| `PredictionDrift` | Weekly PSI of `ml_prediction_probability` vs baseline > 0.2 | Notify | [MODEL_DRIFT_MONITORING §5](../ml/MODEL_DRIFT_MONITORING.md) |
| `FalsePositiveRise` | FP share of feedback > 50% over 7 d (min 30 verdicts) | Notify | [MODEL_DRIFT_MONITORING §5](../ml/MODEL_DRIFT_MONITORING.md) |

Runbooks for each alert: [FAILURE_HANDLING §2](../operations/FAILURE_HANDLING.md); drift alerts: [MODEL_DRIFT_MONITORING](../ml/MODEL_DRIFT_MONITORING.md).

Alert routing: email + mobile push from the backend's free notification channel. There is no on-call (C-OPS-01); alerts are best-effort.

---

## 7. Dashboards

| Dashboard | Panels |
|---|---|
| **Overview** | RPS, error rate, p50/p95 latency by route, SLO status, active users (24 h), deploy markers |
| **Analysis** | Requests by language/source, cache hit rate, degraded rate, ML latency by stage, breaker state |
| **Jobs** | Queue depth by state, job duration, throughput (units/min), failures by code, DLQ size |
| **ML models** | Per-model latency, prediction histograms vs baseline, label rates, parse failures, memory per worker |
| **Integrations** | Webhooks by event/outcome, GitHub API usage and remaining limit, PR scan turnaround |
| **Budget** | Redis memory and commands, Mongo storage, request volume vs free-tier limits |
| **Product** | Activation, return rate, feedback mix, explanation views (from `events`) |

The admin console (FR-ADM-01/04) shows a small built-in subset (health, RPM, error rate, queue, model info) so day-to-day checks do not need the external backend.

---

## 8. Health Checks

| Endpoint | Service | Liveness / readiness | Checks |
|---|---|---|---|
| `/healthz` | gateway, ml | Liveness | Process event loop responsive |
| `/readyz` | gateway | Readiness | MongoDB ping (≤ 1 s), Redis ping (≤ 500 ms), JWKS reachable (cached OK) |
| `/readyz` | ml | Readiness | All models loaded; one warm-up inference done at startup |
| `/readyz` | worker | Readiness (internal port) | Redis connection, BullMQ workers running |
| `/api/health` | web | Liveness | Route handler responds |

Uptime probes hit `web /api/health` and `gateway /healthz` every 5 minutes. A `GET /readyz` from the Web's first request wakes sleeping hosts (C-OPS-03).

---

## 9. Implementation Notes

| Service | Setup |
|---|---|
| Web | Next.js `instrumentation.ts` registers OpenTelemetry (Node runtime); `reportWebVitals` beacon |
| Gateway | `otel.ts` loaded via `--import` before app code; pino with `mixin` adding trace IDs; `prom-client` default + custom metrics on an internal port (`:9464/metrics`) |
| Worker | Same as Gateway; BullMQ event listeners update `queue_depth`, `job_*` metrics |
| ML | `structlog` JSON processor with trace context; `opentelemetry-instrumentation-fastapi`; `prometheus_client` multiprocess mode for Gunicorn workers |
