# Testing Strategy: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DEL-13 |
| Version | 1.0 (Draft) |
| Owner | DA-QA (strategy and suites) · each agent (tests for own code) · Manav Sharma (accepts) |
| Date | 2026-12-16 |
| Related | [ACCEPTANCE_CRITERIA](../requirements/ACCEPTANCE_CRITERIA.md) · [API_CONTRACTS §9](../architecture/API_CONTRACTS.md) · [MODEL_EVALUATION](../ml/MODEL_EVALUATION.md) · [ai/EVALUATION](../ai/EVALUATION.md) · [SCALABILITY §7](../architecture/SCALABILITY.md) · [ERROR_HANDLING §8](../architecture/ERROR_HANDLING.md) · [SYSTEM_DESIGN §12](../architecture/SYSTEM_DESIGN.md) |
| Tasks | T-QA-001 – T-QA-005, plus tests inside every task's Definition of Done |
| Detailed plans | [UNIT](../testing/UNIT_TEST_PLAN.md) · [INTEGRATION](../testing/INTEGRATION_TEST_PLAN.md) · [E2E](../testing/E2E_TEST_PLAN.md) · [API](../testing/API_TEST_PLAN.md) · [AUTH](../testing/AUTH_TESTING.md) · [SECURITY](../testing/SECURITY_TEST_PLAN.md) · [PERFORMANCE](../testing/PERFORMANCE_TEST_PLAN.md) · [ML](../testing/ML_TESTING.md) · [MODEL_REGRESSION](../testing/MODEL_REGRESSION_TESTING.md) |

---

## 1. Goals

| ID | Goal |
|---|---|
| TG-1 | Every acceptance criterion (AC-*) is verified by an automated test or a recorded manual check |
| TG-2 | Agents get fast, trustworthy feedback: PR checks finish in ≤ 15 min |
| TG-3 | Contract breaks between services are caught before merge |
| TG-4 | Quality claims (latency, model metrics, AI quality) come from repeatable measurements |
| TG-5 | Security and privacy properties (authz, no code in logs, consent) are tested, not assumed |

---

## 2. Principles

| ID | Principle |
|---|---|
| TP-1 | **Tests ship with the code** in the same PR; a task is not done without them ([TASK_TEMPLATE §4](TASK_TEMPLATE.md)) |
| TP-2 | **Test behaviour through public seams**: HTTP routes, service interfaces, React components as users see them, not private functions |
| TP-3 | **Real dependencies where cheap**: MongoDB and Redis via Testcontainers, not mocks, for integration tests |
| TP-4 | **Fakes at service boundaries**: `MlClient` fake in Gateway tests, MSW in Web tests, tiny fixture models in ML tests ([SYSTEM_DESIGN §12](../architecture/SYSTEM_DESIGN.md)) |
| TP-5 | **Deterministic**: injected clock and seeds; no network in unit/integration tests; no sleeps (wait for conditions) |
| TP-6 | **Synthetic data only**: fixtures are written for the project; no real user code, no redistributed dataset files, no secrets |
| TP-7 | **Tag tests with what they prove**: `@AC-F02-3`, `@FR-ANL-05`, `@NFR-SEC-04` for traceability |
| TP-8 | **Never delete a failing test to go green**: fix it or quarantine it with an issue and owner (§10) |

---

## 3. Test Levels

```mermaid
flowchart TB
    subgraph Fast[Every PR]
      U[Unit] --> C[Component]
      C --> I[Integration<br/>Testcontainers]
      I --> K[Contract]
    end
    subgraph Merge[main / nightly]
      E[E2E<br/>Playwright on compose]
      A[Accessibility + Lighthouse]
      S[Security scans]
    end
    subgraph Release[Milestones]
      L[Load k6 L1–L6]
      R[Resilience / chaos]
      M[Model gate]
      AI[AI evals EV-*]
      X[Manual exploratory + a11y]
    end
    Fast --> Merge --> Release
```

