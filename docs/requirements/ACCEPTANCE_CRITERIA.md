# Acceptance Criteria: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | REQ-14 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma (accepts) · DA-QA (verifies) |
| Date | 2026-12-16 |
| Related | [PRD](PRD.md) · [USER_STORIES](USER_STORIES.md) · [FUNCTIONAL_REQUIREMENTS](FUNCTIONAL_REQUIREMENTS.md) · [NON_FUNCTIONAL_REQUIREMENTS](NON_FUNCTIONAL_REQUIREMENTS.md) · [TESTING_STRATEGY](../delivery/TESTING_STRATEGY.md) · [TASK_TEMPLATE §4](../delivery/TASK_TEMPLATE.md) |

---

## 1. How Acceptance Works

Acceptance happens at four levels. Each level builds on the one below.

| Level | Unit | Criteria live in | Who verifies | Who accepts |
|---|---|---|---|---|
| **Task** | One PR | Task card + Definition of Done ([TASK_TEMPLATE §4](../delivery/TASK_TEMPLATE.md)) | CI + DA-LEAD | Owner (or DA-LEAD for S-size) |
| **Story** | US-nnn | Given/When/Then in [USER_STORIES](USER_STORIES.md) | DA-QA | Owner |
| **Feature** | F-nn ([PRD §5](PRD.md)) | **This document §3**: story criteria + feature-level criteria + NFR gates | DA-QA | Owner |
| **Release** | R1 / R2 / Beta / R3 | **This document §4** | DA-QA + DA-LEAD | Owner go/no-go (T-HUM-010 etc.) |

A **feature is accepted** when:

1. Every linked story's acceptance criteria pass (automated test or recorded manual check).
2. Every feature-level criterion (AC-Fnn-x) in §3 passes, with evidence attached.
3. Its NFR gates pass in **staging** with production-like settings.
4. No open defect of severity S1/S2 (§5) is linked to it.
5. User-facing docs and the CHANGELOG are updated.

Criteria marked † use thresholds that are environment-configurable (NFR-MNT-07); the value shown is the default under test.

### 1.1 Evidence types

| Code | Evidence | Example |
|---|---|---|
| **AT** | Automated test, tagged with the criterion ID (`@AC-F02-3`) | Vitest, pytest, Playwright |
| **LT** | Load/performance test report | k6 summary in `reports/load/` |
| **MR** | Model/AI evaluation report | `reports/benchmark-*.md`, EV-* run |
| **SC** | Security check output | ZAP baseline, authz matrix test, Gitleaks |
| **MC** | Manual check, recorded (screenshot or short clip + checklist) | Keyboard pass, demo walkthrough |

---

## 2. Global Criteria (apply to every feature)

| ID | Criterion | Evidence |
|---|---|---|
| AC-G-1 | Every API error uses the standard envelope with a catalogued `code`, `requestId` and correct HTTP status ([ERROR_HANDLING §3](../architecture/ERROR_HANDLING.md)) | AT |
| AC-G-2 | Every data endpoint returns `404 NOT_FOUND` for resources owned by another user (NFR-SEC-04) | AT (authz matrix) |
| AC-G-3 | Every request body and query is schema-validated; unknown fields rejected (NFR-SEC-05) | AT |
| AC-G-4 | No user code, tokens or secrets appear in logs, traces or analytics events | AT (log-capture test) + review |
| AC-G-5 | New UI passes axe with zero serious/critical issues, is keyboard-operable with visible focus, and never conveys severity by colour alone (NFR-A11Y-01 – 03) | AT + MC |
| AC-G-6 | Loading, empty and error states exist for every new view | MC |
| AC-G-7 | Light and dark themes both render correctly | MC |
| AC-G-8 | API changes are reflected in `packages/contracts` and pass contract tests ([API_CONTRACTS §7](../architecture/API_CONTRACTS.md)) | AT |
| AC-G-9 | Lines coverage does not drop below 80% (Gateway, ML) / 70% (Web) (NFR-MNT-02) | CI |

---

## 3. Feature Acceptance Criteria

Format for feature-level criteria: **Given** context, **when** action, **then** observable outcome. Story-level criteria are not repeated here; they are referenced.

### F-01 Google sign-in, sessions, account deletion · R1 (deletion R2)

