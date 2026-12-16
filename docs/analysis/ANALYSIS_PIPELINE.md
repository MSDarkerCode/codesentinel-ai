# Analysis Pipeline: Complete Execution Flow

| Field | Value |
|---|---|
| Document ID | CA-12 |
| Version | 1.0 (Draft) |
| Owner | DA-BE (orchestration) · DA-ML (inference) · DA-FE (presentation) |
| Date | 2026-12-16 |
| Related | [INFERENCE_PIPELINE](../ml/INFERENCE_PIPELINE.md) (inside the ML service) · [BUSINESS_LOGIC §1, §9, §11](../backend/BUSINESS_LOGIC.md) · [DATA_FLOW](../architecture/DATA_FLOW.md) · [API_CONTRACTS](../architecture/API_CONTRACTS.md) · [SYSTEM_DESIGN §5](../architecture/SYSTEM_DESIGN.md) |

This document follows one analysis end to end, across all three services, for each input type. ML-internal steps are summarized; their detail is in [INFERENCE_PIPELINE](../ml/INFERENCE_PIPELINE.md).

---

## 1. Flows at a Glance

| Flow | Trigger | Path | Mode | Typical time |
|---|---|---|---|---|
| A Snippet (signed in) | Analyze button | Web → BFF → Gateway → ML → Mongo/Redis | Sync | ≤ 3 s p95 |
| B Snippet (guest) | Demo Analyze | Same, no persistence | Sync | ≤ 3 s p95 |
| C Upload / ZIP (R2) | Dropzone | Browser → Gateway → queue → Worker → ML (batches) | Async + SSE | ≥ 100 files/min |
| D Repository (R2) | Scan button | Web → Gateway → queue → Worker → GitHub + ML | Async + SSE | ≥ 100 files/min |
| E Pull request (R2) | GitHub webhook | GitHub → Gateway → queue → Worker → ML → GitHub comments | Async | Minutes |
| F Re-scan | Re-scan button | As A (or D) with `parentScanId`, plus diff | Sync/async | As A/D |
| G Policy re-evaluation | Policy switch → Save | Gateway only (stored probabilities) | Sync | < 200 ms |

---

## 2. Flow A: Snippet Analysis (signed in)

```mermaid
sequenceDiagram
    autonumber
    participant U as User (Browser)
    participant W as Web BFF
    participant G as Gateway API
    participant R as Redis
    participant M as ML service
    participant D as MongoDB
    U->>W: POST /api/bff/analyze {code, language, title} + Idempotency-Key
    W->>G: POST /api/v1/analyze (Bearer JWT)
    G->>G: auth → denylist → rate limit → quota check → idempotency → Zod (size)
    G->>R: pipeline: prefs, suppressions, quota, model set
    G->>G: normalize → sha256 → cache key
    G->>R: GET cs:cache:an:{hash}:{lang}:{modelSet}
    alt cache miss
        G->>M: POST /v1/analyze (service JWT)
        M->>M: sanitize → detect → parse → segment → rules → features → trees + CodeBERT → calibrate → ensemble → risk → findings
        M-->>G: AnalysisResult (model_set, units, findings)
        G->>R: SET cache (gzip, 7 d) unless shedding
    else ML down / breaker open
        G->>G: fallbackRules → degraded result (not cached)
    end
    G->>G: personalize (policy, min severity, suppressions) → recompute risk
    G->>D: insert scan_units + issues, then scan (status completed)
    G->>R: SET cs:code:{scanId} (24 h); LPUSH recent; DEL dashboard cache; INCR quota
    G-->>W: 200 {scan}
    W-->>U: render risk hero, issues, markers, models tab
```

| Step | Owner | Rule / spec |
|---|---|---|
| Guards (auth, limits, validation) | Gateway | [BACKEND_ARCHITECTURE §5](../backend/BACKEND_ARCHITECTURE.md), [CODE_INPUT_VALIDATION](CODE_INPUT_VALIDATION.md) |
| Memory reads | Gateway | [USER_MEMORY_LIFECYCLE §3](../data/USER_MEMORY_LIFECYCLE.md) |
| Cache | Gateway | [CACHE_STRATEGY §2](../data/CACHE_STRATEGY.md) |
| Inference | ML | [INFERENCE_PIPELINE](../ml/INFERENCE_PIPELINE.md) |
| Degraded mode | Gateway | BR-1.6 |
| Personalization | Gateway | BR-1.7 |
| Persistence | Gateway | BR-2.1, BR-2.5 ([DATABASE_RELATIONSHIPS §4](../data/DATABASE_RELATIONSHIPS.md)) |
| Response | Gateway → Web | [API_RESPONSE_FORMAT](../backend/API_RESPONSE_FORMAT.md) |

### 2.1 Latency budget (p95, uncached, typical snippet)

| Segment | Budget |
|---|---|
| Browser → BFF → Gateway (incl. JWT mint) | 100 ms |
| Gateway guards + Redis reads | 30 ms |
| ML (ingress to response) | ≤ 2,000 ms (typically 0.4–1.5 s) |
| Personalize + persist + Redis writes | 150 ms |
| Response → render | 300 ms |
| **Total** | **≤ 3 s** (NFR-PERF-01); cached ≤ 150 ms at the Gateway (NFR-PERF-02) |

---

