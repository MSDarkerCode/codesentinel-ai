# Unit Test Plan

| Field | Value |
|---|---|
| Document ID | TST-01 |
| Version | 1.0 (Draft) |
| Owner | Each code-owning agent (DA-FE, DA-BE, DA-ML, DA-AI) · DA-QA (review) |
| Date | 2026-12-16 |
| Related | [TESTING_STRATEGY](../delivery/TESTING_STRATEGY.md) (overall approach) · [INTEGRATION_TEST_PLAN](INTEGRATION_TEST_PLAN.md) · [ACCEPTANCE_CRITERIA](../requirements/ACCEPTANCE_CRITERIA.md) |

**Testing documents:** [TESTING_STRATEGY](../delivery/TESTING_STRATEGY.md) (overall) · **UNIT_TEST_PLAN** · [INTEGRATION_TEST_PLAN](INTEGRATION_TEST_PLAN.md) · [E2E_TEST_PLAN](E2E_TEST_PLAN.md) · [API_TEST_PLAN](API_TEST_PLAN.md) · [AUTH_TESTING](AUTH_TESTING.md) · [SECURITY_TEST_PLAN](SECURITY_TEST_PLAN.md) · [PERFORMANCE_TEST_PLAN](PERFORMANCE_TEST_PLAN.md) · [ML_TESTING](ML_TESTING.md) · [MODEL_REGRESSION_TESTING](MODEL_REGRESSION_TESTING.md)

---

## 1. Scope and Rules

Unit tests check one function, class or component in isolation: no network, no database, no clock or randomness without injection. They run on every PR in < 5 min total.

| Rule | Detail |
|---|---|
| UT-R1 | Every module in `modules/**` (Gateway), `app/pipeline/**`, `app/models/**`, `app/findings/**` (ML), `lib/**`, `components/**` (Web) has unit tests |
| UT-R2 | Pure functions get table-driven tests including boundaries and invalid inputs |
| UT-R3 | Property-based tests for invariants (personalization, normalization, fingerprints) with fast-check (TS) / Hypothesis (Python) |
| UT-R4 | Tag tests with requirement/rule IDs: `it("BR-1.12 personalize is deterministic @FR-ML-08", …)` |
| UT-R5 | Coverage: Gateway and ML ≥ 80% lines, Web ≥ 70% (NFR-MNT-02) |

---

## 2. Test Inventory

### 2.1 Gateway (Vitest)

| ID | Unit | Cases |
|---|---|---|
| UT-GW-01 | `normalizeCode` | CRLF, BOM, trailing spaces, blank-line collapse, idempotence |
| UT-GW-02 | Cache key builder | Same normalized code ⇒ same key; model set changes key |
| UT-GW-03 | `personalize` | Policy thresholds, min severity, suppression marking, risk recompute, quality excluded, determinism (property) |
| UT-GW-04 | Risk aggregation (file/scan) | ADR-0016 formula, LOC weighting, empty units |
| UT-GW-05 | ID codec | Encode/decode prefixed IDs; malformed ⇒ `NOT_FOUND` |
| UT-GW-06 | Zod schemas | Each schema's valid/boundary/invalid examples ([REQUEST_VALIDATION §8](../backend/REQUEST_VALIDATION.md)) |
| UT-GW-07 | Error catalogue | Every code maps to status + retryable; `toFieldErrors` never echoes values |
| UT-GW-08 | Response mappers | No internal fields leak (`userId`, `codeHash`, `sevRank`, `_id`) |
| UT-GW-09 | Redis key builders | Prefix, env segment, TTL required |
| UT-GW-10 | Diff classifier | Fixed/new/persisting by fingerprint; suppressed excluded |
| UT-GW-11 | Weakness trend | Up/down/flat thresholds (BR-6.2) |
| UT-GW-12 | Batch planner | ≤ 32 units / 512 KB; file caps; ignore globs |
| UT-GW-13 | ZIP entry validator | `..`, absolute paths, symlinks, nested archives, ratio |
| UT-GW-14 | SARIF builder | Output validates against SARIF 2.1.0 schema |
| UT-GW-15 | ML codec | snake ↔ camel round trip; unknown fields rejected by Zod |
| UT-GW-16 | Scoped tokens | Issue/verify, scope binding, expiry (fake clock) |