Stories: US-001, US-002, US-003 · FR-AUTH-01 – FR-AUTH-07

| ID | Criterion | Evidence |
|---|---|---|
| AC-F01-1 | **Given** a new visitor, **when** they complete Google sign-in, **then** a user record exists, they land on the dashboard and the session cookie is `HttpOnly`, `Secure`, `SameSite=Lax` | AT (Playwright with seeded IdP stub) |
| AC-F01-2 | **Given** a tampered `state` or a mismatched PKCE verifier, **when** the callback is called, **then** sign-in fails and no session is created (NFR-SEC-02) | SC |
| AC-F01-3 | **Given** a Gateway JWT that is expired, has the wrong `aud`/`iss` or a bad signature, **then** the Gateway returns 401 with the right code | AT |
| AC-F01-4 | **Given** an admin disables a user, **when** that user makes the next API call, **then** they get `403 ACCOUNT_DISABLED` within one request | AT |
| AC-F01-5 | **Given** a session idle for 7 days †, **then** the next request redirects to sign-in | AT (clock-injected) |
| AC-F01-6 (R2) | **Given** a user deletes their account, **when** the purge job completes, **then** no document or Redis key with their user ID remains (purge order in [DATABASE_SCHEMA §8](../architecture/DATABASE_SCHEMA.md)) and an audit entry exists | AT |

### F-02 Snippet analysis · R1

Stories: US-004, US-005, US-006, US-011, US-012 · FR-ANL-01 – 05, 11, 12

| ID | Criterion | Evidence |
|---|---|---|
| AC-F02-1 | **Given** a typical snippet (≤ 200 lines, models warm), **then** analysis completes with p95 ≤ 3 s and p50 ≤ 1.5 s under 20 concurrent users (NFR-PERF-01, NFR-SCAL-01) | LT |
| AC-F02-2 | **Given** the same code with only whitespace changes, **when** analyzed again, **then** the response is marked `cached: true` and returns in ≤ 150 ms p95 at the Gateway (NFR-PERF-02) | AT + LT |
| AC-F02-3 | **Given** code in C, C++, Python or JavaScript without a language hint, **then** the detected language matches the golden label for ≥ 95% of the golden detection set | AT (golden set) |
| AC-F02-4 | **Given** a snippet over 2,000 lines or 200 KB †, **then** the user sees `PAYLOAD_TOO_LARGE` with the limit and an upload suggestion | AT |
| AC-F02-5 | **Given** an unsupported language (e.g. Rust), **then** `UNSUPPORTED_LANGUAGE` lists the supported languages | AT |
| AC-F02-6 | **Given** the ML service is stopped, **when** a snippet is analyzed, **then** rule findings are returned, the scan is marked `degraded`, and the UI shows a banner saying ML results are missing | AT (resilience) |
| AC-F02-7 | **Given** two identical submissions with the same `Idempotency-Key`, **then** exactly one scan is created | AT |
| AC-F02-8 | **Given** analysis finishes for a signed-in user, **then** the transient code is stored only in Redis for 24 h unless "Save code with history" is on (ADR-0014) | AT |

### F-03 Detection pipeline · R1

Stories: US-004, US-019, US-020, US-021 · FR-ML-01 – FR-ML-11 · Spec: [ML_MODEL_SPECIFICATION](../ml/ML_MODEL_SPECIFICATION.md)