## 3. Flow B: Guest

Same as A until personalization, with these differences: no JWT (BFF sends `?guest=true`), guest rate tier (5/day/IP), default policy Balanced, no suppressions, **no** writes to MongoDB, no transient code, no recent list, no quota; the analysis cache may be read and written. Response has `persisted: false` and no scan ID.

---

## 4. Flows C and D: Upload and Repository Scans

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant G as Gateway API
    participant Q as BullMQ (Redis)
    participant K as Worker
    participant S as Source (Redis upload / GitHub)
    participant M as ML
    participant D as MongoDB
    U->>G: POST /uploads (upload token) or POST /jobs (repo)
    G->>D: create scan (status queued)
    G->>Q: enqueue upload-scan / repo-scan
    G-->>U: 202 {job}
    U->>G: stream token → GET /jobs/{id}/events (SSE)
    K->>Q: take job
    K->>S: list + fetch files (filters, caps)
    loop batches (≤ 32 units / 512 KB)
        K->>M: POST /v1/analyze/batch
        M-->>K: per-file results
        K->>D: upsert scan_units, issues; update files[]
        K-->>G: publish progress / partial (pub/sub)
        G-->>U: SSE progress / partial
    end
    K->>D: aggregate → scan completed
    K->>Q: enqueue aggregate-weaknesses (+ embed-units if enabled)
    K-->>U: SSE completed (via Gateway)
```

| Concern | Rule |
|---|---|
| Limits and skips | [CODE_INPUT_VALIDATION §2](CODE_INPUT_VALIDATION.md) |
| Fairness, cancel, retries, timeout | BR-9.4 – BR-9.7 |
| Checkpoints | After each batch; resume skips done batches |
| Deep rules | `engine: "full"` adds Semgrep/Bandit per batch ([STATIC_ANALYSIS_DESIGN §4](STATIC_ANALYSIS_DESIGN.md)) |
| Personalization | Applied by the Worker with the user's preferences at job start; suppressed findings stored with `suppressed: true` |
| Progress | Events ≥ every 5 s ([API_CONTRACTS §5](../architecture/API_CONTRACTS.md)) |

---

## 5. Flow E: Pull Request Review

1. GitHub sends `pull_request` (opened/synchronize/reopened) → Gateway verifies HMAC, dedupes delivery, checks repo link and `prBotEnabled` → enqueue `pr-scan` → `202`.
2. Worker fetches changed files and patches; `/v1/segment` on head versions maps changed lines to units.
3. Worker analyzes only those units (fast rules + models, no deep tier).
4. Filters: severity ≥ owner's `prBot.minSeverity`, not suppressed, not `kind: quality`, model findings only above the owner's policy.
5. Creates/updates the single summary comment (hidden marker) and posts ≤ 25 inline comments on the head commit; stores a scan with `source: "pr"`.

Spec: BR-11, [SYSTEM_DESIGN §5.4](../architecture/SYSTEM_DESIGN.md).

---

## 6. Flows F and G: Re-scan and Policy Re-evaluation

| Flow | Steps |
|---|---|
| F Re-scan | As A/D with `parentScanId`; afterwards `GET /scans/{id}/diff` classifies fixed/new/persisting by fingerprint and marks parent issues `fixed` (BR-4) |
| G Re-evaluate | Client relabels instantly from stored probabilities and thresholds; **Save** calls `POST /scans/{id}/reevaluate`, which re-runs `personalize` on stored `scan_units` + `issues.minPolicy` with `scans.ensembleConfig` (no ML call) and updates counts and risk |

---

## 7. Failure Handling Across the Pipeline

| Failure | Snippet (A/B) | Async (C/D/E) |
|---|---|---|
| Invalid input | 400/413/422 before ML | 4xx at intake; per-file skip reasons later |
| ML unavailable / overloaded | Rules-only result, `degraded: true` | Job retries (3), then `failed` / DLQ |
| ML timeout | `ML_TIMEOUT` (retry button) | Batch retry, then job failure |
| A model fails for some units | `partial: true`, weights re-normalized | Same |
| Redis down | No cache, writes skipped; still analyzes | Jobs paused; uploads/repo scans `DEPENDENCY_UNAVAILABLE` |
| MongoDB down | Signed-in: `DEPENDENCY_UNAVAILABLE`; guest still works | Jobs retry |
| GitHub errors | — | `GITHUB_UNAVAILABLE` / rate-limit delay |

---

## 8. Observability of One Analysis

One `requestId` and trace follow the analysis through BFF, Gateway, ML (and Worker/job events for async flows). The scan stores `timings` and `modelSet`; ML returns per-stage `timings_ms`. Dashboards show p95 per segment of §2.1 ([LOGGING_MONITORING](../architecture/LOGGING_MONITORING.md)).

---

## 9. End-to-End Tests

| Test | Command |
|---|---|
| Snippet flow with real services (compose) | `pnpm e2e -- analyze.spec.ts` |
| Degraded flow (ML stopped) | `pnpm e2e -- degraded.spec.ts` |
| Upload flow with progress and resume | `pnpm e2e -- upload.spec.ts` |
| PR flow with recorded GitHub fixtures | `pnpm --filter gateway test:int -- pr-review` |
| Latency budget | `k6 run infra/k6/L1-snippet.js` |
