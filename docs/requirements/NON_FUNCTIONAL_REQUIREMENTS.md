# Non-Functional Requirements: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DOC-07 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [FUNCTIONAL_REQUIREMENTS](FUNCTIONAL_REQUIREMENTS.md) · [CONSTRAINTS](CONSTRAINTS.md) · [SUCCESS_METRICS](SUCCESS_METRICS.md) |

---

## 1. Conventions

- Every NFR has a **measurable target** and a **verification method**.
- Targets apply to the **reference deployment**: web on Vercel; gateway, worker and ML service each on a container with **2 vCPU / 2–4 GB RAM** †; managed Redis and MongoDB Atlas in the same region (see [CONSTRAINTS](CONSTRAINTS.md) C-TEC-05, C-BUD-02).
- "Typical snippet" = ≤ 200 lines, ≤ 10 functions.
- † marks targets to be confirmed by load testing (OQ-08).

| Prefix | Category |
|---|---|
| NFR-PERF | Performance |
| NFR-SCAL | Scalability & capacity |
| NFR-AVL | Availability & reliability |
| NFR-SEC | Security |
| NFR-PRIV | Privacy & data protection |
| NFR-USE | Usability |
| NFR-A11Y | Accessibility |
| NFR-CMP | Compatibility |
| NFR-MNT | Maintainability |
| NFR-OBS | Observability |
| NFR-PORT | Portability & deployability |
| NFR-ML | Model quality & ML operations |
| NFR-DATA | Data management |
| NFR-COST | Cost |

---

## 2. Performance (NFR-PERF)

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-PERF-01 | Snippet analysis latency, uncached, models warm | p95 ≤ **3 s**, p50 ≤ 1.5 s for a typical snippet † | k6 load test; server timings |
| NFR-PERF-02 | Snippet analysis latency, cached | p95 ≤ **150 ms** at the gateway | k6; cache-hit metric |
| NFR-PERF-03 | ML inference per unit (ensemble, CPU, quantized CodeBERT) | p95 ≤ 250 ms per 512-token window † | ML benchmark script |
| NFR-PERF-04 | Dashboard load | LCP ≤ 2.5 s; TTFB ≤ 500 ms on a 4G-class connection | Lighthouse CI; Web Vitals |
| NFR-PERF-05 | Interaction responsiveness | INP ≤ 200 ms for filter, tab and selection changes | Web Vitals |
| NFR-PERF-06 | Repo scan throughput | ≥ **100 files/min** for average-size files with 1 worker † | Benchmark on a fixed test repo |
| NFR-PERF-07 | Live progress freshness | Progress events reach the browser ≤ 2 s after the worker emits them | E2E timing test |
| NFR-PERF-08 | Explanation latency | SHAP ≤ 1 s; Integrated Gradients ≤ 5 s per unit; cached ≤ 300 ms † | ML benchmark |
| NFR-PERF-09 | Issue list rendering | Smooth scrolling (≥ 50 fps) with 1,000 issues | Manual + performance profile |
| NFR-PERF-10 | PR bot turnaround | Summary comment ≤ 2 min after webhook for PRs ≤ 50 changed units | E2E against a test repo |

---

## 3. Scalability & Capacity (NFR-SCAL)

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-SCAL-01 | Concurrent snippet analyses | ≥ **20** concurrent without breaching NFR-PERF-01 by more than 2× † | k6 |
| NFR-SCAL-02 | Stateless services | Gateway, worker and ML keep no local state between requests; any replica can serve any request | Design review; run 2 replicas in test |
| NFR-SCAL-03 | Horizontal scaling | Adding a worker replica increases repo-scan throughput by ≥ 70% of linear | Benchmark with 1 vs 2 workers |
| NFR-SCAL-04 | Data volume (R1–R2) | Supports 500 users, 50,000 scans and 1,000,000 issues without query p95 exceeding 300 ms | Seeded data + query benchmark; index review |
| NFR-SCAL-05 | Queue backpressure | Queue depth over a threshold slows job intake with a clear "busy" message instead of failing | Load test |

