# Error Handling: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-09 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [API_SPECIFICATION §3](API_SPECIFICATION.md) · [LOGGING_MONITORING](LOGGING_MONITORING.md) · FR-SYS-02, FR-ANL-12, NFR-AVL-*, NFR-USE-03 |

---

## 1. Principles

| # | Principle |
|---|---|
| EH-1 | **One envelope** for every error from every service (FR-SYS-02). |
| EH-2 | **Stable machine codes** (`UPPER_SNAKE`) drive client behaviour; messages are for humans and may change. |
| EH-3 | **Say what happened and what to do next** in plain language (NFR-USE-03). |
| EH-4 | **Never leak internals**: no stack traces, SQL/Mongo errors, file paths or code in responses. |
| EH-5 | **Degrade before failing**: ML down → rules; Redis cache down → compute; SSE down → poll (AP-4). |
| EH-6 | **Retry only what is safe**: idempotent operations with backoff and jitter; never retry 4xx except 409/429 as documented. |
| EH-7 | **Every error is correlated** by `requestId` across logs, traces and the response. |
| EH-8 | **Expected errors are not incidents**: 4xx are logged at `info`/`warn`; 5xx at `error` with alerting. |

---

## 2. Error Envelope

```json
{
  "error": {
    "code": "ML_TIMEOUT",
    "message": "Analysis took too long. Please try again; large snippets may work better as an upload.",
    "details": { "timeoutMs": 15000 },
    "retryable": true,
    "requestId": "req_01JF5W3Q8M2Z",
    "docs": "https://<domain>/docs/errors#ML_TIMEOUT"
  }
}
```

| Field | Required | Notes |
|---|---|---|
| `code` | ✅ | From the catalogue (§3) |
| `message` | ✅ | User-safe; no internals |
| `details` | — | Structured, safe hints (limits, field errors, candidates) |
| `retryable` | ✅ | Whether the same request may succeed later |
| `requestId` | ✅ | Echo of `X-Request-Id` |
| `docs` | — | Link to the public error page |

Validation errors put field problems in `details.fields`:
```json
{ "fields": [ { "path": "options.policy", "issue": "invalid_enum", "expected": ["balanced", "precision", "recall"] } ] }
```

---

## 3. Error Code Catalogue

### 3.1 Client errors (4xx)

| Code | HTTP | Retryable | When | User message (default) | Client action |
|---|---|---|---|---|---|
| `VALIDATION_ERROR` | 400 | no | Schema failure | "Some fields are invalid." | Show field errors |
| `MALFORMED_JSON` | 400 | no | Unparseable body | "The request could not be read." | Report bug |
| `UNAUTHENTICATED` | 401 | no | Missing/invalid/expired token | "Please sign in again." | Redirect to login |
| `TOKEN_EXPIRED` | 401 | yes | Gateway JWT or stream token expired | (silent) | BFF re-mints and retries once |
| `TOKEN_REUSED` | 401 | no | Single-use token replayed | (silent) | Fetch a new stream token |
| `FORBIDDEN` | 403 | no | Role insufficient | "You don't have access to this." | Show 403 page |
| `ACCOUNT_DISABLED` | 403 | no | Denylisted user | "This account is disabled. Contact support." | Sign out |
| `NOT_FOUND` | 404 | no | Missing **or not owned** | "We couldn't find that." | Show 404 |
| `CONFLICT` | 409 | no | State conflict (e.g. cancel a finished job) | "This item changed. Refresh and try again." | Refetch |
| `IDEMPOTENCY_IN_PROGRESS` | 409 | yes | Same key still processing | (silent) | Retry after 1 s |
| `PAYLOAD_TOO_LARGE` | 413 | no | Snippet > limits | "Snippet too large (max 2,000 lines). Try uploading files instead." | Offer upload |
| `UPLOAD_TOO_LARGE` | 413 | no | Upload over limits | "Upload too large (max 10 MB zipped)." | — |
| `TOO_MANY_FILES` | 413 | no | > 50 files | "Too many files (max 50). Use a ZIP or a repository scan." | — |
| `UNSUPPORTED_LANGUAGE` | 422 | no | Language not supported | "Rust isn't supported yet. Supported: C, C++, Python, JavaScript." | Language picker |
| `LANGUAGE_AMBIGUOUS` | 422 | no | Low-confidence detection | "Please confirm the language." | Show candidates |
| `PARSE_ERROR` | 422 | no | Code can't be parsed | "We couldn't parse line 14. Check the syntax." | Jump to line |
| `ZIP_UNSAFE` | 422 | no | ZIP check failed | "This archive can't be processed: {reason}." | — |
| `NO_SUPPORTED_FILES` | 422 | no | Nothing to analyze | "No supported source files found." | — |
| `IDEMPOTENCY_KEY_REUSED` | 422 | no | Same key, different body | (developer error) | New key |
| `EXPLAIN_UNAVAILABLE` | 422 | no | Code not available / degraded scan | "Paste the code again to see explanations." | Open editor |
| `RATE_LIMITED` | 429 | yes | Rate limit | "You're going a bit fast. Try again in {n} s." | Wait `Retry-After` |
| `QUOTA_EXCEEDED` | 429 | yes (tomorrow) | Daily quota | "Daily limit reached. It resets at 00:00 UTC." | Show reset time |
| `GUEST_LIMIT_REACHED` | 429 | no | Guest limit | "Sign in to keep analyzing; it's free." | Sign-in CTA |

