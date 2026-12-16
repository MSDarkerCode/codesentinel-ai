# Scalability: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-11 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [ARCHITECTURE](ARCHITECTURE.md) · [LOGGING_MONITORING](LOGGING_MONITORING.md) · NFR-PERF-*, NFR-SCAL-*, NFR-COST-* |

> All capacity numbers here are **planning estimates** to be replaced by load-test results (OQ-08, A-09). They are written down so the tests have something to prove or disprove.

---

## 1. Scaling Stages

| Stage | Users | Peak concurrency | Infra | Database tier | Goal |
|---|---|---|---|---|---|
| **S0 Demo** | Owner + evaluators | ≤ 5 concurrent analyses | 1× Gateway, 1× Worker, 1× ML (2 vCPU / 4 GB) | Free cluster | Fast, reliable demo |
| **S1 Beta** | 10–20 | ≤ 10 | Same as S0; optionally 2nd ML replica | Free cluster | SM-18 to SM-24 |
| **S2 Growth** (NFR-SCAL-04) | ≤ 500 | ≤ 20 sync + 2 repo scans | 2× Gateway, 2× Worker, 2–3× ML | Paid tier (storage > free limit, §5) | Meet NFR-SCAL-01/03/04 |

The design supports S2 **without code changes**: only replica counts, config limits and tiers change.

---

## 2. Scaling Dimensions

| Component | Bottleneck resource | Scales by | Stateless? | Notes |
|---|---|---|---|---|
| Web (Vercel) | Function concurrency | Platform auto-scaling | Yes | Light work: SSR + BFF proxy |
| Gateway API | I/O, JSON (de)serialization | Replicas (horizontal) | Yes | SSE connections pinned per process (fan-out via Redis pub/sub, so any replica works) |
| Worker | Waits on ML; GitHub I/O | Replicas × `concurrency` | Yes | Throughput limited by ML capacity |
| ML | **CPU** (CodeBERT) | Replicas; Gunicorn workers per replica | Yes | The primary bottleneck |
| Redis | Memory; commands/day on free tiers | Bigger plan; split cache vs queue DB | — | `noeviction` for queues |
| MongoDB | Storage; IOPS on shared tiers | Tier upgrade; indexes; retention | — | Writes are modest |

---

## 3. Capacity Model

### 3.1 ML throughput

Let:
- `t_win` = CodeBERT INT8 time per 512-token window on one thread (target ≤ 250 ms p95; **planning average 80 ms**)
- `t_tree` ≈ 1 ms per unit (XGBoost + GBM, vectorized)
- `t_fixed` ≈ 60 ms per request (detect + parse + rules + features + overhead)
- `w` = Gunicorn workers per ML replica (= vCPUs = 2), `r` = replicas
- `u` = units per request, `k` = average windows per unit (≈ 1.2)

Per request time on one worker: `T ≈ t_fixed + u · (k · t_win + t_tree)`

| Input | u | T (estimate) |
|---|---|---|
| Typical snippet (≤ 200 lines) | 10 | 60 + 10 × (1.2 × 80 + 1) ≈ **1.03 s** |
| Small snippet (1 function) | 1 | ≈ 0.16 s |
| Large snippet (2,000 lines) | 80 | ≈ 7.8 s (inside the 15 s timeout; p95 target applies to typical snippets) |

Throughput ≈ `w · r / T_unit` where `T_unit ≈ k · t_win + t_tree ≈ 97 ms` → **≈ 20 units/s per 2-vCPU replica** (≈ 1,200 units/min).

### 3.2 Implications

| Requirement | Estimate | Verdict |
|---|---|---|
| NFR-PERF-01 (snippet p95 ≤ 3 s, warm) | ~1 s compute + Gateway/Web overhead (~0.2–0.4 s) | ✅ with headroom at low load |
| NFR-PERF-06 (≥ 100 files/min, 1 worker) | 1,200 units/min ÷ ~12 units/file ≈ **100 files/min** | ⚠️ At the edge; depends on `t_win`; verify |
| NFR-SCAL-01 (20 concurrent typical snippets, ≤ 2× p95) | 200 units ÷ 20 units/s ≈ 10 s to drain on 1 replica | ❌ on 1 replica → needs **≥ 2–3 replicas** or tree-model pre-filtering (A-09 fallback) |
| Repo scan of 500 files | ~6,000 units ÷ 20/s ≈ **5 min** on 1 replica | Acceptable for async |

