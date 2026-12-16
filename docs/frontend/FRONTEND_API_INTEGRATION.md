# Frontend API Integration: CodeSentinel AI (Web)

| Field | Value |
|---|---|
| Document ID | FE-05 |
| Version | 1.0 (Draft) |
| Owner | DA-FE · DA-BE (BFF allow-list review) |
| Date | 2026-12-16 |
| Related | [API_SPECIFICATION](../architecture/API_SPECIFICATION.md) · [API_CONTRACTS](../architecture/API_CONTRACTS.md) · [ERROR_HANDLING](../architecture/ERROR_HANDLING.md) · [AUTHENTICATION §4–§5](../architecture/AUTHENTICATION.md) · [STATE_MANAGEMENT](STATE_MANAGEMENT.md) · [ADR-0008](../architecture/ADR/0008-live-progress-sse.md) |

---

## 1. Integration Paths

| Path | Caller | Transport | Auth | Used for |
|---|---|---|---|---|
| **P1 Server → Gateway** | Server Components, route handlers | `fetch` (Node) | Gateway JWT minted per request (5 min) | First render data |
| **P2 Browser → BFF → Gateway** | Client components (TanStack Query) | `fetch` to `/api/bff/*` | Session cookie → JWT added by BFF | All other reads and mutations |
| **P3 Browser → Gateway (SSE)** | `useJobStream` | `EventSource` | Stream token `st_…` (60 s, single use) | Job progress |
| **P4 Browser → Gateway (upload)** | Upload dropzone | `XMLHttpRequest` multipart (for progress events) | Upload token (5 min, single use) | Files / ZIP |
| **P5 Browser → Gateway (AI stream)** | `useAssistStream` | `fetch` POST + streamed `text/event-stream` body | Assist stream token (proposed, §5.4) | AI explanations, fixes, chat |
| **P6 Browser → Better Auth** | Auth client | `fetch` `/api/auth/*` | Cookies | Sign-in/out, session |

The browser never holds a Gateway JWT (FS-1). P3–P5 bypass the web host so streams and large bodies are not limited by it (ADR-0008, C-TEC-11).

---

## 2. Typed Clients

Types are generated from `packages/contracts/gateway.yaml` with **openapi-typescript** into `lib/gateway/types.gen.ts` (CI fails if stale).

```ts
// lib/gateway/client.ts (sketch): one implementation, two transports
type Paths = import("./types.gen").paths;
export function createGatewayClient(transport: Transport) {
  return {
    get: <P extends GetPaths>(path: P, opts?: ReqOpts<P>) => transport.request<Res<P, "get">>("GET", path, opts),
    post: <P extends PostPaths>(path: P, body: Body<P, "post">, opts?: ReqOpts<P>) => transport.request("POST", path, { ...opts, body }),
    // put, patch, delete …
  };
}
export const gatewayServer = createGatewayClient(serverTransport);  // P1: base GATEWAY_URL, mints JWT
export const bff = createGatewayClient(bffTransport);               // P2: base /api/bff
```

| Transport | Base | Adds | Timeout |
|---|---|---|---|
| `serverTransport` | `GATEWAY_URL/api/v1` | `Authorization`, `X-Request-Id`, `traceparent`; `cache: "no-store"` | 10 s |
| `bffTransport` | `/api/bff` | `X-Request-Id` (generated per call), `Idempotency-Key` when `opts.idempotent` | 20 s (25 s for `POST /analyze`) |

Both parse the error envelope into `ApiError` (§6) and support `AbortSignal` (TanStack Query passes one, so leaving a page cancels in-flight reads).

### 2.1 Feature hooks

Each feature exposes hooks that wrap the client; components never call `bff` directly.

