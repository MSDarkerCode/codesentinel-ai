# API Test Plan: Request and Response Testing

| Field | Value |
|---|---|
| Document ID | TST-04 |
| Version | 1.0 (Draft) |
| Owner | DA-BE (Gateway) · DA-ML (ML API) · DA-QA (contract runs) |
| Date | 2026-12-16 |
| Related | [backend/API_SPECIFICATION](../backend/API_SPECIFICATION.md) · [REQUEST_VALIDATION](../backend/REQUEST_VALIDATION.md) · [API_RESPONSE_FORMAT](../backend/API_RESPONSE_FORMAT.md) · [API_CONTRACTS](../architecture/API_CONTRACTS.md) · [MODEL_SERVING](../ml/MODEL_SERVING.md) |

---

## 1. What Every Endpoint Gets

For each route in the registry ([backend/API_SPECIFICATION §2](../backend/API_SPECIFICATION.md)) the suite generates or contains:

| ID | Test | Expectation |
|---|---|---|
| API-G-01 | Happy path | Status and body match `gateway.yaml` (response validator) |
| API-G-02 | Unauthenticated | 401 `UNAUTHENTICATED` (guest-capable routes: guest behaviour) |
| API-G-03 | Foreign resource (owned routes) | 404 `NOT_FOUND` |
| API-G-04 | Non-admin on admin routes | 403 `FORBIDDEN` |
| API-G-05 | Unknown field in body/query | 400 `VALIDATION_ERROR` with a `details.fields` entry `{path, issue}` (`issue: unrecognized_keys`; [ERROR_HANDLING §2](../architecture/ERROR_HANDLING.md)) |
| API-G-06 | Malformed path ID | 404 |
| API-G-07 | Boundary values | At limit passes; limit + 1 fails with documented code |
| API-G-08 | Rate limit | 429 with `Retry-After`, `RateLimit-*` |
| API-G-09 | Idempotent POSTs | Replay returns same result; reused key with new body 422 |
| API-G-10 | Headers | `X-Request-Id` echoed; `Cache-Control: no-store`; security headers |
| API-G-11 | Flag off (flagged routes) | 404 |
| API-G-12 | Error envelope | Shape, `retryable`, `requestId`, no stack traces or values echoed |

API-G-02/03/04/11 are generated from the registry (one loop), so new routes are covered automatically.

---

## 2. Endpoint-Specific Cases (Gateway)

| ID | Endpoint | Cases |
|---|---|---|
| API-01 | `POST /analyze` | Each language; `auto` detection; `LANGUAGE_AMBIGUOUS`; `PARSE_ERROR` with line; 2,000/2,001 lines; 200 KB/+1 byte; guest; cached flag; degraded flag; quota exceeded with `resetAt` |
| API-02 | `GET /scans` | Cursor paging stable under inserts; filters combined; `q` text search; `limit` 0/101 rejected |
| API-03 | `GET /scans/{id}?include=` | `issues`, `models`, `files` combinations; unknown include rejected |
| API-04 | `GET /scans/{id}/issues` | Filters, sort, `includeSuppressed`, pagination |
| API-05 | `POST /scans/{id}/reevaluate` | Each policy; no ML call made (spy) |
| API-06 | `GET /scans/{id}/diff` | No parent → 404; model-set change flag |
| API-07 | `DELETE /scans/{id}` | 204; second delete 404 |
| API-08 | `GET /scans/{id}/export` | Each format; `Content-Disposition`; running scan → 409 |
| API-09 | `PUT/DELETE /issues/{id}/feedback` | Each verdict; note length; undo |
| API-10 | `PATCH /preferences` | Partial; empty patch rejected; unknown rule pack rejected |
| API-11 | `POST /uploads` | Files vs archive; skipped reasons; token reuse 401 |
| API-12 | `POST /jobs` | Active-job cap 409; unlinked repo 404 |
| API-13 | `GET /jobs/{id}/events` | Event order, heartbeat, terminal close |
| API-14 | `DELETE /account` | Wrong confirm text 400; 202 job |
| API-15 | `DELETE /account/stored-code` | 204; scans keep `codeStored=false` |
| API-16 | Admin endpoints | Audit entry written for each write; reason required to disable |
| API-17 | `/assist/*` (flag on) | Consent required 403; budget exceeded → fallback; output rejected → fallback |

## 3. ML API Cases (pytest + httpx)

| ID | Endpoint | Cases |
|---|---|---|
| API-ML-01 | `/v1/analyze` | Schema + invariants MO-1 – MO-8; determinism; `return_unit_code` default false |
| API-ML-02 | `/v1/analyze/batch` | 64 units ok, 65 rejected; per-file errors; `engine: full` only with deep tier enabled |
| API-ML-03 | `/v1/segment` | Units only, no scores |
| API-ML-04 | `/v1/explain` | SHAP additivity; IG unavailable ⇒ `attributions: null` with reason |
| API-ML-05 | `/v1/verify-patch` | Each check in [TOOL_DEFINITIONS](../ai/TOOL_DEFINITIONS.md) pass/fail |
| API-ML-06 | `/v1/models` | No hashes/paths exposed; metrics null until measured |
| API-ML-07 | `/v1/embed` | 404 (deprecated) |

## 4. Contract and Schema Checks

| Check | Command |
|---|---|
| Registry routes ⇔ OpenAPI | `pnpm --filter gateway test:contract -- openapi-routes` |
| Zod ⇔ OpenAPI request schemas | `pnpm --filter gateway test:contract -- schema-parity` |
| FastAPI OpenAPI ⇔ `ml.yaml` | `cd apps/ml && uv run pytest tests/contract` |
| Breaking-change diff vs `main` | CI job `contracts` (oasdiff) |

## 5. Commands

`pnpm --filter gateway test:int -- api` · `cd apps/ml && uv run pytest tests/api` · Postman/Bruno collections are **not** used; tests are code.