### 3.2 Server and dependency errors (5xx)

| Code | HTTP | Retryable | When | User message | Server action |
|---|---|---|---|---|---|
| `INTERNAL` | 500 | yes | Unhandled error | "Something went wrong on our side. Please try again." | Log `error` + alert on rate |
| `ML_UNAVAILABLE` | 503 | yes | Breaker open / ML down **and no fallback possible** (e.g. explain, search) | "AI models are temporarily unavailable." | Breaker metrics |
| `MODELS_NOT_READY` | 503 | yes | ML started but models not loaded | (as above) | Readiness fails |
| `ML_OVERLOADED` | 503 | yes | ML had no free inference slot before the request deadline ([MODEL_SERVING §4](../ml/MODEL_SERVING.md)) | (as `ML_UNAVAILABLE`) | Counts toward the Gateway breaker; snippet falls back to rules |
| `DEPENDENCY_UNAVAILABLE` | 503 | yes | MongoDB / Redis unreachable for a required operation | "Service temporarily unavailable." | Alert |
| `GITHUB_UNAVAILABLE` | 502 | yes | GitHub API failure | "GitHub isn't responding. We'll retry." | Job retry |
| `GITHUB_RATE_LIMITED` | 503 | yes | GitHub limit | "GitHub rate limit reached; resuming at {time}." | Delay job until reset |
| `ML_TIMEOUT` | 504 | yes | ML exceeded timeout | "Analysis took too long. Please try again." | Count timeouts |
| `UPSTREAM_TIMEOUT` | 504 | yes | Other upstream timeout | "The request timed out." | — |

### 3.3 Job failure codes (in job state and `failed` SSE event)

| Code | Meaning | Retry by system |
|---|---|---|
| `JOB_ML_FAILED` | ML batch failed after retries | Yes (3 attempts), then DLQ |
| `JOB_SOURCE_FAILED` | GitHub fetch or upload read failed | Yes |
| `JOB_SOURCE_GONE` | Upload expired / repo access revoked | No |
| `JOB_TIMEOUT` | Job exceeded max duration (30 min †) | No (user may retry) |
| `JOB_CANCELLED` | User cancelled | No |
| `JOB_INTERNAL` | Unexpected | Yes, then DLQ |

---

## 4. Implementation by Service

### 4.1 Gateway (Express 5)

```ts
// lib/errors.ts
export class AppError extends Error {
  constructor(public code: ErrorCode, public details?: Record<string, unknown>, public cause?: unknown) {
    super(code);
  }
}
export const CATALOG: Record<ErrorCode, { status: number; retryable: boolean; message: (d?: any) => string }> = { /* §3 */ };

// http/middleware/error.ts
export function errorHandler(err: unknown, req: Request, res: Response, _next: NextFunction) {
  const e = normalize(err);                         // ZodError → VALIDATION_ERROR; Mongo/Redis → DEPENDENCY_UNAVAILABLE; else INTERNAL
  const spec = CATALOG[e.code];
  const level = spec.status >= 500 ? "error" : spec.status === 429 ? "warn" : "info";
  req.log[level]({ err: e.cause ?? e, code: e.code }, "request_failed");   // stack only in logs
  span(req)?.recordException(e); span(req)?.setStatus({ code: spec.status >= 500 ? 2 : 0 });
  if (spec.status === 429 && e.details?.retryAfter) res.set("Retry-After", String(e.details.retryAfter));
  res.status(spec.status).json({ error: { code: e.code, message: spec.message(e.details),
    details: publicDetails(e), retryable: spec.retryable, requestId: req.id } });
}
```

