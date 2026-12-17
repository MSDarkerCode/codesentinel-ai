# API Contracts: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-17 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma · DA-BE (gateway.yaml) · DA-ML (ml.yaml) |
| Date | 2026-12-16 |
| Machine-readable source | `packages/contracts/` (OpenAPI 3.1 + JSON Schema), created by T-CON-001 |
| Related | [API_SPECIFICATION](API_SPECIFICATION.md) (endpoint details) · [SERVICE_BOUNDARIES](SERVICE_BOUNDARIES.md) · [ERROR_HANDLING](ERROR_HANDLING.md) · [AUTHENTICATION](AUTHENTICATION.md) · [ADR-0024](ADR/0024-api-conventions.md) |

> **Scope.** This document covers **how the services communicate**: every channel between them, its contract artefact, transport rules, versioning and how contracts are tested. Endpoint-by-endpoint request/response detail stays in [API_SPECIFICATION](API_SPECIFICATION.md) and is not duplicated here.

---

## 1. Contract Catalogue

| ID | Producer → Consumer | Channel | Contract artefact | Auth | Sync |
|---|---|---|---|---|---|
| **C-01** | Browser → Web | HTTPS pages + `/api/bff/*` | Next.js routes; BFF allow-list (`apps/web/lib/bff/allow.ts`) | Session cookie | Sync |
| **C-02** | Web (server) → Gateway | REST/JSON `/api/v1` | `contracts/gateway.yaml` | Bearer JWT (5 min) | Sync |
| **C-03** | Browser → Gateway | SSE `/jobs/{id}/events`, `POST /uploads` | `gateway.yaml` (+ §5 event schemas) | Stream / upload token (single use) | Stream / sync |
| **C-04** | Gateway API → ML | REST/JSON `/v1` | `contracts/ml.yaml` | Service JWT (60 s) | Sync |
| **C-05** | Worker → ML | REST/JSON `/v1/analyze/batch`, `/v1/segment` | `ml.yaml` | Service JWT | Sync per batch |
| **C-06** | Gateway API → Worker | BullMQ jobs | `contracts/jobs/*.schema.json` (§4) | Redis ACL | Async |
| **C-07** | Worker → Gateway API | Redis pub/sub `cs:job:{id}:ev` + `cs:job:{id}:state` | `contracts/events/*.schema.json` (§5) | Redis ACL | Async |
| **C-08** | GitHub → Gateway | Webhook `POST /webhooks/github` | GitHub webhook payloads (subset in `contracts/github/`) | HMAC SHA-256 | Async (ack fast) |
| **C-09** | Gateway → Anthropic / Voyage (Atlas) | HTTPS vendor APIs | Vendor SDK types; internal wrapper interfaces (`LlmProvider`, `Embedder`) | API keys (server-side) | Sync / stream |
| **C-10** | Web → Google | OIDC | Better Auth Google provider | Client ID/secret + PKCE | Sync |
| **C-11** | Model store → ML | Files + `manifest.yaml` | `contracts/ml/manifest.schema.json` | File integrity (sha256) | Load at start |

C-01, C-09 and C-10 are governed by framework or vendor contracts; this document focuses on C-02 – C-08 and C-11, which the team owns.

---

## 2. Common Transport Rules