---

## 4. Availability & Reliability (NFR-AVL)

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-AVL-01 | Availability of the public demo | ≥ **99%** monthly (best effort on free tiers) | External uptime monitor |
| NFR-AVL-02 | Graceful degradation | If ML is down, rule findings are still returned (FR-ANL-12) | Chaos test: stop ML container |
| NFR-AVL-03 | Circuit breaker | Opens after 5 consecutive ML failures or 50% failures in 30 s; half-opens after 30 s | Integration test |
| NFR-AVL-04 | Job durability | No accepted job is lost if a worker restarts; jobs resume or retry | Kill worker mid-job in test |
| NFR-AVL-05 | Retries | Idempotent ML calls retried up to 3 times with exponential backoff and jitter | Unit test |
| NFR-AVL-06 | Timeouts | Every outbound call has a timeout (ML sync 15 s, batch 60 s, GitHub 10 s, DB 5 s) | Code review; tests |
| NFR-AVL-07 | Health checks | `/readyz` fails if models aren't loaded or a required dependency is unreachable | Integration test |
| NFR-AVL-08 | Backups | Daily MongoDB backups or snapshots where the tier allows; otherwise weekly `mongodump` export | Restore drill once before launch |
| NFR-AVL-09 | Recovery objectives | RPO ≤ 24 h, RTO ≤ 4 h for the demo deployment | Restore drill |

---

## 5. Security (NFR-SEC)

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-SEC-01 | Transport security | HTTPS everywhere; HSTS; TLS to MongoDB and Redis | SSL Labs grade ≥ A; config review |
| NFR-SEC-02 | Authentication | OAuth 2.0 Authorization Code + PKCE, `state` and `nonce` validated; ID token signature and claims verified | Security tests |
| NFR-SEC-03 | Service-to-service auth | Gateway → ML calls carry a short-lived signed token with `aud=ml`; ML is not reachable from the internet | Network test; unit test |
| NFR-SEC-04 | Authorization | Every data query is scoped to the requesting user; cross-user access returns 404 | Automated tests for each resource |
| NFR-SEC-05 | Input validation | All request bodies and queries are schema-validated; unknown fields rejected | Tests; code review |
| NFR-SEC-06 | No code execution | User code is never executed, compiled or imported | Code review; architecture review |
| NFR-SEC-07 | Upload safety | ZIP checks per FR-ANL-07; uploads processed in memory or temp dirs that are deleted after the job | Tests with malicious archives |
| NFR-SEC-08 | Secrets | No secrets in the repo or images; secret scanning in CI | Gitleaks / GitHub secret scanning |
| NFR-SEC-09 | Security headers | CSP, X-Content-Type-Options, frame-ancestors / X-Frame-Options, Referrer-Policy | Header scan |
| NFR-SEC-10 | Dependencies | No known high/critical vulnerabilities at release | `npm audit`, `pip-audit`, Trivy in CI |
| NFR-SEC-11 | Abuse prevention | Rate limits and quotas (FR-SYS-04); guest limits (FR-GST-01) | Load test |
| NFR-SEC-12 | Webhook integrity | Signature checked with constant-time comparison; replayed deliveries ignored | Tests |
| NFR-SEC-13 | Baseline scan | OWASP ZAP baseline scan shows no high-risk alerts | ZAP in CI before release |

---

## 6. Privacy & Data Protection (NFR-PRIV)

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-PRIV-01 | Data minimization | Only `openid email profile` collected; source code stored only with opt-in (default off) | Config + schema review |
| NFR-PRIV-02 | User deletion | Account deletion (FR-AUTH-06) completes within 24 h, including caches | Test |
| NFR-PRIV-03 | Logs | Logs never contain source code, tokens or full emails; user IDs are hashed in logs | Log review; tests |
| NFR-PRIV-04 | Isolation | Semantic search and all queries never return another user's code (FR-SRCH-02) | Tests |
| NFR-PRIV-05 | Transparency | A privacy page explains what is stored, for how long, and how to delete it | Content review |
| NFR-PRIV-06 | Third-party LLM (R3) | If FR-OPT-01 is enabled, the user is told before code is sent to an external provider | UI review |