| Level | Scope | Tools | Owner | Runs |
|---|---|---|---|---|
| **Unit** | Pure functions, utilities, key builders, risk formula, feature extractors, normalizers | Vitest 5 (TS), pytest 9 (Python) | Code author | Every PR |
| **Component** | React components with user-level queries; FastAPI routes with fixture models | Vitest + Testing Library; pytest + httpx `AsyncClient` | DA-FE, DA-ML | Every PR |
| **Integration** | Gateway routes with real MongoDB/Redis; Worker processors with BullMQ; Better Auth JWT flow with test JWKS | Vitest + Supertest 7 + Testcontainers 12 (`mongo:8`, `redis:8`) | DA-BE | Every PR |
| **Contract** | gateway.yaml / ml.yaml / job & event schemas ([API_CONTRACTS §9](../architecture/API_CONTRACTS.md)) | OpenAPI response validation, FastAPI OpenAPI diff, JSON Schema, breaking-change diff | DA-BE, DA-ML | Every PR |
| **End-to-end** | Real services via `docker compose`, seeded session, fixture models | Playwright 1.66 (Chromium on PR-to-main; + Firefox, WebKit nightly) | DA-QA | Merge to main + nightly |
| **Accessibility** | axe on key pages and states; Lighthouse CI | `@axe-core/playwright`, Lighthouse CI | DA-QA | Nightly + release |
| **Load / performance** | Scenarios L1–L6 ([SCALABILITY §7](../architecture/SCALABILITY.md)); ML inference benchmark | k6 (tool only), `bench_inference.py` | DA-QA, DA-ML | Milestones (M2, M3, M5, M6) |
| **Resilience** | ML down, Worker killed mid-job, Redis restart, Mongo down, GitHub 5xx (mocked) | Compose + scripts | DA-QA | R1, R2, beta |
| **Security** | Authz matrix, ZIP fixtures, webhook signatures, headers, ZAP baseline, dependency/image/secret scans | Vitest, ZAP, Trivy, Gitleaks, `pnpm audit`, pip-audit, Bandit/Semgrep on own code | DA-SEC | PR (scans) + release |
| **Model evaluation** | Benchmarks, gates ([MODEL_EVALUATION](../ml/MODEL_EVALUATION.md)) | MLflow, `gate.py` | DA-ML | Model-set release |
| **AI evaluation** | EV-EXPLAIN, EV-RAG, EV-INJ, EV-SECRETS, EV-POLICY, EV-FIX, EV-SUMMARY, EV-TRIAGE, EV-CHAT, EV-SIM ([ai/EVALUATION](../ai/EVALUATION.md)) | Eval harness, LLM judge | DA-AI | Prompt/model changes + weekly |
| **Manual** | Keyboard pass, screen-reader spot check, exploratory sessions, usability (SM-20, SM-23) | Checklists | DA-QA + owner | Release |

### 3.1 Target mix

| Service | Unit + component | Integration + contract | E2E (shared) |
|---|---|---|---|
| Web | ~70% | ~15% (MSW contract) | ~15% |
| Gateway | ~50% | ~45% | ~5% |
| ML | ~70% | ~25% (API + contract) | ~5% |

---

## 4. What Each Service Must Test

### 4.1 Web (Next.js)

| Area | Tests |
|---|---|
| BFF | Allow-list (no open proxy), token minting per request, guest restrictions, request-ID/traceparent forwarding |
| Auth UI | Protected routes redirect; sign-out clears state |
| Results / model views | Marker placement from fixtures; virtualization with 1,000 issues; policy switch without network calls (AC-F05-3) |
| URL state | Filters round-trip through the URL |
| SSE client | Reconnect with `Last-Event-ID`; fallback to polling after two failures |
| A11y | Components have roles/names; focus management in drawers and palette |

### 4.2 Gateway API and Worker