| Topic | Rule | Applies to |
|---|---|---|
| Encoding | JSON UTF-8; `Content-Type: application/json; charset=utf-8` | C-02 – C-05 |
| Field case | **camelCase** on Gateway APIs (C-02, C-03); **snake_case** on ML (C-04, C-05). The Gateway's ML client converts at the boundary; no other code sees snake_case | — |
| IDs | Opaque prefixed strings (`scn_`, `iss_`, `job_`, …); never Mongo ObjectIds in payloads | C-02, C-03, C-06, C-07 |
| Time | ISO 8601 UTC strings | All |
| Request ID | `X-Request-Id` propagated on every hop; copied into job data and events | All |
| Tracing | W3C `traceparent` header on HTTP; `traceparent` field in job data and events | All |
| Timeouts | Caller-side, per channel (§3); callee also enforces a server-side deadline | HTTP |
| Retries | Only on retryable error codes and idempotent operations (§6) | HTTP |
| Size limits | Web→Gateway JSON 256 KB; Gateway→ML snippet 200 KB / batch ≤ 64 units | C-02, C-04 |
| Errors | One envelope everywhere: `{ error: { code, message, details?, retryable, requestId } }` ([ERROR_HANDLING §2](ERROR_HANDLING.md)); ML uses the same envelope in snake_case | C-02 – C-05 |
| Compression | gzip/br responses > 1 KB (not SSE) | C-02 |

---

## 3. HTTP Channel Contracts

### 3.1 C-02 Web → Gateway

| Property | Value |
|---|---|
| Base | `${GATEWAY_URL}/api/v1` |
| Auth | `Authorization: Bearer <JWT>` (`iss`=Web origin, `aud=codesentinel-gateway`, `exp` 5 min, claims `sub`, `role`) minted per request by the BFF; guest calls carry no token and are limited to `POST /analyze?guest=true` |
| Timeout | 20 s (BFF); `POST /analyze` server deadline 15 s |
| Idempotency | `Idempotency-Key` required on `POST /analyze`, `POST /jobs`, `POST /uploads` |
| Retry | BFF retries once on `TOKEN_EXPIRED` after re-minting; never on 4xx otherwise |
| Types | Web imports generated TS types from `@codesentinel/contracts`; no hand-written request types |

### 3.2 C-03 Browser → Gateway (SSE and uploads)

| Property | SSE | Uploads |
|---|---|---|
| Token | `POST /jobs/{id}/stream-token` → `st_…` (60 s, single use, bound to job + user) | `POST /uploads/token` → upload token (5 min, single use) |
| Transport | `text/event-stream`, heartbeat comment every 15 s, `retry: 3000` | `multipart/form-data` |
| Resume | `Last-Event-ID` honoured; first event is always `state` (catch-up) | — |
| Fallback | Poll `GET /jobs/{id}` every 3 s if SSE fails twice | — |
| Event schemas | §5 | — |

### 3.3 C-04 / C-05 Gateway or Worker → ML

| Endpoint | Caller | Timeout | Retry | Idempotent |
|---|---|---|---|---|
| `POST /v1/analyze` | API | 15 s | 1× on `ML_TIMEOUT`/503 if time budget left | Yes (pure function) |
| `POST /v1/analyze/batch` | Worker | 60 s | Job-level retry (3 attempts) | Yes |
| `POST /v1/segment` | Worker, API | 10 s | 1× | Yes |
| `POST /v1/explain` | API | 20 s | No (expensive) | Yes |
| `POST /v1/embed`, `/v1/embed/text` | Worker / API (fallback embedder) | 30 s | 1× | Yes |
| `POST /v1/verify-patch` | API (AI module) | 15 s | No | Yes |
| `GET /v1/models` | API (cached 60 s in `cs:ml:modelset`) | 2 s | 2× | Yes |

| Property | Value |
|---|---|
| Auth | `Authorization: Bearer <service JWT>` (`iss=codesentinel-gateway`, `aud=codesentinel-ml`, `exp` 60 s, `sub` = `gateway-api` or `gateway-worker`, `rid` = request ID; HS256 with `ML_SERVICE_JWT_KEY`, per [AUTHENTICATION §5.2](AUTHENTICATION.md)) |
| Network | Private network only; ML has no public ingress |
| Purity | ML responses depend only on the request body + active model set. Same input + same `model_set` ⇒ same output (enables Gateway caching) |
| Version stamp | Every response carries `model_set`; the Gateway stores it on the scan |
| Circuit breaker | opossum in the Gateway: opens after 5 consecutive failures or ≥ 50% errors over 30 s (min 10 calls); half-open after 30 s ([SYSTEM_DESIGN §4.7](SYSTEM_DESIGN.md)) |