### 2.2 ML service (pytest)

| ID | Unit | Cases |
|---|---|---|
| UT-ML-01 | Sanitizer | BOM, CRLF, NUL, minified lines |
| UT-ML-02 | Language detection | Extension map, scoring, C/C++ tie-break, ambiguity |
| UT-ML-03 | Segmentation | Per-language unit kinds, nested units, `<module>` rule, unit IDs |
| UT-ML-04 | Normalization / `unit_hash` | Rename/reformat invariance; logic change ⇒ different hash |
| UT-ML-05 | Feature extractors | One hand-computed fixture per group per language; spec consistency (FI-1) |
| UT-ML-06 | Windowing | Short, exact 510, long, cap 8, last-window alignment |
| UT-ML-07 | Calibrators | Temperature and isotonic load and monotonicity |
| UT-ML-08 | Ensemble | Weighted average, re-normalization, agreement, all-missing |
| UT-ML-09 | Risk | Formula, quality exclusion, bands |
| UT-ML-10 | Findings builder | Severity bands, `min_policy`, category from contributions, dedupe |
| UT-ML-11 | Fingerprints | ADR-0015 stability; fixed category for ensemble findings |
| UT-ML-12 | Rule engine | Each rule's positive/negative fixtures ([STATIC_ANALYSIS_DESIGN §6](../analysis/STATIC_ANALYSIS_DESIGN.md)) |
| UT-ML-13 | Registry | Manifest schema, hash mismatch ⇒ not ready, library pin mismatch |
| UT-ML-14 | Metrics | Maintainability index formula incl. null cases |

### 2.3 Web (Vitest + Testing Library)

| ID | Unit | Cases |
|---|---|---|
| UT-WEB-01 | URL state parsers | Round trip; invalid values dropped |
| UT-WEB-02 | Query key factory | Stable keys; filter normalization |
| UT-WEB-03 | Mappers | Issues → Monaco markers; units → decorations; attributions → classes |
| UT-WEB-04 | `labelUnits` | Policy relabel; 1,000 units < 200 ms |
| UT-WEB-05 | Job stream reducer | Duplicates, out-of-order `seq`, terminal events |
| UT-WEB-06 | SSE line parser | Partial chunks, multi-line `data:` |
| UT-WEB-07 | Error → UI mapping | Every row of [FRONTEND_API_INTEGRATION §6.2](../frontend/FRONTEND_API_INTEGRATION.md) |
| UT-WEB-08 | Components (L2/L3) | Render states (loading/empty/error), a11y roles, axe per component |
| UT-WEB-09 | `next` sanitizer | Absolute URLs, `//evil`, encoded variants rejected |
| UT-WEB-10 | BFF allow-list | Unknown routes 403; header stripping |

### 2.4 AI layer (Vitest, FakeProvider)

| ID | Unit | Cases |
|---|---|---|
| UT-AI-01 | Prompt rendering | Section budgets; byte-stable cache prefix |
| UT-AI-02 | Output validators O-1 – O-12 | One failing fixture per check |
| UT-AI-03 | Secret masking | Fixture secrets masked consistently ([SECRET_DETECTION](../security/SECRET_DETECTION.md)) |
| UT-AI-04 | Budget accounting | Daily/monthly counters, cap behaviour |
| UT-AI-05 | Deterministic explanation builder | Works without provider |

---

## 3. Commands

| Scope | Command |
|---|---|
| Gateway | `pnpm --filter gateway test:unit -- --coverage` |
| Web | `pnpm --filter web test -- --coverage` |
| ML | `cd apps/ml && uv run pytest tests/unit --cov=app` |
| One test by tag | `pnpm --filter gateway test:unit -- -t "BR-1.12"` · `uv run pytest -k BR_1_12` |
