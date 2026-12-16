# API Response Format: Standard Responses

| Field | Value |
|---|---|
| Document ID | BE-08 |
| Version | 1.0 (Draft) |
| Owner | DA-BE |
| Date | 2026-12-16 |
| Related | [ADR-0024](../architecture/ADR/0024-api-conventions.md) · [architecture/API_SPECIFICATION §2–§4](../architecture/API_SPECIFICATION.md) · [ERROR_HANDLING](../architecture/ERROR_HANDLING.md) · [API_SPECIFICATION](API_SPECIFICATION.md) · [FRONTEND_API_INTEGRATION §6](../frontend/FRONTEND_API_INTEGRATION.md) |

Every Gateway response MUST follow this document. Handlers never call `res.json()` directly; they return through `respond.*` (§6).

---

## 1. Response Shapes

| Kind | Status | Body | Example |
|---|---|---|---|
| **Single resource** | 200 | Object with **one top-level key** named after the resource | `{ "scan": { … } }` |
| **Resource + side data** | 200 | Named keys | `{ "feedback": { … }, "issue": { … } }` |
| **Collection** | 200 | `{ "items": [ … ], "nextCursor": "…" \| null }` (+ optional `total` only where cheap) | `GET /scans` |
| **Composite view** | 200 | Named sections | `{ "kpis": {…}, "latestScan": {…}, "trend": [ … ] }` |
| **Created synchronously** | 200 | The resource (analysis returns the finished scan) | `POST /analyze` |
| **Accepted (async)** | 202 | `{ "job": { "id", "scanId"?, "status": "queued", … } }` | `POST /jobs`, `POST /uploads`, `DELETE /account` |
| **No content** | 204 | Empty | `DELETE /scans/:id`, `POST /client-errors` |
| **Redirect** | 302 | Empty, `Location` | GitHub install callback |
| **File** | 200 | Binary stream + `Content-Type` + `Content-Disposition: attachment; filename="…"` | Exports |
| **Stream** | 200 | `text/event-stream` (§5) | Job events, AI streams |
| **Error** | 4xx/5xx | Error envelope (§3) | — |

Rules:
- No generic `{ "data": … }` or `{ "success": true }` wrappers; the HTTP status says success, the key says what it is.
- Top-level keys are stable per endpoint and documented in `gateway.yaml`.
- Empty collections return `200 { "items": [], "nextCursor": null }`, never 404.

---

## 2. Field Conventions

| Topic | Rule |
|---|---|
| Case | `camelCase` keys; enum values lowercase `snake_case` (`false_positive`) |
| IDs | Opaque prefixed strings (`scn_…`, `iss_…`, `job_…`, `rpo_…`, `fbk_…`, `usr_…` in admin views); never raw ObjectIds |
| Times | ISO 8601 UTC with `Z` (`2026-12-16T05:30:00Z`); field names end in `At` |
| Durations | Integers in milliseconds, names end in `Ms` |
| Probabilities | Numbers 0–1 rounded to 4 decimals; scores 0–100 integers (`riskScore`) |
| Money (AI admin) | Integer micro-USD (`spendMicroUsd`) to avoid float errors |
| Optional vs null | Omit fields that don't apply; use `null` only when the field applies but has no value (`riskScore: null` while running; `models.codebert: null` when degraded) |
| Booleans | Positive names (`cached`, `degraded`, `suppressed`, `codeAvailable`, `persisted`) |
| Counts | Objects keyed by enum: `issueCounts: { critical, high, medium, low, suppressed }` |
| Arrays | Never `null`; empty `[]` |
| Partial responses | `?include=issues,models,files` adds those keys; absent keys mean "not requested" |

### 2.1 Status flags on analysis results

| Flag | Meaning |
|---|---|
| `cached: true` | Served from the analysis cache (FR-ANL-11) |
| `degraded: true` | ML unavailable; rule-only findings (FR-ANL-12); models are `null` |
| `persisted: false` | Guest response; no `scan.id` |
| `codeAvailable` | Code can be viewed/explained (transient 24 h or stored) |