| Hook | Endpoint(s) | Notes |
|---|---|---|
| `useMe()`, `useConfig()` | `GET /me`, `GET /config` | Long `staleTime` |
| `useAnalyze()` | `POST /analyze` | Mutation; idempotency key per click; guest flag on `/demo` |
| `useScan(id)`, `useScanIssues(id, f)`, `useScanCode(id)` | `GET /scans/{id}`, `/issues`, `/code` | Issues: infinite query by cursor |
| `useReevaluate(id)` | `POST /scans/{id}/reevaluate` | Background persist of policy |
| `useScanDiff(id)`, `useRescan(id)` | `GET /diff`, `POST /rescan` | R2 |
| `useDeleteScan()` | `DELETE /scans/{id}` | Optimistic |
| `useExplain(issueId, models)` | `POST /issues/{id}/explain` | Cached by key; IG may take seconds (progress UI) |
| `useFeedback(issueId)` | `PUT`/`DELETE /issues/{id}/feedback` | Optimistic + undo |
| `useDashboard(f)`, `useTrends(range)`, `useWeaknesses()` | Dashboard, trends, insights | |
| `usePreferences()`, `useUpdatePreferences()` | `GET`/`PATCH /preferences` | |
| `useHistory(f)` | `GET /scans` | Infinite query |
| `useCreateRepoScan()`, `useRepos()`, `useBranches(id)`, `useUpdateRepo(id)` | Repo endpoints | R2 |
| `useUpload()` | `POST /uploads/token` → P4 | R2 |
| `useJobStream(jobId)`, `useCancelJob()` | Stream token → P3; `POST /jobs/{id}/cancel` | R2 |
| `useExport(scanId, format)` | `GET /scans/{id}/export` | Download via BFF stream (§4) |
| `useSimilar()` | `POST /search/similar` | R3 flag |
| `useAssistExplain(issueId)`, `useAssistConsent()`, `useAssistFeedback()` | `/assist/*` | R2 flag `assist` |
| `useAdmin*()` | `/admin/*` | Admin pages only |

---

## 3. The BFF (`app/api/bff/[...path]/route.ts`)

### 3.1 Allow-list

Entries are `{ method, pattern, access }`; anything else returns `403 FORBIDDEN` without contacting the Gateway.

| Method | Pattern | Access |
|---|---|---|
| GET | `/me`, `/config` | user / guest (`/config`) |
| POST | `/analyze` | user, or guest with `?guest=true` |
| GET | `/scans`, `/scans/:id`, `/scans/:id/{issues,code,diff,export}` | user |
| POST | `/scans/:id/{reevaluate,rescan}` | user |
| DELETE | `/scans/:id` | user |
| POST | `/issues/:id/explain` | user |
| PUT, DELETE | `/issues/:id/feedback` | user |
| GET | `/dashboard/summary`, `/history/trends`, `/insights/weaknesses` | user |
| GET, PATCH | `/preferences` | user |
| POST | `/jobs`, `/jobs/:id/{cancel,stream-token}`, `/uploads/token` | user |
| GET | `/jobs/:id` | user |
| POST | `/search/similar` | user |
| GET | `/integrations/github/install-url`, `/repos`, `/repos/:id/branches` | user |
| PATCH | `/repos/:id` | user |
| DELETE | `/account`, `/account/stored-code` | user |
| POST | `/client-errors` | guest/user |
| PUT | `/assist/consent`, `/assist/interactions/:id/feedback` | user |
| POST | `/assist/stream-token` (proposed), `/assist/summary` | user |
| GET, POST, PATCH, DELETE | `/admin/**` | admin (role checked in BFF **and** Gateway) |

Not proxied: `/jobs/:id/events` (P3), `/uploads` (P4), streamed `/assist/*` (P5), `/webhooks/*`, `/healthz`, `/metrics`.

### 3.2 Behaviour

| Concern | Rule |
|---|---|
| Session | `auth.api.getSession()`; none → guest (only guest entries allowed) |
| Token | `mintGatewayToken(session)`, memoized per request; retried once if the Gateway says `TOKEN_EXPIRED` |
| Headers forwarded | `Content-Type`, `Accept`, `Idempotency-Key`, `X-Request-Id`; adds `Authorization`, `traceparent`, `X-Forwarded-For` |
| Headers stripped | `Cookie`, `Host`, any `Authorization` from the browser |
| Body | ≤ 256 KB JSON; larger → 413 before forwarding |
| Responses | Streamed back unchanged (status, body, `RateLimit-*`, `Retry-After`, `Content-Disposition` for exports) |
| Timeouts | 20 s (25 s for analyze); timeout → `UPSTREAM_TIMEOUT` envelope |
| Logging | Method, route pattern, status, duration, request ID; never bodies |

---

## 4. Request Conventions

| Convention | Implementation |
|---|---|
| Request ID | `crypto.randomUUID()`-based `req_…` per call; shown in error UI as "Reference" |
| Idempotency | `POST /analyze`, `/jobs`, `/uploads`: key generated **once per user intent** (per click), reused on automatic retries, discarded after success |
| Double submit | Buttons disable while a mutation is pending; Ctrl/⌘+Enter ignored while pending |
| Pagination | Infinite queries with `nextCursor`; "Load more" button plus auto-load near the end of virtual lists |
| Downloads | Exports fetched through the BFF as a stream, saved with the filename from `Content-Disposition`; PDF shows a progress toast |
| Caching headers | Responses are `no-store`; the browser cache is not used for API data |
| Case | Gateway JSON is camelCase; no conversion in the frontend |
| Dates | ISO strings parsed with `Intl.DateTimeFormat` in the user's locale; relative times ("3 min ago") via a small helper |