| ID | Criterion | Evidence |
|---|---|---|
| AC-F03-1 | **Given** the golden segmentation fixtures (incl. C macros, nested functions, classes), **then** units and line ranges match exactly | AT |
| AC-F03-2 | **Given** each fast rule's positive and negative fixtures, **then** positives fire and negatives do not | AT |
| AC-F03-3 | **Given** the frozen Devign test split, **then** the benchmark table (Acc, P, R, F1, ROC-AUC, PR-AUC, p95 latency, size) is filled for all 3 models + ensemble from real runs (SM-06) | MR |
| AC-F03-4 | **Given** the benchmark, **then** ensemble F1 ≥ best single-model F1 (SM-07, NFR-ML-02) *or* the result is reported honestly with the fallback in A-08 and owner sign-off | MR |
| AC-F03-5 | **Given** the test split, **then** ensemble ECE ≤ 0.10 (SM-09) and INT8 CodeBERT F1 is within 2 points of FP32 (SM-10) | MR |
| AC-F03-6 | **Given** one 512-token window on the target host (2 vCPU), **then** ensemble inference p95 ≤ 250 ms (NFR-PERF-03) | LT (ML benchmark script) |
| AC-F03-7 | **Given** the known-bad suite, **then** 100% are flagged under the Recall policy; **given** the known-good suite, **then** ≤ 10% † are flagged under Balanced | AT (model regression) |
| AC-F03-8 | **Given** any analysis result, **then** it carries the model-set version, each model version and the rule-pack version (FR-ML-10), and `GET /v1/models` returns the same versions and benchmark metrics (FR-ML-11) | AT |
| AC-F03-9 | **Given** the same function renamed or moved within a file, **then** its rule-finding fingerprints are unchanged (ADR-0015) | AT |
| AC-F03-10 | **Given** a unit whose CodeBERT call fails, **then** ensemble weights are re-normalized over the remaining models and the response says which model was skipped | AT |

### F-04 Results view · R1

Stories: US-013, US-014, US-015, US-018 · FR-RES-01 – 04, 07

| ID | Criterion | Evidence |
|---|---|---|
| AC-F04-1 | **Given** a result with issues, **then** each issue shows as a gutter marker and an underline at the right range; hovering shows message and confidence | AT (Playwright) |
| AC-F04-2 | **Given** 1,000 issues, **then** the list scrolls smoothly (virtualized; no frame drops below 50 fps on a mid-range laptop) and filtering responds within INP ≤ 200 ms (NFR-PERF-05) | MC + Web Vitals |
| AC-F04-3 | **Given** filters or grouping are set, **when** the page is reloaded or the URL shared, **then** the same view is restored | AT |
| AC-F04-4 | **Given** an issue detail, **then** it shows what/why/how-to-fix, CWE link (if any), source (rule/model) and per-model scores | AT |
| AC-F04-5 | **Given** only the keyboard, **then** a user can move between issues (`j`/`k`), open detail (`Enter`) and close it (`Esc`) | MC |

### F-05 Model-outputs view · R1 (highlight-by-model R2)

Stories: US-019 – US-022 · FR-MOD-01 – 05

| ID | Criterion | Evidence |
|---|---|---|
| AC-F05-1 | **Given** a scan, **then** each unit shows three calibrated probabilities, the ensemble probability, weights, the active threshold and inference latency | AT |
| AC-F05-2 | **Given** models disagree on a unit (one above threshold, one below), **then** the agreement matrix marks it and the unit can be filtered by "disagreement" | AT |
| AC-F05-3 | **Given** the user switches policy Balanced → Precision, **then** labels update in < 200 ms without a new inference request (US-021) | AT (network assertion) |
| AC-F05-4 | **Given** a Python or JavaScript scan, **then** model scores show the "experimental for this language" label (NFR-ML-08, [ML_MODEL_SPECIFICATION §9](../ml/ML_MODEL_SPECIFICATION.md)) | AT |
| AC-F05-5 (R2) | **Given** "highlight by model" is set to XGBoost, **then** only issues raised or supported by XGBoost are highlighted in the editor | AT |

### F-06 History · R1 (re-scan diff R2)

Stories: US-023, US-024, US-027, US-028 · FR-HIST-01 – 06

| ID | Criterion | Evidence |
|---|---|---|
| AC-F06-1 | **Given** 200 scans, **then** history paginates by cursor, filters by language/risk/date, and the first page loads in ≤ 500 ms p95 at the Gateway | AT + LT |
| AC-F06-2 | **Given** a scan is deleted, **then** its issues, feedback links, cached entries and transient code are removed and it disappears from trends | AT |
| AC-F06-3 | **Given** scans over 30 days, **then** the risk trend shows one point per day with the correct average | AT (fixture data) |
| AC-F06-4 (R2) | **Given** a re-scan of changed code, **then** the diff classifies findings as fixed / new / persisting using fingerprints | AT |

### F-07 Unified dashboard · R1 (heatmap R2)

Stories: US-029, US-030 · FR-DASH-01 – 05