### 3.3 Levers to raise ML capacity (in order of cost)

1. **Cache**: identical code skips ML entirely (SM-13).
2. **Batching windows**: one ORT call per request with multiple windows (better CPU use).
3. **Tree-first gating**: run CodeBERT only when tree ensemble probability > 0.15 † or a rule fired (estimated 30–50% fewer CodeBERT calls; must be validated for recall loss).
4. **Shorter windows**: 256-token windows for short functions (dynamic padding).
5. **More replicas** of the ML container (linear for sync load).
6. **Priority lanes**: sync snippet requests use dedicated ML replicas; batch jobs use others, so repo scans never starve interactive users (§4.3).

---

## 4. Component Strategies

### 4.1 Web
- Static landing and docs pages on the CDN.
- Dashboards use Server Components with `no-store` but small payloads (summaries, ≤ 20 items).
- Monaco and chart libraries are code-split (dynamic import), keeping the first load small (NFR-PERF-04).

### 4.2 Gateway API
- Stateless; connection pools: MongoDB `maxPoolSize` 20, undici pool to ML 16, ioredis 3 connections (cmd, pub, sub).
- SSE: each open stream costs one socket and a small amount of memory; budget **≤ 500 concurrent streams per replica** †. Streams close on completion; idle heartbeats every 15 s.
- Responses > 1 KB compressed; issue lists paginated (≤ 100 per page).

### 4.3 Worker and queues
- `concurrency` per worker = 2 (snippet traffic keeps priority on ML).
- **Fairness:** a per-user cap of **1 active repo scan and 2 queued** (FR quota); BullMQ group rate limiting or a simple Redis counter enforces it.
- **Backpressure:** if `queue_depth{waiting}` > 100 †, new job creation returns `RATE_LIMITED` with `details.reason="busy"` (NFR-SCAL-05).
- Batch size 32 units (or 512 KB) balances ML efficiency against progress granularity.
- Priority: `pr-scan` (1) > `upload-scan` (2) > `repo-scan` (3) > maintenance (5).

### 4.4 ML
- Model sessions created once per worker; models are read-only and share nothing between replicas.
- Readiness waits for warm-up so cold replicas never receive traffic.
- Explanations (PyTorch IG) run in a single designated worker or a separate small `ml-explain` deployment, so heavy explains don't block analysis.
- Memory per replica (estimate): 2 workers × ~350 MB + IG model ~600 MB (if co-located) ≈ **1.3 GB** → fits 4 GB with headroom (A-10).

### 4.5 Redis
- Hot keys: model set (`cs:ml:modelset`, 60 s), JWKS (in process, not Redis).
- Memory budget at S1 (estimate): analysis cache 2,000 entries × ~8 KB gzip ≈ 16 MB; explain cache ≈ 5 MB; transient code ≈ 2 MB; queues/progress < 5 MB → **< 30 MB**.
- Free-tier **command budgets** are often the binding limit, not memory. Reduce commands with pipelining, `MGET`, and by not polling Redis in loops (pub/sub instead).
- At S2: separate instances (or DBs) for **cache** (`allkeys-lru`) and **queues/state** (`noeviction`).

### 4.6 MongoDB
- Every user-facing query is index-backed ([DATABASE_SCHEMA §6](DATABASE_SCHEMA.md)); `explain()` checks in CI for the top 10 queries (NFR-DATA-02).
- Aggregations for trends and weaknesses run on small per-user ranges and are cached (5 min) or materialized (`weaknesses`).
- Writes are batched (`insertMany`, `bulkWrite` with `ordered:false`).
- Read preference: primary (simplicity); secondaries could serve history and trends at S2.

---

## 5. Storage Growth and Tiering

| Stage | Scans | Issues | Estimated data + indexes | Fits free cluster? |
|---|---|---|---|---|
| S1 Beta | ~1,200 | ~10,000 | ~15 MB | ✅ |
| S1 + embeddings (R2) | +20,000 corpus + ~12,000 user units | — | +~110 MB | ✅ (verify vector-index limits, A-15) |
| S2 (NFR-SCAL-04) | 50,000 | 1,000,000 | **~1 GB+** | ❌ exceeds typical free storage |