### 3.4 C-08 GitHub → Gateway

| Property | Value |
|---|---|
| Verification | `X-Hub-Signature-256` HMAC over the raw body with the webhook secret; constant-time compare; reject before parsing |
| Dedup | `X-GitHub-Delivery` stored in `webhook_deliveries` (unique index, 30-day TTL) |
| Ack | Respond `202` within 2 s after enqueueing; all work happens in the Worker |
| Events handled | `installation`, `installation_repositories`, `pull_request` (`opened`, `synchronize`, `reopened`) |

---

## 4. C-06 Job Contracts (Gateway API → Worker)

Every job's `data` object is validated against a JSON Schema in `packages/contracts/jobs/` on **enqueue** (API) and on **dequeue** (Worker). Invalid jobs fail immediately with `JOB_INTERNAL` and are sent to the DLQ.

### 4.1 Envelope (all jobs)

```json
{
  "schemaVersion": 1,
  "jobId": "job_01JF6…",
  "userId": "usr_…",
  "requestId": "req_…",
  "traceparent": "00-…-…-01",
  "enqueuedAt": "2027-01-20T10:00:00Z",
  "payload": { }
}
```

### 4.2 Job catalogue

| Queue | Job name | Payload schema | Idempotency key | Producer |
|---|---|---|---|---|
| `analysis` | `upload-scan` | `jobs/upload-scan.v1.json` | `jobId` | API (`POST /uploads`) |
| `analysis` | `repo-scan` | `jobs/repo-scan.v1.json` | `jobId` | API (`POST /jobs`) |
| `pr-review` | `pr-scan` | `jobs/pr-scan.v1.json` | `{installationId}:{repo}:{prNumber}:{headSha}` | API (webhook) |
| `maintenance` | `aggregate-weaknesses` | `jobs/aggregate-weaknesses.v1.json` | `{userId}:{scanId}` | Worker (after scan) |
| `maintenance` | `purge-user` | `jobs/purge-user.v1.json` | `{userId}` | API (`DELETE /account`) |
| `maintenance` | `purge-scan-cache` | `jobs/purge-scan-cache.v1.json` | `{scanId}` | API (`DELETE /scans/{id}`) |
| `maintenance` | `embed-units` | `jobs/embed-units.v1.json` | `{scanId}` | Worker |
| `maintenance` | `export-feedback` | `jobs/export-feedback.v1.json` | `{userId}:{date}` | API (admin) |

BullMQ's own `jobId` option is set to the idempotency key so duplicate enqueues are ignored.

### 4.3 Example: `repo-scan` payload v1

```json
{
  "scanId": "scn_…",
  "source": { "kind": "github", "installationId": 123, "owner": "octo", "repo": "demo",
              "ref": "main", "commitSha": "a1b2c3…" },
  "filters": { "include": ["src/**"], "exclude": ["**/vendor/**"] },
  "options": { "policy": "balanced", "engine": "full" },
  "limits": { "maxFiles": 500, "maxUnitsPerBatch": 32 }
}
```

`source.kind = "upload"` replaces the GitHub fields with `{ "uploadId": "upl_…" }` (bytes in Redis `cs:upload:{uploadId}`, 1 h).

### 4.4 Rules for job contracts

| Rule | Detail |
|---|---|
| No secrets in job data | GitHub installation tokens are fetched by the Worker at run time, never enqueued |
| No user code in job data | Code is fetched by reference (upload ID, repo ref) |
| Small payloads | ≤ 16 KB per job |
| Evolution | Add optional fields freely; for breaking changes bump `schemaVersion`, deploy a Worker that accepts both versions **before** the API starts producing the new one |

---

## 5. C-07 / C-03 Event Contracts (Worker → API → Browser)

