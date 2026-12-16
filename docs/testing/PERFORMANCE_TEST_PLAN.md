# Performance Test Plan: Latency and Load

| Field | Value |
|---|---|
| Document ID | TST-07 |
| Version | 1.0 (Draft) |
| Owner | DA-QA (k6) · DA-ML (inference benchmark) · DA-FE (web vitals) |
| Date | 2026-12-16 |
| Related | [SCALABILITY §3, §8](../architecture/SCALABILITY.md) (capacity model, scenario summary) · [LOGGING_MONITORING §6](../architecture/LOGGING_MONITORING.md) (SLOs) · [MODEL_EVALUATION §8](../ml/MODEL_EVALUATION.md) · NFR-PERF-01 – 09 · NFR-SCAL-01 |

---

## 1. Targets

| ID | Target | Source |
|---|---|---|
| P-1 | Snippet analysis p95 ≤ 3 s uncached, p50 ≤ 1.5 s | NFR-PERF-01 |
| P-2 | Cached analysis ≤ 150 ms p95 at the Gateway | NFR-PERF-02 |
| P-3 | CodeBERT ≤ 250 ms p95 per 512-token window (2 vCPU) | NFR-PERF-03 |
| P-4 | LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1 | NFR-PERF-04, -05 |
| P-5 | Repo/upload throughput ≥ 100 files/min per worker | NFR-PERF-06 |
| P-6 | History first page ≤ 500 ms p95 | AC-F06-1 |
| P-7 | 20 concurrent users at ≤ 2× latency targets | NFR-SCAL-01 |
| P-8 | 1,000 issues list ≥ 50 fps | NFR-PERF-09 |

---

## 2. Load Scenarios (k6, `infra/k6/`)

| ID | Scenario | Shape | Pass criteria |
|---|---|---|---|
| L1 | Snippet steady | 5 VUs, 10 min, typical snippets, 30% repeats | P-1, P-2, 0% 5xx |
| L2 | Snippet spike | 0 → 20 VUs in 1 min, hold 5 min | p95 ≤ 6 s; record replicas needed |
| L3 | Mixed | 5 VUs snippets + 2 repo scans (500 files) | Snippet p95 ≤ 3.5 s; repo scan ≤ 10 min; no job failures |
| L4 | SSE soak | 200 streams, 30 min | Memory growth ≤ 10%; heartbeats ≤ 20 s apart |
| L5 | Rate limits | One user at 2× limit | Correct 429s and headers; no 5xx |
| L6 | Breaker | Kill ML during L1 | Degraded within 1 request; recovery after restart |
| L7 | History read | 10 VUs paging history (seeded 200 scans/user) | P-6 |
| L8 | Cold start | First request after idle (host sleep) | Recorded; informs keep-warm decision (SCALABILITY §7) |

Test data: synthetic snippets per language and size bucket (`infra/k6/data/`), never user code.

## 3. Component Benchmarks

| ID | Benchmark | Tool | Pass |
|---|---|---|---|
| B-1 | ML inference per window, batch 1/4/8 | `apps/ml/bench/bench_inference.py` | P-3 |
| B-2 | Full ML pipeline on 20 typical snippets | Same, `--pipeline` | ≤ 1.5 s p95 |
| B-3 | Feature extraction per unit | pytest-benchmark | ≤ 20 ms p95 |
| B-4 | Personalize 1,000 units | Vitest bench | ≤ 10 ms |
| B-5 | Query plans (Q1–Q17) | explain tests | IXSCAN, ratio ≤ 2 |
| B-6 | Web vitals | Lighthouse CI (mobile + desktop) | P-4, SM-17 |
| B-7 | Issue list scroll | Playwright trace + manual profile | P-8 |

## 4. Environment

| Item | Value |
|---|---|
| Where | Staging with production-like sizes (same host type, real model set) |
| Warm-up | 2 min before measuring (except L8) |
| Load generator | k6 on a separate machine/region close to staging |
| Metrics | k6 summary + server metrics (Prometheus) + traces for slow requests |

## 5. Schedule

| When | Scenarios | Task |
|---|---|---|
| M2 (S5) | L1, B-1, B-2 | T-QA-002 |
| S7 | L1–L6 | T-QA-004 |
| R2 (S9) | L1–L8 | T-REL-002 |
| Beta prep (S10) | Full suite vs targets | T-QA-005 |
| Model-set release | B-1, B-2 | [MODEL_REGRESSION_TESTING](MODEL_REGRESSION_TESTING.md) |

Results: `reports/load/<date>.md` with p50/p95/p99, error rates, resource use and conclusions; they feed limit tuning (OQ-08).

## 6. Commands

| Task | Command |
|---|---|
| Run a scenario | `k6 run -e BASE_URL=https://staging.<domain> -e TOKEN=$TEST_TOKEN infra/k6/L1-snippet.js` |
| With summary export | `k6 run --summary-export reports/load/L1.json infra/k6/L1-snippet.js` |
| Inference benchmark | `cd apps/ml && uv run python bench/bench_inference.py --model-dir ./models --n 1000` |
| Lighthouse CI | `pnpm --filter web lhci autorun` |