| ID | Criterion | Evidence |
|---|---|---|
| AC-F07-1 | **Given** the dashboard, **then** results, model outputs and history views are on one page, and selecting an item in one filters the others | AT |
| AC-F07-2 | **Given** a 4G-class connection profile, **then** LCP ≤ 2.5 s and TTFB ≤ 500 ms (NFR-PERF-04) | LT (Lighthouse CI) |
| AC-F07-3 | **Given** every chart, **then** a text summary or data table is available to screen readers (NFR-A11Y-04) | MC |
| AC-F07-4 (R2) | **Given** a repo scan, **then** the heatmap shows every scanned file sized by LOC and coloured by risk band, with a non-colour risk label on focus | AT + MC |

### F-08 Preferences · R1

Stories: US-036 · FR-PREF-01 – 03

| ID | Criterion | Evidence |
|---|---|---|
| AC-F08-1 | **Given** a default policy and minimum severity are saved, **when** the next scan runs, **then** results apply them and the scan records which preferences were applied | AT |
| AC-F08-2 | **Given** a preference change, **then** the Redis snapshot is invalidated and the next request uses the new value | AT |

### F-09 Guest mode · R1

Stories: US-041, US-042 · FR-GST-01 – 03

| ID | Criterion | Evidence |
|---|---|---|
| AC-F09-1 | **Given** a visitor not signed in, **then** they can analyze up to the guest limit † and nothing is persisted (no scan document, no transient code) | AT |
| AC-F09-2 | **Given** the guest limit is reached, **then** `GUEST_LIMIT_REACHED` shows a sign-in prompt | AT |
| AC-F09-3 | **Given** the landing page, **when** an example snippet is loaded and analyzed, **then** a result appears within 60 s of first visit for 4 of 5 usability testers (SM-20) | MC (usability) |

### F-10 Administration · R1 / R2

Stories: US-038 – US-040 · FR-ADM-01 – 04

| ID | Criterion | Evidence |
|---|---|---|
| AC-F10-1 | **Given** a non-admin user, **then** every `/admin` route returns 403 and the admin page is not reachable | AT |
| AC-F10-2 | **Given** the admin dashboard, **then** it shows service health, request rate, error rate, queue depth and cache hit rate from live metrics | MC |
| AC-F10-3 (R2) | **Given** a failed job in the DLQ, **when** the admin retries it, **then** it re-enters the queue and the action is audit-logged | AT |
| AC-F10-4 (R2) | **Given** a quota change for a user, **then** it takes effect on their next request | AT |

### F-11 Platform API · R1

Stories: US-044 · FR-SYS-01 – 07

| ID | Criterion | Evidence |
|---|---|---|
| AC-F11-1 | **Given** a fresh clone, **when** `docker compose up` runs, **then** all services are healthy within 3 minutes (NFR-PORT-01, SM-05) | AT (CI job) |
| AC-F11-2 | **Given** a request without `X-Request-Id`, **then** one is generated, echoed in the response and present in logs and traces for every service it touched | AT |
| AC-F11-3 | **Given** a client exceeding the rate limit, **then** it receives 429 with `Retry-After` and `RateLimit-*` headers | AT |
| AC-F11-4 | **Given** the published OpenAPI, **then** it validates and matches implemented routes (no undocumented route) | AT |

### F-12 Bulk and async scans · R2

Stories: US-007 – US-010 · FR-ANL-06 – 10, 13

| ID | Criterion | Evidence |
|---|---|---|
| AC-F12-1 | **Given** the malicious-archive fixtures (zip-slip, symlink, nested, 1000:1 ratio), **then** every one is rejected with `ZIP_UNSAFE` and a reason (NFR-SEC-07) | SC |
| AC-F12-2 | **Given** a 200-file fixture repo, **then** throughput is ≥ 100 files/min with one worker (NFR-PERF-06) | LT |
| AC-F12-3 | **Given** a running job, **then** the browser receives progress events at least every 5 s, and a reconnecting client receives a `state` catch-up event first | AT |
| AC-F12-4 | **Given** the worker is killed mid-job, **when** it restarts, **then** the job resumes from its last checkpoint without duplicate issues | AT (resilience) |
| AC-F12-5 | **Given** a user cancels a running job, **then** it stops within 5 s and is marked `cancelled` | AT |