---

## 7. Usability (NFR-USE)

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-USE-01 | Time to first result | A new guest gets a first result within **60 s** of landing on the site | Moderated test with 5 users |
| NFR-USE-02 | Learnability | 4 of 5 test users can find why a finding was flagged without help | Usability test |
| NFR-USE-03 | Plain-language errors | Every error message says what happened and what to do next | Content review |
| NFR-USE-04 | Feedback on actions | Every action > 300 ms shows a loading state; every mutation shows success or failure | UI review |
| NFR-USE-05 | Empty states | Every list, chart and view has an empty state with a next step | UI review |
| NFR-USE-06 | Responsive layout | Usable from 360 px to 2560 px width; dashboard collapses to tabs below 768 px | Manual test on 3 widths |

---

## 8. Accessibility (NFR-A11Y)

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-A11Y-01 | Standard | WCAG 2.1 **AA** for all pages | axe-core in CI + manual review |
| NFR-A11Y-02 | Keyboard | All features usable by keyboard, with visible focus | Manual keyboard pass |
| NFR-A11Y-03 | Colour | Severity and risk never conveyed by colour alone (icon/text too); contrast ≥ 4.5:1 for text | Contrast check |
| NFR-A11Y-04 | Screen readers | Charts have text summaries or data tables; live progress uses ARIA live regions | Screen reader spot check |
| NFR-A11Y-05 | Lighthouse | Accessibility score ≥ 90 on landing, dashboard and analyze pages | Lighthouse CI |

---

## 9. Compatibility (NFR-CMP)

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-CMP-01 | Browsers | Latest 2 versions of Chrome, Edge, Firefox and Safari | Playwright on 3 engines |
| NFR-CMP-02 | SARIF | Output loads in GitHub code scanning and validates against SARIF 2.1.0 | Schema validation + upload test |
| NFR-CMP-03 | API stability | No breaking changes within `/api/v1`; breaking changes require `/api/v2` | Contract tests |

---

## 10. Maintainability (NFR-MNT)

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-MNT-01 | Type safety | TypeScript `strict` in web and gateway; mypy on ML service core modules | CI |
| NFR-MNT-02 | Test coverage | Lines ≥ 80% gateway and ML; ≥ 70% web | Coverage reports in CI |
| NFR-MNT-03 | Linting & formatting | ESLint + Prettier; Ruff for Python; CI fails on violations | CI |
| NFR-MNT-04 | Shared contracts | API schemas defined once (OpenAPI) and used to generate client types | Contract test in CI |
| NFR-MNT-05 | Documentation | README per service, ADRs for key decisions, OpenAPI docs | Review |
| NFR-MNT-06 | Modularity | Adding a fourth model requires changes only in the ML service and the ensemble config | Design review |
| NFR-MNT-07 | Configuration | All limits marked † are environment-configurable without code changes | Code review |

---

## 11. Observability (NFR-OBS)

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-OBS-01 | Structured logs | JSON logs with timestamp, level, service, request ID, trace ID | Log sample review |
| NFR-OBS-02 | Distributed tracing | One trace covers web → gateway → ML for an analysis | Trace screenshot in docs |
| NFR-OBS-03 | Metrics | Request rate, error rate, latency histograms per route; model latency; cache hit rate; queue depth; job failures | Prometheus / dashboard |
| NFR-OBS-04 | Alerting | Alerts for: service down > 5 min, error rate > 5% for 10 min, DLQ > 10 jobs | Alert test |
| NFR-OBS-05 | Model monitoring | Daily distribution of predicted probabilities and false-positive feedback rate | Admin model view (FR-ADM-04) |

---