---

## 5. Streaming and Uploads

### 5.1 Job progress (P3)

```ts
// lib/stream/job-stream.ts (sketch)
async function connect(jobId: string, lastSeq: number) {
  const { streamToken } = await bff.post(`/jobs/${jobId}/stream-token`, {});
  const url = `${GATEWAY_PUBLIC_URL}/api/v1/jobs/${jobId}/events?st=${streamToken}`;
  const es = new EventSource(url);             // Last-Event-ID is sent automatically on native reconnect,
  // …but tokens are single-use, so we close on error and reconnect ourselves with a fresh token.
}
```

### 5.2 Transport state machine

| From | Event | To | Action |
|---|---|---|---|
| IDLE | start | CONNECTING | Fetch token, open `EventSource` |
| CONNECTING | `open` | STREAMING | — |
| STREAMING | terminal event | DONE | Close, invalidate caches |
| STREAMING | `error` or 20 s with no event/heartbeat | RECONNECTING | Close; backoff 1 s, 2 s, 4 s; new token each time; pass `lastSeq` (Gateway replays from state hash) |
| RECONNECTING | 2 consecutive failures | POLLING | `GET /jobs/{id}` every 2 s; show "Live updates paused, refreshing every 2 s" |
| POLLING | every 60 s | CONNECTING (probe) | Try SSE again; on success go back to STREAMING |
| any | tab hidden > 5 min | PAUSED | Close stream; on visible → CONNECTING (state event catches up) |

### 5.3 Uploads (P4)

1. Validate client-side: ≤ 50 files or 1 ZIP, ≤ 10 MB, allowed extensions (from `/config`), so users get instant feedback (server re-validates).
2. `POST /uploads/token` via BFF → `{ uploadToken, expiresAt }`.
3. `XMLHttpRequest` `POST ${GATEWAY_PUBLIC_URL}/api/v1/uploads` with `Authorization: Upload <token>` (header per contract), `Idempotency-Key`, multipart body; progress bar from `upload.onprogress`.
4. Response `202 { job: { id, scanId, status, acceptedFiles, skippedFiles[] } }` → show skipped files (if any) in a toast with details, then navigate to `/scans/{scanId}` (progress view).
5. Errors (`ZIP_UNSAFE`, `UPLOAD_TOO_LARGE`, `TOO_MANY_FILES`, `NO_SUPPORTED_FILES`) shown inline in the dropzone with the reason.

### 5.4 AI streams (P5): proposal, OQ-30

The AI endpoints in [AI_SYSTEM_DESIGN §8](../ai/AI_SYSTEM_DESIGN.md) are `POST` requests that answer with an SSE body. `EventSource` cannot send `POST`, and streaming through the web host may be buffered or time-limited (the same reason ADR-0008 sends job streams directly to the Gateway). Proposed design:

| Step | Detail |
|---|---|
| 1 | `POST /assist/stream-token` via BFF with `{ scope: "explain" \| "fix" \| "chat", targetId }` → single-use token (60 s) bound to user, scope and target |
| 2 | `fetch(POST ${GATEWAY_PUBLIC_URL}/api/v1/assist/explain, { headers: { Authorization: "Stream <token>" }, body })` |
| 3 | Parse the streamed body with an SSE line parser (`lib/stream/sse-parse.ts`, no dependency) → events `delta`, `citation`, `final`, `fallback`, `error` |
| 4 | Abort with `AbortController` when the drawer closes |
| Fallback | If streaming fails, call the same endpoint through the BFF with `Accept: application/json` for a non-streamed answer |

This adds one endpoint to `gateway.yaml` and a token scope in the Gateway; it needs DA-BE + DA-AI agreement and owner approval (OQ-30) before T-AI-004 is implemented.

---

## 6. Error Handling

### 6.1 `ApiError`

```ts
class ApiError extends Error {
  constructor(public status: number, public code: ErrorCode, message: string,
              public retryable: boolean, public requestId?: string, public details?: unknown) { super(message); }
}
```

Network failures map to `code: "NETWORK"` (retryable); BFF timeouts to `UPSTREAM_TIMEOUT`.

### 6.2 Code → UI behaviour