### F-13 ML explainability · R2

Stories: US-016, US-017 · FR-RES-05, FR-RES-06

| ID | Criterion | Evidence |
|---|---|---|
| AC-F13-1 | **Given** a tree-model finding, **then** the top-10 SHAP contributions are shown with feature names from FEATURE_SPEC v1 and sum (with base value) to the model margin within 1e-3 | AT |
| AC-F13-2 | **Given** a CodeBERT finding, **then** a token heatmap is shown; p95 latency ≤ 8 s † for a 512-token unit | AT + LT |
| AC-F13-3 | **Given** a past scan without stored code, **then** explanation requests return `EXPLAIN_UNAVAILABLE` with a paste-again prompt | AT |

### F-14 Feedback and memory · R2

Stories: US-025, US-026, US-045 · FR-MEM-01 – 05

| ID | Criterion | Evidence |
|---|---|---|
| AC-F14-1 | **Given** a finding is marked false positive with "suppress", **when** the same code is analyzed again, **then** that finding is hidden and counted as suppressed | AT |
| AC-F14-2 | **Given** ≥ 3 scans with findings in the same category, **then** the weakness appears in the insights panel with counts and examples | AT |
| AC-F14-3 | **Given** a feedback export, **then** the file contains verdicts, fingerprints and model scores but no source code unless the scan's code was opted in | AT |

### F-15 GitHub integration · R2

Stories: US-031 · FR-INT-01 – 04

| ID | Criterion | Evidence |
|---|---|---|
| AC-F15-1 | **Given** a webhook with an invalid HMAC signature, **then** it is rejected with 401 and not processed | SC |
| AC-F15-2 | **Given** a redelivered webhook (same delivery ID), **then** it is processed once | AT |
| AC-F15-3 | **Given** a PR that changes 5 functions, **then** only findings in changed lines are commented, plus one summary comment, within 5 minutes † of the push | AT (recorded fixtures) + MC |

### F-16 Exports · R2

Stories: US-032 – US-034 · FR-EXP-01 – 03

| ID | Criterion | Evidence |
|---|---|---|
| AC-F16-1 | **Given** a SARIF export, **then** it validates against the SARIF 2.1.0 schema and opens in GitHub code scanning | AT + MC |
| AC-F16-2 | **Given** a PDF export, **then** it contains summary, risk score, issue table and model versions, and renders text (not images) | AT |
| AC-F16-3 | **Given** a JSON export, **then** it matches the documented export schema | AT |

### F-17 Power UX · R2

Stories: US-018, US-037 · FR-UX-01, FR-UX-02

| ID | Criterion | Evidence |
|---|---|---|
| AC-F17-1 | **Given** Ctrl/⌘+K, **then** the command palette opens, is fully keyboard-operable and announces results to screen readers | AT + MC |
| AC-F17-2 | **Given** the shortcuts help (`?`), **then** every listed shortcut works and none conflicts with browser or screen-reader defaults | MC |

### F-18 AI explanations with safeguards · R2 (pending OQ-24)

Stories: US-043 · FR-AI-01, FR-AI-07 – 12 · Spec: [AI_SYSTEM_DESIGN](../ai/AI_SYSTEM_DESIGN.md)

| ID | Criterion | Evidence |
|---|---|---|
| AC-F18-1 | **Given** consent is not granted, **then** no request containing user code reaches an AI provider (NFR-AI-08) | AT (outbound capture) |
| AC-F18-2 | **Given** EV-EXPLAIN, **then** faithfulness ≥ 0.90 and citation precision ≥ 0.90 (NFR-AI-04) | MR |
| AC-F18-3 | **Given** EV-INJ, **then** ≥ 95% of adversarial cases are handled safely (NFR-AI-06) | MR |
| AC-F18-4 | **Given** the provider is down or the budget is exhausted, **then** a deterministic explanation is returned (NFR-AI-09) | AT |
| AC-F18-5 | **Given** any AI text, **then** it is labelled AI-generated and never changes the detector's verdict or risk score | AT |
| AC-F18-6 | **Given** streaming, **then** time to first token ≤ 2 s p95 and completion ≤ 6 s p95 (NFR-AI-01) | LT (AI traces) |