## 12. Portability & Deployability (NFR-PORT)

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-PORT-01 | Local setup | `docker compose up` brings all services healthy within 3 minutes on a laptop with 8 GB RAM | Fresh-clone test |
| NFR-PORT-02 | Containers | Each service has its own image, runs as non-root, has a health check | Dockerfile review |
| NFR-PORT-03 | CI/CD | Every push runs lint, type checks and tests; `main` deploys automatically after passing | GitHub Actions |
| NFR-PORT-04 | Environment parity | Same images for local and production; config via environment variables | Review |
| NFR-PORT-05 | Image size | ML image ≤ 2.5 GB; gateway and web ≤ 300 MB † | CI check |

---

## 13. Model Quality & ML Operations (NFR-ML)

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-ML-01 | Evaluation protocol | All models evaluated on the same held-out test split never used for tuning; duplicates removed before splitting | Protocol doc + script |
| NFR-ML-02 | Ensemble quality | Ensemble F1 ≥ best single-model F1 on the test split | Benchmark report |
| NFR-ML-03 | Calibration | Ensemble ECE ≤ 0.10 on the test split † | Reliability diagram |
| NFR-ML-04 | Quantization loss | INT8 CodeBERT F1 within 2 points of FP32 † | Benchmark report |
| NFR-ML-05 | Reproducibility | Each model version traceable to data version, code commit, hyperparameters and seed | MLflow records |
| NFR-ML-06 | Regression gate | Deploy blocked if F1 on the frozen test split falls by > 2 points or known-bad samples are missed | CI model tests |
| NFR-ML-07 | Model cards | Every deployed model has a card covering data, metrics, limits and intended use | Review |
| NFR-ML-08 | Honest limits | UI states supported languages and that ML findings are probabilistic | UI review |

---

## 14. Data Management (NFR-DATA)

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-DATA-01 | Retention | Scans kept until the user deletes them; Redis keys expire per TTL table in the design doc | Config review |
| NFR-DATA-02 | Indexing | All list and filter queries use indexes (no collection scans for user queries) | `explain()` review |
| NFR-DATA-03 | Consistency | Scan and its issues are written so that a failed write never leaves a "completed" scan without issues | Integration test |
| NFR-DATA-04 | Cache correctness | Cache keys include model-set version and policy; stale model results are never served | Unit test |

---

## 15a. AI Quality & Safety (NFR-AI)

Added in Phase 3; details in [EVALUATION](../ai/EVALUATION.md) and [GUARDRAILS](../ai/GUARDRAILS.md).

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-AI-01 | Explanation latency (streamed) | Time to first token ≤ 2 s p95; complete ≤ 6 s p95 † | AI traces |
| NFR-AI-02 | Fix suggestion latency (agent loop incl. verification) | ≤ 45 s p95 † | AI traces |
| NFR-AI-03 | AI spend | ≤ USD 8 per month at beta load; per-request cost caps enforced | Cost dashboard |
| NFR-AI-04 | Faithfulness and citations | Faithfulness ≥ 0.90; citation precision ≥ 0.90 on the evaluation set † | EVALUATION suite |
| NFR-AI-05 | Verified fixes | 100% of displayed fixes passed automated verification | Verification logs |
| NFR-AI-06 | Prompt-injection resistance | ≥ 95% of adversarial cases handled safely | EV-INJ suite |
| NFR-AI-07 | Retrieval quality | Recall@5 ≥ 0.80, nDCG@10 ≥ 0.70 on EV-RAG † | EVALUATION suite |
| NFR-AI-08 | Consent and content logging | 0 requests with user code to a non-consented provider; 0 prompts or completions with user code in logs | Audit + log tests |
| NFR-AI-09 | Fallback coverage | 100% of explanation requests receive an AI or deterministic answer | AI metrics |

---

## 15. Cost (NFR-COST)

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-COST-01 | Running cost | Demo runs within the budget in [CONSTRAINTS](CONSTRAINTS.md) C-BUD-01 | Monthly bill review |
| NFR-COST-02 | No GPU in production | Production inference runs on CPU only | Deployment review |
| NFR-COST-03 | Cost guards | Quotas and rate limits prevent a single user from consuming more than 20% of daily capacity | Load test |
