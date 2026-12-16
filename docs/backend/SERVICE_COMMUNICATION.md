# Service Communication: Gateway ↔ FastAPI ML and Gateway ↔ Frontend

| Field | Value |
|---|---|
| Document ID | BE-06 |
| Version | 1.0 (Draft) |
| Owner | DA-BE · DA-ML (ML side) · DA-FE (frontend side) |
| Date | 2026-12-16 |
| Related | [API_CONTRACTS](../architecture/API_CONTRACTS.md) (channel catalogue, versioning) · [FRONTEND_API_INTEGRATION](../frontend/FRONTEND_API_INTEGRATION.md) (frontend side) · [ERROR_HANDLING §4.3, §5](../architecture/ERROR_HANDLING.md) · [SYSTEM_DESIGN §4.7–§4.8](../architecture/SYSTEM_DESIGN.md) |

[API_CONTRACTS](../architecture/API_CONTRACTS.md) lists every channel and its contract. This document specifies the **Gateway's implementation** of the two channels it sits in the middle of: frontend → Gateway, and Gateway → FastAPI ML.

```mermaid
flowchart LR
    B[Browser] -- cookie --> W[Web BFF / RSC]
    W -- "Bearer JWT · JSON camelCase" --> API[Gateway API]
    B -- "stream / upload token" --> API
    API -- "service JWT · JSON snake_case" --> ML[FastAPI ML]
    API -- BullMQ --> WK[Gateway Worker]
    WK -- "service JWT" --> ML
    WK -- "pub/sub events" --> API
    API -- SSE --> B
```

---

## 1. Frontend → Gateway

### 1.1 Inbound channels

| Channel | From | Path(s) | Auth | Body | Notes |
|---|---|---|---|---|---|
| F1 REST | Web server (BFF, RSC) | `/api/v1/*` | Bearer JWT | JSON ≤ 256 KB | All normal reads/writes |
| F2 SSE | Browser | `GET /api/v1/jobs/:id/events?st=` | Stream token | — | Job progress |
| F3 Upload | Browser | `POST /api/v1/uploads` | `Authorization: Upload …` | multipart ≤ 10 MB | Files / ZIP |
| F4 AI stream (proposed, OQ-30) | Browser | `POST /api/v1/assist/explain` etc. | `Authorization: Stream …` | JSON | Streamed SSE body |

### 1.2 CORS (F2–F4 only; F1 is server-to-server)

| Setting | Value |
|---|---|
| `Access-Control-Allow-Origin` | Exactly `PUBLIC_WEB_URL` (no wildcard) |
| Methods | `GET, POST, OPTIONS` on F2–F4 routes only |
| Headers | `Authorization, Content-Type, Idempotency-Key, X-Request-Id, Last-Event-ID` |
| Credentials | `false` (tokens, not cookies) |
| Preflight cache | `Access-Control-Max-Age: 600` |

### 1.3 Headers the Gateway reads and writes

| Header | In | Out |
|---|---|---|
| `X-Request-Id` | Accepted if valid (≤ 64 chars, `[A-Za-z0-9_-]`), else generated | Always echoed |
| `traceparent` | Continued | — |
| `Idempotency-Key` | UUID v4 on creating POSTs | — |
| `Last-Event-ID` | SSE resume | — |
| `RateLimit-Limit/Remaining/Reset`, `Retry-After` | — | On limited routes / 429 |
| `Cache-Control: no-store` | — | All API responses |

### 1.4 Gateway → browser SSE (broker)

```ts
// modules/sse/broker.ts (sketch)
export function attach(ctx: Ctx, jobId: string, res: Response, lastEventId?: number) {
  res.writeHead(200, { "Content-Type": "text/event-stream", "Cache-Control": "no-cache, no-transform",
                       "X-Accel-Buffering": "no", "Referrer-Policy": "no-referrer", Connection: "keep-alive" });
  res.write("retry: 3000\n\n");
  const state = await jobState.get(jobId);                       // cs:job:{id}:state
  send(res, { seq: state.seq, type: "state", data: publicState(state) });
  if (isTerminal(state.status)) return res.end();
  subscribers.add(jobId, res, lastEventId ?? state.seq);          // one Redis PSUBSCRIBE cs:job:*:ev per process
  const hb = setInterval(() => res.write(": ping\n\n"), 15_000);
  res.on("close", () => { clearInterval(hb); subscribers.remove(jobId, res); });
}
```