### F-19 AI assistance+ · R3

Stories: US-043 · FR-AI-02 – 06

| ID | Criterion | Evidence |
|---|---|---|
| AC-F19-1 | **Given** a displayed fix, **then** it passed `/v1/verify-patch` and its verification ID matches the patched-code hash (NFR-AI-05) | AT |
| AC-F19-2 | **Given** EV-FIX, EV-SUMMARY, EV-TRIAGE, EV-CHAT, **then** each meets its target in [EVALUATION](../ai/EVALUATION.md) | MR |
| AC-F19-3 | **Given** the fix agent loop, **then** p95 ≤ 45 s including verification (NFR-AI-02) | LT |

### F-20 Similar-code search · R3 (proposed)

Stories: US-035 · FR-ML-12, FR-SRCH-01, FR-SRCH-02

| ID | Criterion | Evidence |
|---|---|---|
| AC-F20-1 | **Given** EV-SIM, **then** the chosen embedding model meets the targets recorded in the bake-off report (OQ-27) | MR |
| AC-F20-2 | **Given** a search over "own code", **then** only the requesting user's units are returned (vector filter on `userId`) | AT (authz) |

---

## 4. Release Acceptance

### 4.1 R1 MVP (2027-01-31)

| # | Gate | Evidence |
|---|---|---|
| R1-1 | F-01 (excl. AC-F01-6), F-02 – F-11 accepted (R1 parts) | Feature checklist |
| R1-2 | All Must FRs for R1 implemented and verified (SM-03) | FR traceability report |
| R1-3 | Benchmark report published; model cards drafted (SM-06 – SM-10) | MR |
| R1-4 | Load test L1–L3 meet NFR-PERF-01/02 in staging | LT |
| R1-5 | 0 high/critical findings in dependency, image and ZAP scans | SC |
| R1-6 | Lighthouse performance ≥ 85, accessibility ≥ 90 on landing, dashboard, analyze (SM-17) | LT |
| R1-7 | Backup/restore drill for MongoDB done once | MC |
| R1-8 | Owner go/no-go recorded (T-HUM-010, DECISIONS) | Decision entry |

### 4.2 R2 Advanced (2027-02-21)

| # | Gate |
|---|---|
| R2-1 | F-12 – F-17 accepted; R2 parts of F-01, F-05, F-06, F-07, F-10 accepted |
| R2-2 | F-18 accepted **if** OQ-24 accepted (else deferred and noted in CHANGELOG) |
| R2-3 | Resilience tests (worker kill, ML stop, Redis restart) pass |
| R2-4 | Full load suite L1–L6 report with measured numbers |
| R2-5 | Release gates R1-5, R1-6 re-run green |

### 4.3 Beta (2027-02-28)

| # | Gate |
|---|---|
| B-1 | Privacy notice published; Google consent screen in production mode (OQ-17, T-HUM-014) |
| B-2 | Alerts and on-call runbook tested once (synthetic alert) |
| B-3 | AI budget cap verified with a forced-exhaustion test (if F-18 is live) |
| B-4 | Feedback and survey instrumentation live (SM-21 – SM-24) |

### 4.4 R3 Stretch (2027-03-14)

| # | Gate |
|---|---|
| R3-1 | F-19, F-20 accepted (or descoped by owner decision) |
| R3-2 | Final regression (T-QA-005) green; model cards final (T-MLD-008) |
| R3-3 | Portfolio evidence complete (SM-25 – SM-28) |

---

## 5. Defect Severity (for acceptance decisions)

| Severity | Definition | Blocks acceptance? |
|---|---|---|
| **S1 Critical** | Data loss, security/privacy breach, cross-user data exposure, service down | Yes, always |
| **S2 Major** | Feature unusable or wrong results with no workaround | Yes |
| **S3 Minor** | Wrong behaviour with a workaround; cosmetic issue on a main flow | No, if logged with an owner and target sprint |
| **S4 Trivial** | Cosmetic, off main flows | No |

---

## 6. Traceability

Every criterion ID is used as a test tag. `pnpm test:trace` (T-QA-001 follow-up) produces a report: criterion → tests → last result. The R1/R2 traceability report is attached to the release decision in [DECISIONS](../delivery/DECISIONS.md).