| Area | Tests |
|---|---|
| Auth | JWT verification negatives (AC-F01-3), denylist, stream/upload token single use |
| Authz | **Authz matrix**: for every resource route, user B gets 404 on user A's resource (AC-G-2) |
| Orchestrator | Cache hit/miss, model-set change invalidates cache, degraded path, idempotency (four outcomes), personalization property tests |
| Rate limits / quotas | Lua limiter edges with fake clock; quota reset at UTC midnight |
| Worker | Batch planner, checkpoint/resume, cancellation ≤ 5 s, DLQ after 3 attempts, no duplicate issues on retry |
| Webhooks | HMAC valid/invalid, redelivery dedup, fast ack |
| Exports | SARIF validates against the 2.1.0 schema; JSON matches export schema |
| Errors | Every catalogue code maps to the right status and `retryable` ([ERROR_HANDLING §8](../architecture/ERROR_HANDLING.md)) |
| Redis | Behaviour in [REDIS_DESIGN §12](../architecture/REDIS_DESIGN.md) |
| AI module | Consent gate blocks outbound calls; budget cap; deterministic fallback; output guardrail checks O-1 – O-12 with a FakeProvider |

### 4.3 ML service

| Area | Tests |
|---|---|
| Pipeline | Language detection on DS-5; segmentation golden tests incl. macros; normalization stability |
| Rules | Positive/negative fixture per rule (DS-6) |
| Features | Determinism; one test per feature group with hand-computed values |
| Inference | Fixture models produce expected shapes; ensemble re-normalization when a model fails; thresholds from manifest |
| Risk / fingerprints | Formula unit tests; fingerprints stable under rename/move (AC-F03-9) |
| API | Service JWT required; size limits; error envelope; `/readyz` false until models loaded; manifest hash mismatch blocks readiness |
| Explain | SHAP additivity (AC-F13-1); IG runs on fixture model within time budget |

---

## 5. Test Data and Fixtures

| Kind | Location | Rule |
|---|---|---|
| Code snippets (all languages) | `apps/ml/tests/fixtures/`, `e2e/fixtures/` | Hand-written; short; licence-clean |
| Golden ML outputs | `apps/ml/tests/golden/` | Regenerated only with a PR that explains why they changed |
| Fixture models | `apps/ml/tests/models/` | Tiny XGBoost/GB models and a 2-layer ONNX model with the real interfaces; < 5 MB total |
| Recorded ML responses | `apps/gateway/test/fixtures/ml/` | Produced by the ML provider contract test, never hand-edited |
| Seed data | `infra/seed/` | Users (test Google subjects), scans, issues for E2E and load tests |
| GitHub payloads | `apps/gateway/test/fixtures/github/` | Recorded, with secrets removed; signed with a test secret |
| Malicious archives | `apps/gateway/test/fixtures/zip/` | Generated by a script (zip-slip, symlink, nested, ratio bomb) |
| AI eval sets | `evals/` ([ai/EVALUATION](../ai/EVALUATION.md)) | Versioned; synthetic code only |

Authentication in E2E: Playwright logs in through a **test-only Google stub** enabled by `AUTH_TEST_MODE=1`, available only in local/CI environments (the flag fails startup if `NODE_ENV=production`).

---

## 6. Environments for Testing

| Environment | Used for | Data |
|---|---|---|
| Local | Unit, integration, E2E during development | Seeds |
| CI (GitHub Actions) | All PR and nightly suites | Testcontainers + compose; fixture models |
| Staging | Load, resilience, Lighthouse, ZAP baseline, release acceptance | Seeded synthetic users; real model set |
| Production | Smoke tests after deploy (health, one guest analysis, one signed-in analysis with a synthetic account) | Synthetic account only |

---

## 7. CI Pipeline and Required Checks

Workflows, job names, required checks and time budgets are authoritative in [CI_CD_PIPELINE §2](../operations/CI_CD_PIPELINE.md). Nightly: full E2E cross-browser, axe, Lighthouse CI, ZAP baseline on staging. Release: load L1–L8, resilience drills, model gate (if the model set changed), AI evals (if AI changed), manual checklist ([DEPLOYMENT §4](../operations/DEPLOYMENT.md)).