The Worker publishes JSON messages to `cs:job:{jobId}:ev` and keeps the last state in the hash `cs:job:{jobId}:state`. The API's SSE broker forwards them unchanged (except dropping internal fields) as SSE events.

### 5.1 Event envelope (Redis message)

```json
{ "v": 1, "seq": 42, "type": "progress", "jobId": "job_…", "at": "2027-01-20T10:00:05Z",
  "data": { }, "internal": { "traceparent": "…" } }
```

`seq` increases by 1 per job and becomes the SSE `id`. `internal` is never sent to browsers.

### 5.2 Event types

| `type` | `data` schema | When |
|---|---|---|
| `state` | `{ status, phase, done, total, scanId? }` | First event on connect (built from the state hash) |
| `progress` | `{ phase: "fetch"\|"segment"\|"inference"\|"aggregate", done, total, file? }` | ≥ every 5 s while running, or per batch |
| `partial` | `{ file, risk, issues }` | After each file's results are persisted |
| `completed` | `{ scanId, riskScore, counts: { critical, high, medium, low } }` | Job succeeded |
| `failed` | `{ code, message, retryable }` | Job failed (codes: [ERROR_HANDLING §3.3](ERROR_HANDLING.md)) |
| `cancelled` | `{ }` | Cancelled by user |

Consumers must **ignore unknown event types and unknown fields** (forward compatibility).

---

## 6. Idempotency and Retry Contract

| Channel | Idempotency mechanism | Safe to retry? |
|---|---|---|
| C-02 `POST /analyze`, `/jobs`, `/uploads` | `Idempotency-Key` stored in `cs:idem:{uid}:{key}` (24 h) with request hash; same key + different body → `IDEMPOTENCY_KEY_REUSED` | Yes, with the same key |
| C-02 `PUT`/`PATCH`/`DELETE` | Naturally idempotent | Yes |
| C-04/C-05 ML calls | Pure functions | Yes (within time budget) |
| C-06 Jobs | BullMQ `jobId` = idempotency key; Worker writes use upserts on unique keys (`scanId + fingerprint`) | Yes |
| C-07 Events | `seq` lets clients drop duplicates | Yes |
| C-08 Webhooks | Delivery ID dedup | Yes |

---

## 7. Versioning and Compatibility

| Contract | Version carrier | Compatibility rule |
|---|---|---|
| Gateway public API (C-02, C-03) | Path `/api/v1` | Additive only within v1 (NFR-CMP-03): new optional request fields, new response fields, new endpoints, new enum values only where clients are told to tolerate them. Breaking change ⇒ `/api/v2` + 90-day overlap (not planned in this project) |
| ML API (C-04, C-05) | Path `/v1` + `model_set` in responses | Same additive rule. The Gateway and ML are deployed together, but the ML service must accept the previous Gateway release's requests (rolling deploy) |
| Job payloads (C-06) | `schemaVersion` | Consumer-first: Worker accepts N and N+1 before producers switch |
| Events (C-07) | `v` | Clients ignore unknown types/fields |
| Model manifest (C-11) | `manifest_version` + `model_set` | ML refuses to start on an unknown `manifest_version` (fails readiness, keeps the old pod) |

**Deprecation:** mark the field `deprecated: true` in OpenAPI, log usage for one release, remove only on a major version.

---

## 8. Contract Change Process

```mermaid
flowchart LR
    A[Need a change] --> B[Edit contracts/*.yaml<br/>or *.schema.json]
    B --> C[CI: lint + breaking-change diff]
    C --> D[Review by producer AND consumer owners]
    D --> E[Merge contract PR<br/>types regenerated]
    E --> F[Implement producer]
    E --> G[Implement consumer<br/>against mocks]
```