| Rule | Detail |
|---|---|
| S-1 | First event is always `state` (catch-up); events with `seq ≤ lastEventId` are skipped |
| S-2 | Terminal events (`completed`, `failed`, `cancelled`) end the stream |
| S-3 | Max stream lifetime 30 min; the client reconnects with a new token |
| S-4 | Max 3 concurrent streams per user; the oldest is closed with `retry` |
| S-5 | `internal` fields of events are never written to the browser |

---

## 2. Gateway → FastAPI ML

### 2.1 Client interface

All ML calls go through one interface so tests can swap in a fake and the transport rules live in one place.

```ts
// clients/ml.ts (sketch)
export interface MlClient {
  analyze(req: AnalyzeReq, o: CallOpts): Promise<MlAnalyzeResult>;          // POST /v1/analyze
  analyzeBatch(req: BatchReq, o: CallOpts): Promise<MlBatchResult>;         // POST /v1/analyze/batch
  segment(req: SegmentReq, o: CallOpts): Promise<MlSegmentResult>;          // POST /v1/segment
  explain(req: ExplainReq, o: CallOpts): Promise<MlExplainResult>;          // POST /v1/explain
  verifyPatch(req: VerifyReq, o: CallOpts): Promise<MlVerifyResult>;        // POST /v1/verify-patch
  embedText(req: EmbedReq, o: CallOpts): Promise<MlEmbedResult>;           // POST /v1/embed/text
  models(o?: CallOpts): Promise<MlModels>;                                  // GET /v1/models
  ready(): Promise<boolean>;                                                // GET /readyz
}
type CallOpts = { ctx: Ctx; timeoutMs?: number; signal?: AbortSignal };
```

### 2.2 Transport

| Setting | Value |
|---|---|
| Base | `ML_URL` (private network; e.g. `http://ml.internal:8000`) |
| Pool | undici `Pool`: 16 connections, keep-alive 30 s, `headersTimeout` = call timeout |
| Headers | `Authorization: Bearer <service JWT>` ([AUTHENTICATION_FLOW §5.1](AUTHENTICATION_FLOW.md)), `X-Request-Id`, `traceparent`, `Content-Type: application/json` |
| Case conversion | Request: camelCase → snake_case; response: snake_case → camelCase, done once in `clients/ml-codec.ts` (deep key mapping, no value changes) |
| Response validation | Every ML response is parsed with a Zod schema generated from `ml.yaml`; a mismatch ⇒ `INTERNAL` + metric `ml_contract_violation_total` (never pass unvalidated data on) |
| Body limits | Snippet ≤ 200 KB; batch ≤ 64 units / 512 KB per call (planner keeps under) |

### 2.3 Timeouts, retries, breaker

| Call | Timeout | Retries | Breaker |
|---|---|---|---|
| `analyze` (API) | 15 s | ≤ 3 on connect error / 502 / 503 / 504, backoff 200 ms × 2ⁿ + jitter, **only while the request budget remains** | Shared breaker `ml` |
| `analyzeBatch` (Worker) | 60 s | None in client; job attempts handle it | Shared |
| `segment` | 10 s | 1 | Shared |
| `explain` | 20 s | 0 | Separate breaker `ml-explain` (IG can be slow without meaning ML is down) |
| `verifyPatch` | 15 s | 0 | Shared |
| `embedText` | 30 s | 1 | Shared |
| `models` | 2 s | 2 | Bypasses breaker; result cached 60 s (`cs:ml:modelset`) and in process |

Breaker (opossum): opens after 5 consecutive failures or ≥ 50% errors over 30 s with ≥ 10 calls; half-open after 30 s; state exported as `ml_breaker_state`. Timeouts **do not** count as "down" for the snippet fallback decision (BR-1.6), but do count toward the breaker.

### 2.4 Error mapping (ML → Gateway)

| ML result | Gateway behaviour |
|---|---|
| 400 `VALIDATION_ERROR` | `INTERNAL` (the Gateway sent a bad request: a bug) + log |
| 413 `PAYLOAD_TOO_LARGE`, 422 `UNSUPPORTED_LANGUAGE` / `LANGUAGE_AMBIGUOUS` / `PARSE_ERROR` | Pass code and `details` through with the Gateway's request ID |
| 503 `MODELS_NOT_READY` / `ML_OVERLOADED` / connection refused / breaker open | Snippet: fallback rules + `degraded`; others: `ML_UNAVAILABLE` |
| Timeout | `ML_TIMEOUT` |
| 500 | Retry per §2.3, then as unavailable |
| 401 | `INTERNAL` + alert `MlAuthFailing` (key mismatch) |