- Express 5 forwards rejected promises from async handlers to `errorHandler`, so no wrapper is needed.
- `normalize` maps: `AppError("VALIDATION_ERROR")`, created only by the request `validate` middleware from its ZodError, → 400; any other `ZodError` (an internal parse of ML, database or job data) → `INTERNAL`, logged at `error` with stack; `SyntaxError` from the JSON parser → `MALFORMED_JSON`; `jose` errors → `UNAUTHENTICATED` / `TOKEN_EXPIRED`; Mongo `MongoServerSelectionError` / ioredis connection errors → `DEPENDENCY_UNAVAILABLE`; ML client errors → codes from §4.3.
- `process.on("unhandledRejection")` and `uncaughtException` log `fatal` and exit (the host restarts the process), instead of continuing in an unknown state.

### 4.2 Worker

| Situation | Handling |
|---|---|
| Retryable error inside a batch | Throw → BullMQ retries the job (attempts/backoff per queue); checkpoint ensures completed batches are skipped |
| Non-retryable error | Throw `UnrecoverableError` (BullMQ) → straight to failed; scan `status=failed`, `error={code,message}`; publish `failed` event |
| Per-file error in a batch | Record in `scan.files[i].error`; continue other files; scan completes with `skippedFiles` |
| Stalled job (worker crash) | BullMQ stalled-job detection re-queues; `maxStalledCount: 2` |
| Exhausted retries | Remains in the failed set (DLQ, 7 d); admin retry/discard (FR-ADM-02); alert when the DLQ holds > 10 jobs |

### 4.3 ML client error mapping (Gateway ← ML)

| ML response / condition | Gateway result |
|---|---|
| 400 / 413 / 422 with code | Pass the code through (re-wrapped with the Gateway request ID) |
| 503 `MODELS_NOT_READY` / `ML_OVERLOADED` | Snippet: fallback rules + `degraded`; explain/search: `ML_UNAVAILABLE` |
| Timeout | `ML_TIMEOUT` (snippet: **no** fallback, because a slow ML is not a down ML and timeouts usually mean a huge input) |
| Connection refused / breaker open | Snippet: fallback + `degraded`; others: `ML_UNAVAILABLE` |
| 500 | Retry (≤ 3, idempotent); then as connection failure |

### 4.4 ML service (FastAPI)

```python
class MLError(Exception):
    def __init__(self, code: str, status: int, message: str, details: dict | None = None, retryable=False): ...

@app.exception_handler(MLError)
async def ml_error(request, exc): return JSONResponse(status_code=exc.status, content=envelope(exc, request))

@app.exception_handler(RequestValidationError)
async def validation(request, exc): return JSONResponse(400, envelope(MLError("VALIDATION_ERROR", 400, "Invalid request", {"fields": simplify(exc.errors())}), request))

@app.exception_handler(Exception)
async def unhandled(request, exc):
    log.exception("unhandled", request_id=rid(request))     # stack in logs only
    return JSONResponse(500, envelope(MLError("INTERNAL", 500, "Internal error", retryable=True), request))
```

- Parse timeouts (tree-sitter on pathological input) → `PARSE_ERROR` with `details.reason="timeout"`.
- A model failing on one unit (e.g. ORT error) → that unit's model score is `null`; the ensemble re-normalizes weights over available models and the unit is flagged `partial: true`. If **all** models fail → rules-only for that unit.

### 4.5 Web (Next.js)