---

## 3. Error Envelope

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Some fields are invalid.",
    "details": { "fields": [ { "field": "body.options.policy", "code": "invalid_value", "message": "Expected one of balanced, precision, recall" } ] },
    "retryable": false,
    "requestId": "req_01JF5W3Q8M2Z",
    "docs": "https://<domain>/docs/errors#VALIDATION_ERROR"
  }
}
```

| Field | Rule |
|---|---|
| `code` | From the catalogue ([ERROR_HANDLING §3](../architecture/ERROR_HANDLING.md)); a new code MUST be added there and to `gateway.yaml` before use |
| `message` | Plain language: what happened + what to do (NFR-USE-03); no stack traces, SQL/Mongo text, file paths or submitted values |
| `details` | Optional, code-specific, documented per code (`fields`, `limitLines`, `retryAfter`, `resetAt`, `candidates`, `line`, `reason`) |
| `retryable` | From the catalogue |
| `requestId` | Always present |
| `docs` | Link to `/docs/errors#CODE` |

Status code by class:

| Status | Used for |
|---|---|
| 400 | `VALIDATION_ERROR`, `MALFORMED_JSON` |
| 401 | `UNAUTHENTICATED`, `TOKEN_EXPIRED`, `TOKEN_REUSED` |
| 403 | `FORBIDDEN` (role), `ACCOUNT_DISABLED`, `AI_CONSENT_REQUIRED` |
| 404 | `NOT_FOUND` (missing, foreign, malformed path ID, or flag off) |
| 409 | `CONFLICT`, `IDEMPOTENCY_IN_PROGRESS` |
| 413 | `PAYLOAD_TOO_LARGE`, `UPLOAD_TOO_LARGE`, `TOO_MANY_FILES` |
| 422 | Input understood but unprocessable (`UNSUPPORTED_LANGUAGE`, `PARSE_ERROR`, `ZIP_UNSAFE`, `EXPLAIN_UNAVAILABLE`, `IDEMPOTENCY_KEY_REUSED`, `AI_OUTPUT_REJECTED`, …) |
| 429 | `RATE_LIMITED`, `QUOTA_EXCEEDED`, `GUEST_LIMIT_REACHED`, `AI_BUDGET_EXCEEDED` |
| 500 | `INTERNAL` |
| 502 / 503 / 504 | Dependency errors (`GITHUB_UNAVAILABLE`, `ML_UNAVAILABLE`, `DEPENDENCY_UNAVAILABLE`, `ML_TIMEOUT`, …) |

---

## 4. Headers

| Header | When | Value |
|---|---|---|
| `X-Request-Id` | Every response | Request ID (also in error bodies) |
| `Cache-Control` | Every API response | `no-store` (user data is never cached by browsers or proxies) |
| `Content-Type` | Every body | `application/json; charset=utf-8`, `text/event-stream`, or the file type |
| `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset` | Rate-limited routes | IETF draft fields, seconds until reset |
| `Retry-After` | 429, 503 when known | Seconds |
| `Location` | 202 for jobs | `/api/v1/jobs/{jobId}` |
| `Content-Disposition` | Files | `attachment; filename="codesentinel-scn_…-20261216.sarif"` |
| `Deprecation`, `Sunset` | Deprecated fields/routes | Per [API_CONTRACTS §7](../architecture/API_CONTRACTS.md) |
| Security headers | All | helmet defaults + `X-Content-Type-Options: nosniff`, `Referrer-Policy` (`no-referrer` on SSE) |

---

## 5. Streams

### 5.1 Job events (SSE)

```
retry: 3000

id: 42
event: progress
data: {"jobId":"job_…","phase":"inference","done":34,"total":120,"file":"src/net/parse.c"}

: ping
```

Event types and payloads: [API_CONTRACTS §5](../architecture/API_CONTRACTS.md). One JSON object per `data:` line; `id` = event `seq`.

### 5.2 AI streams (when F-18 is on)