1. A contract change is its **own PR** (or the first commit of a task PR) labelled `contract`.
2. CI runs: OpenAPI lint (Redocly or Spectral), JSON Schema validation, and a **breaking-change diff** against `main` (e.g. `oasdiff`). A breaking change fails CI unless the PR carries an approved ADR.
3. Required reviewers: DA-BE and DA-ML for `ml.yaml`; DA-BE and DA-FE for `gateway.yaml`; DA-BE for job/event schemas; owner approval always.
4. Generated artefacts (TS types, MSW handlers, Pydantic models check) are rebuilt in CI; consumers start work against mocks immediately (D-006).

---

## 9. Contract Testing

| Test | What it proves | Where | Owner |
|---|---|---|---|
| **Schema conformance (Gateway)** | Every Gateway response in integration tests validates against `gateway.yaml` (response validator middleware in test mode) | `apps/gateway/test` | DA-BE |
| **Route coverage** | Every route in Express exists in OpenAPI and vice versa (AC-F11-4) | `apps/gateway/test/openapi.spec.ts` | DA-BE |
| **ML provider test** | FastAPI's generated OpenAPI matches `ml.yaml` (diff = failure); example requests in `ml.yaml` return schema-valid responses with fixture models | `apps/ml/tests/contract` | DA-ML |
| **ML consumer test** | The Gateway's `MlClient` parses recorded ML responses (fixtures generated by the provider test, never hand-written) | `apps/gateway/test/ml-client` | DA-BE |
| **Web consumer test** | MSW handlers are generated from `gateway.yaml` examples; Web tests run against them | `apps/web/test` | DA-FE |
| **Job/event schema tests** | Producers' enqueued payloads and published events validate against schemas; Worker rejects invalid payloads | Gateway tests | DA-BE |
| **Manifest test** | Every model-set release validates against `manifest.schema.json` and all referenced files exist with matching sha256 | ML CI + model release script | DA-ML |
| **End-to-end** | Real services together (docker compose) for the main flows | `e2e/` (T-QA-002) | DA-QA |

---

## 10. Contract Inventory Checklist (T-CON-001)

T-CON-001 delivers the foundation (owner-approved scope). Every later item is added contract-first (§8) as the first commit of the task that implements it.

- [x] `packages/contracts/gateway.yaml`: shared parameters, headers, error envelope with the HTTP error codes of [ERROR_HANDLING §3.1–3.2](ERROR_HANDLING.md), shared schemas, `GET /me`, `GET /config`, `/healthz`, `/readyz`, `/version`, examples for each response
- [x] `packages/contracts/ml.yaml`: `/healthz`, `/readyz`, `GET /v1/models`, `POST /v1/analyze`
- [x] Generators: TS types (`pnpm --filter contracts build`, `check:generated`); contract harness (`contracts/harness`) and contract tests
- [ ] `gateway.yaml`: remaining endpoints of [API_SPECIFICATION §5](API_SPECIFICATION.md), added by the Gateway tasks that implement them
- [ ] `ml.yaml`: `/v1/analyze/batch`, `/v1/segment`, `/v1/explain`; `/v1/verify-patch` and `/v1/embed/text` stay deferred with the AI track ([D-010](../delivery/DECISIONS.md))
- [ ] `packages/contracts/jobs/*.v1.json`: 8 job schemas + envelope (Worker tasks)
- [ ] `packages/contracts/events/*.v1.json`: envelope + 6 event types, plus the job error codes of ERROR_HANDLING §3.3 (SSE task)
- [ ] `packages/contracts/ml/analysis-result.schema.json` ([MODEL_OUTPUT_SCHEMA](../analysis/MODEL_OUTPUT_SCHEMA.md)): the CA-08 unit and finding schemas live in `ml.yaml` components for now; move them into this file when a second consumer (batch endpoint or Gateway storage mapping) needs them
- [ ] `packages/contracts/ml/manifest.schema.json` (model-set release task)
- [ ] Generators: MSW handlers (Web); Python model check script (ML)
- [ ] CI: lint, breaking-change diff, generated-files-up-to-date check (T-INF-004)