Stages run in parallel where independent so PR feedback stays within TG-2. Coverage gates: Gateway and ML ≥ 80% lines, Web ≥ 70% (NFR-MNT-02); new code in a PR must not lower coverage of the touched package.

---

## 8. Requirement Traceability

- Tests carry tags in their names or metadata: `it("rejects reused stream token @AC-F12-3 @FR-ANL-09", …)`, `@pytest.mark.req("FR-ML-04")`.
- `pnpm test:trace` collects results from Vitest, pytest and Playwright JSON reporters and builds `reports/traceability.md`: requirement → criteria → tests → last result.
- Release gates R1-2 and R2-1 ([ACCEPTANCE_CRITERIA §4](../requirements/ACCEPTANCE_CRITERIA.md)) are checked from this report.
- A requirement with no linked test is listed as a gap; gaps for Must requirements block release.

---

## 9. Non-Functional Testing Detail

| Area | Method | Pass criteria |
|---|---|---|
| Latency / throughput | k6 L1–L3 against staging with real models; server timings | NFR-PERF-01, -02, -06 |
| Concurrency | k6 L2 spike | NFR-SCAL-01 |
| SSE soak | k6 L4 (200 streams, 30 min) | No memory growth > 10% |
| Rate limits | k6 L5 | Correct 429s, no 5xx |
| Degradation | k6 L6 + resilience scripts | Degraded responses within 1 request; recovery |
| Web performance | Lighthouse CI (3 runs, median) | SM-17 |
| Accessibility | axe (0 serious/critical), keyboard pass, screen-reader spot check (NVDA or VoiceOver) | NFR-A11Y-01 – 05 |
| Security | ZAP baseline, header scan, authz matrix, ZIP fixtures, secret scans | SM-16: 0 high/critical |
| Privacy | Log-capture tests: run main flows with a marker string in code; assert it never appears in logs/traces/events | AC-G-4, NFR-AI-08 |
| Portability | Fresh-clone `docker compose up` in CI | NFR-PORT-01 |

---

## 10. Flaky Tests and Defects

| Rule | Detail |
|---|---|
| Detection | A test that fails then passes on re-run in the same commit is flaky; CI retries E2E once and records it |
| Quarantine | Move to the `@quarantine` group within 1 day, open an issue with owner and due date (≤ 1 sprint); quarantined tests still run nightly |
| Limit | > 5 quarantined tests ⇒ DA-LEAD schedules a fix task before new features |
| Defect severity | S1–S4 per [ACCEPTANCE_CRITERIA §5](../requirements/ACCEPTANCE_CRITERIA.md); every S1/S2 gets a regression test |

---

## 11. Test Plan by Milestone

| Milestone | Test focus | Task |
|---|---|---|
| M0 (S1) | CI skeleton, lint/type/unit stages, compose health check, security scans | T-INF-003, T-INF-004, T-SEC-001 |
| S3 | Test infrastructure for all levels; first integration tests | T-QA-001 |
| M2 (S5) | Contract tests Gateway↔ML; E2E snippet flow; first load run L1 | T-QA-002 |
| M3 R1 (S6) | Accessibility + Lighthouse; R1 acceptance checklist; ZAP baseline | T-QA-003 |
| S7 | Load L1–L6 initial, resilience tests | T-QA-004 |
| M4–M5 | AI evals before enabling F-18; authz matrix extended to AI routes | T-AI-* |
| M6 Beta / M7 | Full regression, cross-browser, final load vs NFR targets | T-QA-005 |

---

## 12. Directory Layout

```
apps/web/test/            # Vitest unit/component + MSW handlers (generated)
apps/gateway/test/        # unit, integration (Testcontainers), contract, fixtures
apps/ml/tests/            # pytest: unit, api, contract, golden, fixtures, models
e2e/                      # Playwright specs, fixtures, global setup (seeds, auth stub)
infra/k6/                 # load scenarios L1–L6
evals/                    # AI evaluation sets and harness
ml-research/eval/         # benchmark + model gate scripts
reports/                  # generated: coverage, traceability, load, benchmark, gate
```