| Event | `data` |
|---|---|
| `delta` | `{ "text": "…" }` |
| `citation` | `{ "id": "c1", "title": "CWE-120", "url": "…" }` |
| `final` | `{ "interactionId": "ait_…", "explanation": { … }, "citations": [ … ] }` |
| `fallback` | `{ "reason": "budget" \| "provider" \| "guardrail", "explanation": { … } }` |
| `error` | Error envelope's `error` object |

---

## 6. Response Helpers

```ts
// http/respond.ts (sketch)
export const respond = {
  ok: <K extends string, T>(key: K, value: T) => ({ status: 200, body: { [key]: value } as Record<K, T> }),
  view: <T extends object>(body: T) => ({ status: 200, body }),                 // composite views
  page: <T>(items: T[], nextCursor: string | null) => ({ status: 200, body: { items, nextCursor } }),
  accepted: (job: JobView) => ({ status: 202, body: { job }, headers: { Location: `/api/v1/jobs/${job.id}` } }),
  noContent: () => ({ status: 204 }),
  redirect: (url: string) => ({ status: 302, headers: { Location: url } }),
  file: (stream: Readable, type: string, filename: string) => ({ status: 200, stream, headers: {
    "Content-Type": type, "Content-Disposition": `attachment; filename="${safeFilename(filename)}"` } }),
};
```

The registry's response writer applies common headers (§4), serializes with `toApi()` mappers (internal model → public view: ID encoding, rounding, omission of internal fields such as `userId`, `codeHash`, `sevRank`), and, in test mode, validates the body against `gateway.yaml`.

### 6.1 Mappers

| Mapper | Removes / transforms |
|---|---|
| `toScanApi` | `_id` → `scn_…`; drops `userId`, `codeHash`, `job.queue`, internal timings; adds `codeAvailable` |
| `toIssueApi` | `_id` → `iss_…`; drops `userId`, `unit.unitHash`, `sevRank`; nests `unitId` |
| `toJobApi` | Public status only; error as `{ code, message }` |
| `toAdminUserView` | Email, role, counts, quota, status; **no** scans or code (AS-4) |

---

## 7. Examples

**Collection**
```json
{ "items": [ { "id": "scn_A1…", "title": "copy.c", "source": "snippet", "language": "c", "status": "completed",
               "degraded": false, "cached": false, "riskScore": 82,
               "issueCounts": { "critical": 0, "high": 1, "medium": 0, "low": 0, "suppressed": 0 },
               "createdAt": "2026-12-16T05:30:00Z", "completedAt": "2026-12-16T05:30:00Z" } ],
  "nextCursor": "eyJjIjoiMjAyNi0xMi0xNlQwNTozMDowMFoiLCJpIjoiNjc1ZjNjIn0" }
```

**Accepted job**
```json
HTTP/1.1 202 Accepted
Location: /api/v1/jobs/job_01JF6Q
{ "job": { "id": "job_01JF6Q", "scanId": "scn_B2…", "status": "queued", "acceptedFiles": 37,
           "skippedFiles": [ { "path": "logo.png", "reason": "EXTENSION_NOT_ALLOWED" } ] } }
```

**Rate limited**
```json
HTTP/1.1 429 Too Many Requests
Retry-After: 12
RateLimit-Limit: 10
RateLimit-Remaining: 0
RateLimit-Reset: 12
{ "error": { "code": "RATE_LIMITED", "message": "You're going a bit fast. Try again in 12 s.",
             "details": { "retryAfter": 12 }, "retryable": true, "requestId": "req_…" } }
```

---

## 8. Checks

| Check | Command |
|---|---|
| Responses validate against the contract (integration suite runs with the validator on) | `pnpm --filter gateway test:int` |
| No handler writes `res.json` / `res.send` directly | `pnpm --filter gateway lint` (rule `cs/use-respond`) |
| Mappers never leak internal fields (`userId`, `codeHash`, `sevRank`, `_id`) | `pnpm --filter gateway test:unit -- mappers` |
| Error catalogue ↔ `gateway.yaml` error codes in sync | `pnpm --filter gateway test:contract -- error-codes` |