| Code(s) | UI behaviour | Where |
|---|---|---|
| `VALIDATION_ERROR` | Field errors in forms; generic banner otherwise | Inline |
| `UNAUTHENTICATED`, `TOKEN_EXPIRED` (after BFF retry) | "Session expired" dialog → sign in → return | Global |
| `ACCOUNT_DISABLED` | Sign out → `/login?error=account_disabled` | Global |
| `FORBIDDEN` | 403 page ("You don't have access to this.") | Route boundary |
| `NOT_FOUND` | Segment `not-found.tsx` | Route boundary |
| `PAYLOAD_TOO_LARGE` | Inline under editor + "Upload files instead" button | Analyze |
| `UNSUPPORTED_LANGUAGE`, `LANGUAGE_AMBIGUOUS` | Language picker opens with candidates | Analyze |
| `PARSE_ERROR` | Marker at `details.line`, "Jump to line" | Editor |
| `ZIP_UNSAFE`, `UPLOAD_TOO_LARGE`, `TOO_MANY_FILES`, `NO_SUPPORTED_FILES` | Dropzone error with reason | Upload |
| `RATE_LIMITED` | Toast with countdown from `Retry-After`; Analyze button disabled until then | Global |
| `QUOTA_EXCEEDED` | Banner with reset time (00:00 UTC in local time) | Analyze |
| `GUEST_LIMIT_REACHED` | Sign-in card replaces Analyze | Demo |
| `EXPLAIN_UNAVAILABLE` | "Paste the code again to see explanations" + open editor | Issue drawer |
| `AI_CONSENT_REQUIRED` | Consent dialog (per provider) | Issue drawer |
| `AI_BUDGET_EXCEEDED`, `AI_UNAVAILABLE`, `AI_OUTPUT_REJECTED` | Show deterministic explanation with a note | Issue drawer |
| `ML_UNAVAILABLE`, `MODELS_NOT_READY` | Degraded notice; retry button | Context |
| `ML_TIMEOUT`, `UPSTREAM_TIMEOUT`, `INTERNAL`, `DEPENDENCY_UNAVAILABLE`, `NETWORK` | Error panel "Something went wrong… Try again" + Reference ID | Context |
| `IDEMPOTENCY_IN_PROGRESS` | Silent retry after 1 s (max 5) | Transport |
| `CONFLICT` | "This item changed. Refresh" + refetch | Context |

The user-facing text comes from the error envelope's `message` (already plain language, NFR-USE-03); the UI adds only the action. Degraded scan results are **not errors**: `degraded: true` renders the `DegradedBanner` with results.

### 6.3 Retries

| Layer | Retries |
|---|---|
| TanStack Query reads | ≤ 2 for `retryable` errors, exponential 500 ms → 2 s |
| Mutations | 0 automatic (except `IDEMPOTENCY_IN_PROGRESS`, and network errors on idempotent requests with the same key: 1) |
| BFF | 1 on `TOKEN_EXPIRED` after re-minting |
| Streams | §5.2 |

---

## 7. Mocking and Contract Safety

| Tool | Use |
|---|---|
| MSW handlers generated from `gateway.yaml` examples | Component tests and `pnpm dev:mock` (frontend without backend) |
| Contract drift check | Generated types + handlers rebuilt in CI; a diff fails the build |
| Scenario fixtures | `test/fixtures/scans/*.json` (degraded, 1,000 issues, all policies, Python experimental label) built from contract examples |

Frontend work can start as soon as the contract PR merges (D-006).

---

## 8. Security Checklist

- [ ] No Gateway JWT or session secret in client bundles (bundle grep in CI for `eyJ` and env names)
- [ ] BFF allow-list unit-tested; unknown paths return 403 without upstream calls
- [ ] Stream/upload tokens fetched just-in-time, never logged or stored
- [ ] `connect-src` CSP includes only self and the Gateway origin
- [ ] Exports and downloads use `Content-Disposition` filenames sanitized before saving
- [ ] `client-errors` payloads strip URLs' query strings and never include code

---

## 9. Tests

| Test | Tool |
|---|---|
| BFF allow-list, header stripping, token retry | Vitest (route handler tests) |
| Error code → UI mapping for every row in §6.2 | Vitest + MSW |
| Upload validation and progress | Vitest + Playwright |
| Job stream state machine (drops, polling fallback, probe back to SSE) | Vitest with fake EventSource + Playwright against compose |
| SSE line parser (partial chunks, multi-line `data:`) | Vitest |
| E2E analyze flow with real services | Playwright (T-QA-002) |