| Layer | Handling |
|---|---|
| Route segments | `error.tsx` per segment (dashboard, analyze, scans, admin) with a retry button; `not-found.tsx` for 404; `global-error.tsx` as last resort |
| Data fetching | TanStack Query `retry`: up to 2 for `retryable: true` and network errors; none for 4xx |
| BFF | `TOKEN_EXPIRED` from the Gateway → re-mint the JWT and retry once transparently |
| Mutations | Optimistic updates roll back on error and show a toast with the message and "Retry" |
| Forms | `VALIDATION_ERROR.details.fields` mapped to React Hook Form field errors |
| Analyze page | `PAYLOAD_TOO_LARGE` → inline banner with an "Upload instead" action; `PARSE_ERROR` → marker on the line + banner; `LANGUAGE_AMBIGUOUS` → language confirmation popover |
| Degraded results | Non-blocking yellow banner: "ML models unavailable; showing rule-based results only." |
| Rate/quota | Countdown from `Retry-After` / reset time; button disabled until then |
| Client crashes | Error boundary sends `POST /client-errors` (message, component stack, route, requestId; no code) |

---

## 5. Retry, Timeout and Backoff Policy

| Caller → Callee | Timeout | Retries | Backoff | Conditions |
|---|---|---|---|---|
| Browser → BFF | 30 s | 0–2 (Query) | 1 s, 2 s | Network errors, `retryable` |
| BFF → Gateway | 20 s | 1 | immediate | `TOKEN_EXPIRED` only |
| Gateway → ML (sync) | 15 s | 3 | 200 ms × 2ⁿ + jitter | Connect error, 502/503/504 (not timeout) |
| Worker → ML (batch) | 60 s | via job attempts (3) | 2 s × 2ⁿ | Any retryable |
| Gateway → MongoDB | 5 s (server selection) | driver retryable reads/writes | driver | Transient |
| Gateway → Redis | 2 s command | ioredis reconnect | 50 ms × n, max 2 s | Connection |
| Worker → GitHub | 10 s | 3 | Respect `Retry-After` / reset header | 5xx, secondary rate limits |
| SSE client | — | reconnect | 1 s, 2 s, 4 s, then poll | Disconnect |

**Retry budget:** at most 3 attempts end to end per layer; no layer retries an error that a lower layer already retried to exhaustion (prevents retry storms).

---

## 6. Graceful Degradation Matrix

Operator detection and recovery steps for each failure: [FAILURE_HANDLING](../operations/FAILURE_HANDLING.md).

| Failure | User impact | Behaviour |
|---|---|---|
| ML down | Partial | Rules-only snippet results (`degraded`); jobs wait and retry; explain/search show "temporarily unavailable" |
| ML slow | Slower | Timeouts → `ML_TIMEOUT`; breaker opens if sustained |
| Redis down | Slower, some features off | Cache bypassed; rate limiting **fails closed for guests**, open for signed-in users (logged); jobs and SSE unavailable (uploads/repo scans return `DEPENDENCY_UNAVAILABLE`); sessions fall back to MongoDB |
| MongoDB down | Major | Read-only features fail with `DEPENDENCY_UNAVAILABLE`; guest snippet analysis still works (no persistence) |
| GitHub down | Integration only | Repo/PR jobs delayed and retried; UI shows the status |
| Google down | New sign-ins blocked | Existing sessions keep working |
| Web down | Full outage | Uptime monitor alerts; status message on host |
| SSE blocked | None visible | Polling fallback |

---

## 7. Logging of Errors

| Status class | Log level | Alerting |
|---|---|---|
| 4xx (except 401/403/429) | `info` | No |
| 401 / 403 | `warn` | Spike alert (possible attack) |
| 429 | `warn` | Spike alert |
| 5xx | `error` with stack | Rate alert (> 5% for 10 min) |
| Fatal (process exit) | `fatal` | Immediate alert |

Each log record includes `requestId`, `traceId`, `code`, `route`, `userHash` (if any), and **never** request bodies or code.

---

## 8. Testing Error Paths

- Unit tests for `normalize()` mappings and every catalogue entry's status/retryable.
- Contract tests: the ML error envelope matches the Gateway expectation.
- Integration: stop the ML container → snippet returns `degraded: true` (QAS-3).
- Integration: kill the worker mid-job → job resumes without duplicate issues.
- E2E: oversize snippet, parse error, rate limit and quota messages render correctly.
- Chaos (manual, pre-release): Redis down, Mongo down, GitHub 5xx (mocked).