### 2.5 Version coupling

| Rule | Detail |
|---|---|
| V-1 | Every ML response carries `model_set`; the Gateway stores it on scans and uses it in cache keys |
| V-2 | Deploy order: ML first (accepts old and new requests), then Gateway ([API_CONTRACTS §7](../architecture/API_CONTRACTS.md)) |
| V-3 | When `/v1/models` reports a new `model_set`, the Gateway refreshes its cached value within 60 s; old cache entries simply stop matching |

### 2.6 Worker batching

`workers/analysis.ts` plans batches (≤ 32 units or ≤ 512 KB), calls `analyzeBatch`, and handles per-file `error` entries without failing the batch ([SYSTEM_DESIGN §5.3](../architecture/SYSTEM_DESIGN.md)). Concurrency per worker process: 2 jobs × 1 in-flight ML call each, so ML sees at most 2 batch calls per worker process.

---

## 3. API ↔ Worker

| Direction | Mechanism | Contract |
|---|---|---|
| API → Worker | BullMQ `queue.add(name, data, { jobId: idempotencyKey, attempts, backoff, removeOnComplete, removeOnFail })` | [API_CONTRACTS §4](../architecture/API_CONTRACTS.md) |
| Worker → API | `PUBLISH cs:job:{id}:ev` + `HSET cs:job:{id}:state` | [API_CONTRACTS §5](../architecture/API_CONTRACTS.md) |
| API → Worker (cancel) | `SET cs:job:{id}:cancel 1 EX 3600` | [REDIS_DESIGN §4.5](../architecture/REDIS_DESIGN.md) |

Producers live in `modules/jobs/producers.ts`; event publishing in `modules/jobs/events.ts`. No other code touches queues or channels.

---

## 4. Other Outbound Calls (summary)

| Target | Client | Rules |
|---|---|---|
| GitHub | `clients/github.ts` (Octokit with App auth) | 10 s timeout; respect `Retry-After` / reset; map failures to `GITHUB_UNAVAILABLE` / `GITHUB_RATE_LIMITED` |
| Anthropic, Voyage (via Atlas) | `clients/llm/*`, `clients/embed/*` | Only from `modules/assist`; consent + budget checks first ([AI_SYSTEM_DESIGN](../ai/AI_SYSTEM_DESIGN.md), [MODEL_FALLBACK](../ai/MODEL_FALLBACK.md)) |
| Web internal routes | `clients/web-internal.ts` | HMAC-signed ([AUTHENTICATION_FLOW §5.2](AUTHENTICATION_FLOW.md)); 5 s timeout; 3 retries (idempotent) |

---

## 5. Local Run and Debugging

| Goal | Command |
|---|---|
| Start everything | `docker compose -f infra/docker-compose.yml up` (web :3000, gateway :8080, worker, ml :8000 private network, mongo, redis) |
| Gateway against a local ML outside Docker | `ML_URL=http://localhost:8000 pnpm --filter gateway dev` and `cd apps/ml && uv run fastapi dev app/main.py --port 8000` |
| Call ML directly (dev only) | `curl -s -H "Authorization: Bearer $(pnpm -s --filter gateway dev:ml-token)" -H 'content-type: application/json' -d '{"code":"int f(){return 0;}","language":"c"}' localhost:8000/v1/analyze` |
| Run the Gateway with the fake ML client | `ML_CLIENT=fake pnpm --filter gateway dev` (fixture responses from `test/fixtures/ml/`) |
| Watch job events | `redis-cli PSUBSCRIBE 'cs:job:*:ev'` |
| Contract tests (both sides) | `pnpm --filter gateway test:contract` · `cd apps/ml && uv run pytest tests/contract` |
| Simulate ML outage | `docker compose -f infra/docker-compose.yml stop ml` → analyze returns `degraded: true` |

---

## 6. Tests

| Test | Where |
|---|---|
| `MlClient` codec round-trip (snake ↔ camel), Zod response validation, error mapping table §2.4 | `test/unit/ml-client.spec.ts` |
| Breaker opens/closes; snippet fallback on open; timeout ⇒ `ML_TIMEOUT` | `test/integration/ml-resilience.spec.ts` (fake ML server) |
| Consumer contract: recorded ML responses parse | `test/contract/ml-consumer.spec.ts` |
| SSE: catch-up, resume by `Last-Event-ID`, heartbeat, terminal close, per-user stream cap | `test/integration/sse.spec.ts` |
| CORS only on F2–F4 with the exact origin | `test/integration/cors.spec.ts` |