**Options for S2** (decision when the beta shows real growth):
1. Upgrade to a paid tier (within C-BUD-01 only if affordable; likely above the ₹1,000 ceiling, so OQ-01 must be revisited).
2. **Retention policy**: keep full issues for 90 days, then keep only the scan summary and category counts (trends still work).
3. **Leaner issues**: store rule `message`/`remediation` by `ruleId` reference rather than per issue (≈ 40% smaller).

Phase 1's NFR-SCAL-04 therefore stays as an S2 target that **requires** option 1 or 2/3. This is recorded in [ARCHITECTURE §11](ARCHITECTURE.md) and in the requirements' [OPEN_QUESTIONS](../requirements/OPEN_QUESTIONS.md).

---

## 6. Caching Strategy Summary

| Layer | What | Effect |
|---|---|---|
| CDN | Static assets, landing | Offloads Web |
| TanStack Query | Recent server data in the browser | Fewer BFF calls |
| Redis analysis cache | ML results by content hash | Skips the bottleneck |
| Redis explain cache | Attributions | Avoids expensive IG |
| Redis memory snapshots | Prefs, suppression, recent scans | Avoids DB on hot paths |
| Dashboard cache | 5 min summaries | Avoids repeated aggregations |
| In-process | JWKS, model set (60 s) | Avoids network hops |

---

## 7. Cold Starts (Free Tiers)

| Component | Risk | Mitigation |
|---|---|---|
| Container host sleeping | First request takes many seconds (model load ≈ 10–20 s est.) | Pre-warm: landing page fires `GET /api/bff/warmup` → Gateway `/readyz` → ML `/readyz`; UI shows "Waking up the analyzer…" with progress; optional scheduled keep-alive where the host's terms allow |
| Vercel functions | Small (Node functions) | Keep BFF lightweight; no heavy imports in route handlers |
| Model loading | INT8 ONNX loads faster than FP32 | Load from the image's local disk, not the network |

NFR-PERF-01 targets **exclude** the first request after a cold start (models must be warm), and this is stated in the benchmark report.

---

## 8. Load Testing Plan (k6)

Summary only; scenarios L1–L8, environment, schedule and commands are authoritative in [PERFORMANCE_TEST_PLAN](../testing/PERFORMANCE_TEST_PLAN.md).

| Scenario | Shape | Pass criteria |
|---|---|---|
| L1 Snippet steady | 5 VUs, 10 min, typical snippets, 30% repeats | p95 ≤ 3 s uncached, ≤ 150 ms cached, 0% 5xx |
| L2 Snippet spike | Ramp 0 → 20 VUs over 1 min, hold 5 min | p95 ≤ 6 s (≤ 2× target, NFR-SCAL-01); record replicas needed |
| L3 Mixed | 5 VUs snippets + 2 repo scans (500 files) | Snippet p95 ≤ 3.5 s; repo scan ≤ 10 min; no job failures |
| L4 SSE soak | 200 open streams, 30 min | No memory growth > 10%; heartbeats on time |
| L5 Rate limits | 1 user at 2× limit | 429s with correct `Retry-After`; no 5xx |
| L6 Breaker | Kill ML during L1 | Degraded responses within 1 request; recovery after ML returns |

Results are recorded in `reports/load/<date>.md` and feed back into the † values (OQ-08).

---

## 9. Scale-Up Runbook (S1 → S2)

1. Confirm the bottleneck from dashboards (ML CPU, queue depth, Redis memory, Mongo storage).
2. ML: add a replica → check `ml_inference_duration_seconds` and snippet p95.
3. Split ML into **interactive** and **batch** pools (two deployments, separate `ML_URL_INTERACTIVE` / `ML_URL_BATCH`).
4. Worker: add a replica; keep per-user fairness caps.
5. Redis: split cache and queue instances; set `allkeys-lru` on cache.
6. MongoDB: apply the retention policy or upgrade the tier; review index sizes.
7. Re-run L1–L3; update NFR evidence and SUCCESS_METRICS.
