# Integration Test Plan: Three-Service Integration

| Field | Value |
|---|---|
| Document ID | TST-02 |
| Version | 1.0 (Draft) |
| Owner | DA-BE (Gateway suites) · DA-ML (ML API) · DA-QA (cross-service) |
| Date | 2026-12-16 |
| Related | [TESTING_STRATEGY](../delivery/TESTING_STRATEGY.md) · [API_CONTRACTS §9](../architecture/API_CONTRACTS.md) · [SERVICE_COMMUNICATION](../backend/SERVICE_COMMUNICATION.md) · [ANALYSIS_PIPELINE](../analysis/ANALYSIS_PIPELINE.md) |

---

## 1. Levels

| Level | Scope | Real dependencies | Fakes | Runs |
|---|---|---|---|---|
| I1 Service integration | One service with its stores | MongoDB (`mongo:8`), Redis (`redis:8`) via Testcontainers | ML client fake (Gateway); none (ML) | Every PR |
| I2 Contract | Producer/consumer pairs | — | Recorded fixtures from the producer | Every PR |
| I3 Cross-service | Web + Gateway + Worker + ML + stores | Docker Compose with **fixture models** | Google (test IdP), GitHub (recorded), AI (FakeProvider) | PRs touching `apps/**` (smoke), nightly (full) |

---

## 2. I1: Gateway with MongoDB and Redis

| ID | Scenario | Verifies |
|---|---|---|
| IT-GW-01 | `POST /analyze` miss → fake ML → persist scan, scan_units, issues, transient code, recent list | BUSINESS_LOGIC §1, BR-2.1 |
| IT-GW-02 | Same code again → cache hit; personalization applied | AC-F02-2, CACHE_STRATEGY |
| IT-GW-03 | ML fake returns 503 / breaker open → degraded, not cached | BR-1.6 |
| IT-GW-04 | ML timeout → `ML_TIMEOUT` | BR-1.6 |
| IT-GW-05 | Idempotency: same key same body → one scan; same key different body → 422 | REDIS_DESIGN §5.2 |
| IT-GW-06 | Quota boundary and UTC reset (fake clock) | BUSINESS_LOGIC §8 |
| IT-GW-07 | Rate-limit Lua edges | [RATE_LIMITING](../security/RATE_LIMITING.md) |
| IT-GW-08 | Feedback transaction + suppression set; undo | BUSINESS_LOGIC §5 |
| IT-GW-09 | Delete scan cascade; account purge leaves nothing | DATABASE_RELATIONSHIPS §5 |
| IT-GW-10 | Worker: upload job batches, checkpoints, kill/resume without duplicates | BUSINESS_LOGIC §9, AC-F12-4 |
| IT-GW-11 | Worker: cancel within 5 s | AC-F12-5 |
| IT-GW-12 | SSE: catch-up `state`, resume by `Last-Event-ID`, terminal close | SERVICE_COMMUNICATION §1.4 |
| IT-GW-13 | Webhook HMAC + dedupe + enqueue | AC-F15-1/2 |
| IT-GW-14 | Migrations from empty DB match index catalogue | DATABASE_INDEXING §6 |
| IT-GW-15 | Query plans use indexes (explain) | DATABASE_INDEXING §6 |
| IT-GW-16 | Authz matrix (all routes) | [AUTH_TESTING](AUTH_TESTING.md) |

## 3. I1: ML service API

| ID | Scenario | Verifies |
|---|---|---|
| IT-ML-01 | `/v1/analyze` with fixture models: response validates against schema; invariants MO-1 – MO-8 | MODEL_OUTPUT_SCHEMA §3 |
| IT-ML-02 | Service JWT required; wrong `aud` 401 | MODEL_SERVING §6 |
| IT-ML-03 | Limits: 413, 422 codes | CODE_INPUT_VALIDATION |
| IT-ML-04 | `/readyz` before/after warm-up; tampered model file ⇒ not ready | MODEL_REGISTRY §5 |
| IT-ML-05 | Batch with one bad file ⇒ per-file error, batch succeeds | INFERENCE_PIPELINE §8 |
| IT-ML-06 | Overload ⇒ `ML_OVERLOADED` | MODEL_SERVING §4 |
| IT-ML-07 | `/v1/explain` SHAP additivity; IG via `ml-explain` stub | MODEL_EXPLAINABILITY |

## 4. I2: Contract tests

See [API_CONTRACTS §9](../architecture/API_CONTRACTS.md) and [API_TEST_PLAN §4](API_TEST_PLAN.md). Pairs: Web↔Gateway (MSW from `gateway.yaml`), Gateway↔ML (recorded provider fixtures), API↔Worker (job schemas), Worker↔API (event schemas), model store ↔ ML (manifest schema).

## 5. I3: Cross-service (Compose)

| ID | Scenario | Path |
|---|---|---|
| IT-X-01 | Signed-in snippet analysis end to end | Web → BFF → Gateway → ML → Mongo/Redis |
| IT-X-02 | Guest analysis, nothing persisted | Same, guest |
| IT-X-03 | ML stopped mid-run → degraded; ML restarted → full results | Resilience |
| IT-X-04 | Upload ZIP → worker → SSE progress → completed | Async path |
| IT-X-05 | Redis restarted during a job → job resumes or fails cleanly; stuck-scan sweeper | FAILURE_HANDLING |
| IT-X-06 | JWT minted by Web verified by Gateway via JWKS | AUTHENTICATION_FLOW §3 |
| IT-X-07 | Trace continuity: one `traceparent` across Web, Gateway, ML spans | LOGGING_MONITORING §5 |

---

## 6. Environment and Data

| Item | Value |
|---|---|
| Compose file | `infra/docker-compose.test.yml` (web, gateway, worker, ml with `MODEL_DIR=tests/models`, mongo, redis, otel-collector) |
| Seed | `infra/seed/` synthetic users, scans |
| Auth | `AUTH_TEST_MODE=1` test IdP |
| Isolation | Fresh containers per CI job; per-test DB name for Testcontainers suites |

## 7. Commands

| Scope | Command |
|---|---|
| Gateway integration | `pnpm --filter gateway test:int` |
| ML API | `cd apps/ml && uv run pytest tests/api` |
| Contracts | `pnpm --filter gateway test:contract && cd apps/ml && uv run pytest tests/contract` |
| Cross-service | `docker compose -f infra/docker-compose.test.yml up -d --wait && pnpm test:x` |
