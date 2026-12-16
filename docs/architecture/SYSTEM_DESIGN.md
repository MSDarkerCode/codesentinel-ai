# System Design: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-03 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [ARCHITECTURE](ARCHITECTURE.md) · [DATABASE_SCHEMA](DATABASE_SCHEMA.md) · [API_SPECIFICATION](API_SPECIFICATION.md) · [DATA_FLOW](DATA_FLOW.md) |

---

## 1. Scope

- **High-level design (HLD):** §2, the service decomposition and the main pipeline.
- **Low-level design (LLD):** §3–§10, the internals of each service: modules, interfaces, algorithms, configuration.

Code in this document is **illustrative** (TypeScript / Python sketches). It fixes names and contracts, not final implementations.

---

## 2. High-Level Design

### 2.1 Decomposition

| Service | Style | Scales by | State |
|---|---|---|---|
| Web | SSR + client islands, BFF | Requests (serverless) | Identity in MongoDB/Redis via Better Auth |
| Gateway API | Layered REST service | Requests (replicas) | None in process |
| Gateway Worker | Queue consumer | Queue depth (replicas, concurrency) | None in process |
| ML | Stateless compute API | CPU (replicas, workers) | Read-only model files |

### 2.2 Analysis pipeline (end to end)

```
Input ─► Normalize ─► Hash ─► Cache? ──hit──────────────────────────────► Personalize ─► Persist ─► Respond
                               │miss
                               ▼
                       ML: Detect language ─► Parse (tree-sitter) ─► Segment into units
                               ─► Rules ─► Features ─► CodeBERT / XGBoost / GBM
                               ─► Calibrate ─► Ensemble ─► Risk score ─► (Embeddings: async)
                               ▼
                       Gateway: cache result ─► Personalize (suppression, min severity, policy) ─► Persist ─► Respond
```

**Personalization happens after caching.** The cache holds the user-independent ML result; per-user filters are applied on every response. One cache entry can therefore serve every user who submits the same code.

---

## 3. Web Service (LLD)

> Detailed frontend specifications live in [`docs/frontend/`](../frontend/FRONTEND_ARCHITECTURE.md). Where they refine this section (for example nested scan-tab routes and settings sub-pages in [ROUTING_SPECIFICATION](../frontend/ROUTING_SPECIFICATION.md)), the frontend documents are authoritative.

### 3.1 Structure

```
apps/web/
├── app/
│   ├── (marketing)/page.tsx                 # landing (static)
│   ├── (marketing)/demo/page.tsx            # guest editor
│   ├── (auth)/login/page.tsx
│   ├── (app)/layout.tsx                     # shell: sidebar, top bar, ⌘K
│   ├── (app)/dashboard/page.tsx
│   ├── (app)/analyze/page.tsx
│   ├── (app)/scans/[scanId]/page.tsx        # tabs: issues | models | explain | diff
│   ├── (app)/repos/page.tsx, repos/[repoId]/page.tsx
│   ├── (app)/history/page.tsx
│   ├── (app)/insights/page.tsx
│   ├── (app)/search/page.tsx
│   ├── (app)/settings/page.tsx
│   ├── (app)/admin/**                       # role-gated
│   └── api/
│       ├── auth/[...all]/route.ts           # Better Auth handler
│       └── bff/[...path]/route.ts           # authenticated proxy to Gateway
├── lib/
│   ├── auth.ts / auth-client.ts             # Better Auth server + client
│   ├── gateway.ts                           # typed client (openapi-typescript)
│   ├── query-keys.ts                        # TanStack Query keys
│   ├── stream.ts                            # SSE + polling fallback
│   └── flags.ts                             # feature flags
├── stores/ui.ts                             # Zustand
├── components/{ui,editor,charts,issues,models,history,layout}/
├── proxy.ts                                 # route protection (Next 16 request proxy, formerly middleware)
└── styles/tokens.css                        # design tokens
```

### 3.2 Rendering strategy

| Route | Rendering | Data source | Cache |
|---|---|---|---|
| `/` (landing) | Static | — | CDN |
| `/demo` | Static shell + client editor | Gateway via BFF (guest) | none |
| `/dashboard` | Server Component shell + client views | Gateway `GET /dashboard/summary` | `no-store` |
| `/analyze` | Client-heavy (Monaco) | Gateway via BFF | TanStack Query |
| `/scans/[id]` | Server Component for the first payload; client tabs | Gateway `GET /scans/:id` | `no-store` |
| `/history`, `/insights` | Server Component + client charts | Gateway | `no-store` |
| `/admin/**` | Server Components, role-checked on the server | Gateway admin APIs | `no-store` |

Server Components call the Gateway with the user's short-lived JWT obtained server-side ([AUTHENTICATION §4](AUTHENTICATION.md)). Client Components call **`/api/bff/*`**, which attaches the JWT and forwards to the Gateway. **The Gateway JWT never reaches browser JavaScript.**

### 3.3 BFF proxy rules

```ts
// app/api/bff/[...path]/route.ts (sketch)
export async function handler(req: NextRequest, { params }) {
  const session = await auth.api.getSession({ headers: req.headers });
  const path = params.path.join("/");
  if (!isAllowed(path, req.method, session)) return problem(403, "FORBIDDEN");
  const token = session ? await mintGatewayToken(session) : undefined; // guest: none
  return forward(`${GATEWAY_URL}/api/v1/${path}`, req, {
    headers: { authorization: token && `Bearer ${token}`, "x-request-id": reqId(req),
               "x-forwarded-for": clientIp(req), traceparent: currentTraceparent() },
    timeoutMs: 20_000,
    maxBodyBytes: 256 * 1024,      // uploads bypass the BFF: see §3.6
  });
}
```

- Allow-list of paths and methods (no open proxy).
- Guest calls are allowed only to `POST analyze` with `guest=true`.
- Request ID and W3C `traceparent` are forwarded.

### 3.4 Client state model

| State | Where | Examples |
|---|---|---|
| Server data | TanStack Query | scans, scan detail, history page, trends, preferences |
| Shared UI state | Zustand (`stores/ui.ts`) | selected unit, selected model, hovered issue, panel sizes |
| Shareable filters | URL search params (synced to Zustand) | `?range=30d&lang=c&severity=high&scan=scn_…` |
| Ephemeral | Component state | dialog open, input values |
| Persisted per browser | `localStorage` (guarded with try/catch) | editor font size, last-used language for guests |

Query keys: `['scan', id]`, `['scans', filters]`, `['trends', range]`, `['weaknesses']`, `['prefs']`, `['job', id]`. Mutations (feedback, preferences) use **optimistic updates** with rollback ([ADR-0022](ADR/0022-frontend-state-management.md)).

### 3.5 Editor integration (Monaco)

| Result field | Monaco API | Mapping |
|---|---|---|
| `issue.range` | `editor.setModelMarkers` | 1-based lines/cols; severity → `MarkerSeverity` (critical/high → Error, medium → Warning, low → Info) |
| Unit boundaries | `deltaDecorations` (whole-line, subtle background) | Selected unit highlighted |
| Token attributions | `deltaDecorations` with inline class per token | Opacity bucket 0–9 → CSS class `.attr-0`…`.attr-9` |
| Model highlight (FR-MOD-05) | `deltaDecorations` | Units flagged by selected model; others dimmed |
| Hover | `languages.registerHoverProvider` | Message, severity, confidence, "Why?" link |

Monaco is loaded with `next/dynamic` (`ssr: false`) to keep it out of the server bundle.

### 3.6 Uploads

Files and ZIPs are sent **directly from the browser to the Gateway** (`POST /api/v1/uploads`) with a short-lived **upload token** from the BFF, so serverless body-size limits on the web host do not apply (C-TEC-11).

### 3.7 Live progress client

```
           ┌──────────── open EventSource(gateway/jobs/:id/events?st=…) ────────────┐
 IDLE ──►  CONNECTING ──onopen──► STREAMING ──completed/failed/cancelled──► DONE
               │  error ×2 or no event in 20 s                     │ error
               ▼                                                    ▼
           POLLING (GET /jobs/:id every 2 s) ◄────────────────── RECONNECTING (backoff 1s,2s,4s)
```

Stream tokens are single-use, so every reconnect first fetches a new token from the BFF.

---

## 4. Gateway API (LLD)

> Implementation-level backend specifications live in [`docs/backend/`](../backend/BACKEND_ARCHITECTURE.md) (architecture, endpoint map, business rules, auth flow, authorization, service communication, validation, response format). Where they refine this section (for example the rate-limit tiers in [backend/API_SPECIFICATION §3](../backend/API_SPECIFICATION.md)), the backend documents are authoritative.

### 4.1 Structure (layered)

```
apps/gateway/src/
├── main.ts                 # API process entry
├── worker.ts               # Worker process entry (§5)
├── app.ts                  # express() + middleware chain
├── config/env.ts           # Zod-validated configuration
├── http/
│   ├── middleware/         # requestId, logger, tracing, auth, rateLimit, idempotency, validate, error
│   └── routes/v1/          # analyze, uploads, jobs, scans, issues, history, insights, prefs,
│                           # search, exports, repos, webhooks, admin, me, health
├── modules/                # business logic (no Express types here)
│   ├── analysis/           # orchestrator, normalizer, personalization
│   ├── cache/              # key builders, get/set
│   ├── ml/                 # ML client + breaker + fallback rules
│   ├── scans/  issues/  feedback/  preferences/  history/  memory/  insights/
│   ├── exports/            # json, sarif, pdf
│   ├── github/             # app auth, repo fetch, PR comments, webhook handlers
│   ├── jobs/               # queue producers, job state, stream tokens
│   ├── sse/                # broker
│   ├── quota/  ratelimit/  idempotency/
│   └── admin/
├── data/
│   ├── mongo.ts            # connection
│   ├── models/             # Mongoose schemas (DATABASE_SCHEMA)
│   └── redis.ts            # ioredis clients (cmd, pub, sub)
└── lib/                    # ids, errors, time, hashing, logger, metrics, otel
```

Rule: **routes → modules → data**. Modules never import Express; routes never touch Mongoose directly.

### 4.2 Middleware chain

| Order | Middleware | Purpose | Applies to |
|---|---|---|---|
| 1 | `requestId` | Read or create `X-Request-Id` | all |
| 2 | `otel` | Continue `traceparent` | all |
| 3 | `httpLogger` | pino-http access log (redacted) | all |
| 4 | `helmet`, `cors` | Headers; CORS for Web origin and SSE | all |
| 5 | `bodyParser` | JSON ≤ 256 KB (webhooks: raw body ≤ 25 MB for signature check) | per route |
| 6 | `authenticate` | Verify JWT (JWKS) or stream / upload / guest token | per route |
| 7 | `denylist` | Reject disabled or banned users (Redis set) | authenticated |
| 8 | `rateLimit` | Sliding window per user/IP/route | all public |
| 9 | `quota` | Daily scan quota | analysis & job creation |
| 10 | `idempotency` | Replay stored response for repeated `Idempotency-Key` | POST analyze / jobs / uploads |
| 11 | `validate(schema)` | Zod on params, query, body | per route |
| 12 | handler | Route → module | — |
| 13 | `notFound`, `errorHandler` | Error envelope ([ERROR_HANDLING](ERROR_HANDLING.md)) | all |

### 4.3 Analysis orchestrator

```ts
async function analyzeSnippet(ctx: Ctx, input: AnalyzeInput): Promise<AnalyzeResult> {
  const lang = input.language ?? "auto";
  const normalized = normalizeCode(input.code);          // §4.4
  const modelSet = await registry.activeModelSet();      // cached 60 s from ML /v1/models
  const key = cacheKeys.analysis(sha256(normalized), lang, modelSet.version);

  let base = await cache.get<MlResult>(key);
  let cached = !!base, degraded = false;

  if (!base) {
    try {
      base = await ml.analyze({ code: normalized, language: lang }, { timeoutMs: 15_000 });
      await cache.set(key, base, TTL.analysis);
    } catch (e) {
      if (!isMlUnavailable(e)) throw e;
      base = await fallbackRules.analyze(normalized, lang); // deterministic subset, in-process
      degraded = true;                                      // not cached
    }
  }

  const prefs = await preferences.get(ctx.userId);          // Redis snapshot → Mongo
  const policy = input.options?.policy ?? prefs.policy;
  const view = personalize(base, {
    policy, minSeverity: prefs.minSeverity,
    suppressed: await memory.suppressedSet(ctx.userId),   // Redis SET of fingerprints
  });

  const scan = ctx.isGuest ? null
    : await scans.createCompleted(ctx.userId, input, view, { cached, degraded,
        code: prefs.saveCode ? normalized : undefined });   // ADR-0014
  if (scan) await memory.pushRecent(ctx.userId, scan.summary);
  return toApi(view, scan, { cached, degraded });
}
```

`personalize` is a **pure function**. It re-applies policy thresholds to the stored calibrated probabilities, which is why a policy change does not re-run the models (US-021).

### 4.4 Normalization and hashing

```ts
function normalizeCode(code: string): string {
  return code
    .replace(/\r\n?/g, "\n")          // line endings
    .replace(/[ \t]+$/gm, "")         // trailing whitespace
    .replace(/\n{3,}/g, "\n\n")        // collapse blank runs
    .replace(/^﻿/, "")           // BOM
    .trimEnd() + "\n";
}
// analysis cache key:  cs:cache:an:{sha256(normalized)}:{lang}:{modelSetVersion}
```

Whitespace-only edits therefore hit the cache (US-011). Policy is **not** in the key because it is applied after caching.

### 4.5 Rate limiting (sliding window)

Implemented as an atomic Redis Lua script on a sorted set per `{subject}:{route}`:

```
ZREMRANGEBYSCORE key 0 (now - window)
count = ZCARD key
if count < limit: ZADD key now member ; PEXPIRE key window ; return allow
else: oldest = ZRANGE key 0 0 WITHSCORES ; return deny, retryAfter = oldest + window - now
```

Tiers, subjects, limits, quotas and IP blocks: [RATE_LIMITING](../security/RATE_LIMITING.md) (authoritative).

Daily **quota** (FR-SYS-04) is a separate counter `cs:quota:{uid}:{yyyymmdd}` with `INCR` + 36 h expiry.

### 4.6 Idempotency

1. On `POST` with `Idempotency-Key: k`, compute `rk = cs:idem:{uid}:{k}`.
2. `SET rk "PENDING" NX EX 86400`. If the key already existed:
   - value `PENDING` → `409 IDEMPOTENCY_IN_PROGRESS`;
   - stored response whose request hash matches → replay status + body;
   - request hash differs → `422 IDEMPOTENCY_KEY_REUSED`.
3. After the handler: store `{status, body, requestHash}`; on an unhandled error, delete `rk`.

### 4.7 ML client and fallback

| Setting | Value |
|---|---|
| Pool | undici `Pool`, 16 connections, keep-alive 30 s |
| Timeouts | connect 2 s; snippet 15 s; batch 60 s; explain 20 s |
| Retries | up to 3 for idempotent calls on connect errors / 502 / 503 / 504, backoff 200 ms × 2ⁿ + jitter |
| Circuit breaker (opossum) | open after 5 consecutive failures or ≥ 50% errors over 30 s (min 10 calls); half-open after 30 s |
| Fallback | `fallbackRules`: a small set of in-process regex/AST-free checks for the top patterns (e.g. `strcpy`, `gets`, `sprintf`, `eval(`, string-built SQL) so FR-ANL-12 never returns empty-handed |

### 4.8 SSE broker

- One Redis **subscriber** connection per API process, pattern-subscribed to `cs:job:*:ev`.
- In-memory map `jobId → Set<Response>`; events fan out to connected clients of that process.
- On connect: verify the stream token, send the last state from `cs:job:{id}:state` (catch-up), then live events.
- Heartbeat comment every 15 s; `retry: 3000`; `Last-Event-ID` honoured using the state's `seq`.
- Headers: `Content-Type: text/event-stream`, `Cache-Control: no-cache, no-transform`, `X-Accel-Buffering: no`.

### 4.9 Exports

| Format | Builder | Notes |
|---|---|---|
| JSON | Serialize the API `Scan` schema | Same as `GET /scans/:id?include=all` |
| SARIF 2.1.0 | `exports/sarif.ts` | `tool.driver` = CodeSentinel + rule metadata; `results[].ruleId`, `level` (critical/high → `error`, medium → `warning`, low → `note`), `locations`, `properties.cwe`, `properties.confidence`, `partialFingerprints.csFingerprint/v1` |
| PDF | PDFKit stream (`exports/pdf.ts`) | Summary, risk, issue table, model comparison; streamed to the response |

---

## 5. Gateway Worker (LLD)

### 5.1 Queues

| Queue | Job names | Concurrency / process † | Attempts | Backoff | Priority |
|---|---|---|---|---|---|
| `analysis` | `upload-scan`, `repo-scan` | 2 | 3 | exponential 2 s | upload 2, repo 3 |
| `pr-review` | `pr-scan` | 2 | 3 | exponential 5 s | 1 (highest) |
| `maintenance` | `aggregate-weaknesses`, `purge-user`, `purge-scan-cache`, `embed-units`, `export-feedback` | 1 | 5 | exponential 10 s | 5 |

Failed jobs stay in BullMQ's failed set (the **DLQ**) for 7 days; admins retry or discard them (FR-ADM-02).

### 5.2 Job payload (example)

```ts
type RepoScanJob = {
  jobId: string; scanId: string; userId: string;
  source: { kind: "github"; installationId: number; owner: string; repo: string; ref: string; commitSha: string }
        | { kind: "upload"; uploadId: string };          // upload bytes in Redis (TTL 1 h) or temp storage
  filters: { include?: string[]; exclude?: string[] };
  options: { policy: "balanced" | "precision" | "recall" };
  limits: { maxFiles: number; maxUnitsPerBatch: number };
};
```

### 5.3 Repo / upload scan processor

```
1. state=running; publish {phase:"listing"}
2. list files (GitHub tree or ZIP entries) → filter (allow-list ext, ignore globs, cap maxFiles)
3. plan: group files into batches of ≤ 32 units or ≤ 512 KB source
   (unit counts come from ML /v1/segment for each file, or are estimated per file)
4. for each batch (checkpoint index stored in job.data.progress):
     if cancelRequested(jobId) → mark cancelled, publish, return
     result = ML /v1/analyze/batch (files…)
     upsert issues (bulkWrite, ordered:false) keyed by (scanId, fingerprint, range)
     update file summaries in scan.files[]
     publish {phase:"inference", done, total, file, partial:{file,risk,issues}}
5. aggregate: file risks → scan risk (ADR-0016); counts by severity/category
6. scan.status = completed (single update with $set of summary fields)
7. enqueue maintenance/aggregate-weaknesses(userId); optional embed-units
8. publish {event:"completed", scanId}
```

Resume after a crash: BullMQ re-delivers the job; the processor skips batches up to the stored checkpoint. Issue writes are idempotent (unique index), so a repeated batch never duplicates issues.

### 5.4 PR review processor

1. Fetch the PR diff (`pulls.listFiles`, with patches).
2. Map changed line ranges → enclosing units (ML `/v1/segment` on the head version of changed files).
3. Analyze those units only (FR-INT-03).
4. Filter at or above the linked user's minimum severity; at most 25 inline comments †, the rest summarized.
5. Find an existing summary comment by a hidden marker `<!-- codesentinel:summary -->`; update it, else create it (FR-INT-04).
6. Create a review with inline comments on the head commit.

### 5.5 Cancellation

`POST /jobs/:id/cancel` sets `cs:job:{id}:cancel = 1` (TTL 1 h). The processor checks it between batches, so the cancel lands within one batch (≤ 5 s target, US-010).

---

## 6. Caching Design

| Cache | Key | Value | TTL | Invalidation |
|---|---|---|---|---|
| Analysis result | `cs:cache:an:{hash}:{lang}:{modelSetVer}` | Gzipped ML result JSON | 7 d | Version in key; scan delete removes the user's link, not the shared entry |
| Explanation | `cs:cache:ex:{unitHash}:{model}:{ver}` | Attributions JSON | 7 d | Version in key |
| Model set | `cs:ml:modelset` | Active versions + thresholds | 60 s | Time |
| Preferences snapshot | `cs:mem:{uid}:prefs` | Hash | 1 d | Write-through on update |
| Suppression set | `cs:mem:{uid}:supp` | Set of fingerprints | 1 d (rebuilt from Mongo on miss) | Write-through on feedback |
| Recent scans | `cs:mem:{uid}:recent` | List (max 10) of scan summaries | 30 d | `LPUSH` + `LTRIM`; `LREM` on delete |
| Dashboard summary | `cs:dash:{uid}:{range}` | KPIs + trend points | 5 min | Deleted on new scan / delete / feedback |
| Transient code | `cs:code:{scanId}` | Normalized code | 24 h | ADR-0014 |
| JWKS (Gateway) | in-memory (jose remote JWKS) | Public keys | 10 min, refetch on unknown `kid` | — |

All keys are prefixed `cs:` and namespaced by environment through the Redis DB index or a key prefix (`cs:{env}:` in shared Redis instances).

---

## 7. ML Service (LLD)

> Detailed ML specifications live in [`docs/ml/`](../ml/ML_ARCHITECTURE.md) and are authoritative where they refine this section: layout ([ML_ARCHITECTURE §4](../ml/ML_ARCHITECTURE.md)), pipeline and model findings ([INFERENCE_PIPELINE](../ml/INFERENCE_PIPELINE.md); ML emits candidate ensemble findings down to the Recall threshold with `min_policy`, replacing the Balanced-only rule in §7.3), serving and concurrency ([MODEL_SERVING](../ml/MODEL_SERVING.md)), manifest ([MODEL_REGISTRY §4](../ml/MODEL_REGISTRY.md)).

### 7.1 Structure

```
apps/ml/app/
├── main.py                 # FastAPI app, lifespan loads models
├── api/v1/                 # analyze.py, batch.py, segment.py, explain.py, embed.py, models.py, health.py
├── core/                   # config.py, security.py (service JWT), logging.py, telemetry.py, errors.py
├── schemas/                # pydantic models (generated contract tests vs OpenAPI)
├── pipeline/
│   ├── detect.py           # language detection
│   ├── parse.py            # tree-sitter parsers (cached per language)
│   ├── segment.py          # units (functions/methods + module unit)
│   ├── rules/              # fast in-process rules (tree-sitter queries) + semgrep/bandit adapters
│   ├── features.py         # FEATURE_SPEC v1 (names, order, extractors)
│   └── tokenize.py         # CodeBERT tokenizer + windows
├── models/
│   ├── registry.py         # manifest loader, versions, thresholds
│   ├── codebert_onnx.py    # ORT session(s)
│   ├── xgb.py  gbm.py
│   ├── calibrate.py        # isotonic / temperature
│   ├── ensemble.py         # weighted average (ADR-0010)
│   └── risk.py             # risk formula (ADR-0016)
├── explain/                # shap_tree.py, ig_codebert.py (lazy torch), cache-agnostic
└── embed/embedder.py
```

### 7.2 Core types

```python
class Unit(BaseModel):
    id: str                 # f"{file}:{start_line}-{end_line}"
    file: str | None
    name: str               # function name or "<module>"
    kind: Literal["function", "method", "module"]
    start_line: int; end_line: int
    code: str               # sliced source (not returned to callers by default)
    unit_hash: str          # sha256 of normalized unit tokens

class ModelScore(BaseModel):
    prob_raw: float; prob_cal: float; label: int; latency_ms: float; windows: int | None = None

class UnitResult(BaseModel):
    unit: UnitRef
    scores: dict[Literal["codebert", "xgboost", "gboost"], ModelScore]
    ensemble: EnsembleScore             # prob, weights, threshold per policy, agreement
    risk: int                           # 0–100
    features_digest: str                # for SHAP reuse

class Finding(BaseModel):
    source: Literal["rule", "model", "ensemble"]
    rule_id: str | None; cwe: str | None; category: str
    severity: Literal["low", "medium", "high", "critical"]
    confidence: float; message: str; range: Range; unit_id: str
    fingerprint: str                    # ADR-0015
```

### 7.3 Request lifecycle (`POST /v1/analyze`)

| Step | Function | Budget (p95, typical snippet) † |
|---|---|---|
| 1 | verify service JWT | < 1 ms |
| 2 | `detect.language` (extension hint → tree-sitter parse score per candidate → highest valid) | 10 ms |
| 3 | `parse` + `segment` | 20 ms |
| 4 | `rules.fast` (tree-sitter queries) | 30 ms |
| 5 | `features.extract` (per unit) | 20 ms |
| 6 | `xgb` + `gbm` predict (vectorized) | 5 ms |
| 7 | `codebert` (windows batched; ORT) | 250 ms per window × units / batch |
| 8 | calibrate → ensemble → risk | < 5 ms |
| 9 | build findings (rule + model), dedupe by range/category | < 5 ms |

Model findings: a unit whose ensemble label is risky under the **Balanced** policy produces a `source: "ensemble"` finding spanning the unit, with category from the top SHAP feature group (when available) or `"defect-risk"`. Rule findings inside the same unit raise its displayed confidence but are reported separately.

### 7.4 Concurrency & memory

| Setting | Value † | Reason |
|---|---|---|
| Gunicorn workers | 2 (Uvicorn worker class) | 2 vCPU |
| ORT `intra_op_num_threads` | 1 per worker | Avoid oversubscription |
| ORT graph optimization | `ORT_ENABLE_ALL`; session created once at startup | Latency |
| CPU-bound calls | `run_in_threadpool` | Keep event loop free for health checks |
| Memory budget / worker | CodeBERT INT8 ≈ 130–160 MB, trees < 50 MB, tokenizer + parsers ≈ 100 MB | Fits 2 workers in 4 GB with headroom (A-10) |
| Explain IG (PyTorch FP32) | Loaded lazily in **one** worker only via env `ML_EXPLAIN_WORKER=1`, or in a separate `ml-explain` process | ≈ 500 MB |
| Max request | 2,000 lines / 200 KB snippet; batch ≤ 64 units | Guards |

### 7.5 Model registry manifest

```yaml
# /models/manifest.yaml
model_set: "2027.01.0"
models:
  codebert: { version: "1.0.0", path: "codebert/1.0.0/model.int8.onnx", tokenizer: "codebert/1.0.0/tokenizer", max_tokens: 512, stride: 256 }
  xgboost:  { version: "1.0.0", path: "xgboost/1.0.0/model.ubj", features: "features/v1.json" }
  gboost:   { version: "1.0.0", path: "gboost/1.0.0/model.joblib", features: "features/v1.json" }
calibration: { codebert: "temperature:1.0.0", xgboost: "isotonic:1.0.0", gboost: "isotonic:1.0.0" }
ensemble: { method: "weighted_average", weights: { codebert: 0.5, xgboost: 0.3, gboost: 0.2 },
            thresholds: { balanced: 0.47, precision: 0.66, recall: 0.31 } }   # placeholders; set from validation
rules: { pack_version: "2027.01", packs: ["c-core", "py-core", "js-core"] }
metrics_ref: "reports/benchmark-2027.01.0.json"
```

`model_set` changes whenever any component changes, which invalidates analysis cache keys automatically.

---

## 8. Consistency & Transactions

| Operation | Strategy |
|---|---|
| Snippet scan | Insert `issues` with `insertMany`, then insert `scans` with `status: completed`. Reads list only `completed` scans, so a crash between the two leaves orphan issues that the maintenance purge removes |
| Async scan | `scans` created `queued` first; issues upserted per batch; summary + `completed` set last in one update |
| Feedback | Update `issues.status` and insert `feedback` in a MongoDB **transaction** (Atlas clusters are replica sets); then update the Redis suppression set (the cache can be rebuilt from Mongo) |
| Scan delete | Transaction: delete `issues` by `scanId`, delete `scans`; then Redis `LREM` recent + delete `cs:code:{scanId}` |
| Account purge | Worker job, idempotent, per collection with progress checkpoint (DATA_FLOW §9) |
| Preferences | Single-document upsert; write-through to Redis |

---

## 9. Configuration

All configuration comes from environment variables and is validated at boot; the process **refuses to start** on invalid config.

| Variable | Service | Example / default | Notes |
|---|---|---|---|
| `NODE_ENV` / `APP_ENV` | web, gw | `production` / `prod` | |
| `PUBLIC_WEB_URL` | web, gw | `https://codesentinel.example` | CORS origin, JWT issuer |
| `GATEWAY_URL` | web | `https://api.codesentinel.example` | |
| `BETTER_AUTH_SECRET` | web | — | secret |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | web | — | secret |
| `MONGODB_URI` | web, gw | — | separate DB users per service |
| `REDIS_URL` | web, gw | — | TLS URL |
| `JWT_AUDIENCE_GATEWAY` | web, gw | `codesentinel-gateway` | |
| `JWKS_URL` | gw | `${PUBLIC_WEB_URL}/api/auth/jwks` | |
| `ML_URL` | gw | `http://ml.internal:8000` | private |
| `ML_SERVICE_JWT_KEY` | gw, ml | — | secret (HS256) |
| `STREAM_TOKEN_KEY` / `UPLOAD_TOKEN_KEY` | web, gw | — | secret |
| `GITHUB_APP_ID`, `GITHUB_PRIVATE_KEY`, `GITHUB_WEBHOOK_SECRET` | gw | — | secrets |
| `RATE_LIMIT_*`, `QUOTA_DAILY_FREE`, `GUEST_SCANS_PER_DAY` | gw | 30 / 100 / 5 | † (OQ-08) |
| `SNIPPET_MAX_LINES`, `SNIPPET_MAX_BYTES` | gw, ml | 2000 / 204800 | † |
| `UPLOAD_MAX_FILES`, `UPLOAD_MAX_ZIP_BYTES`, `UPLOAD_MAX_UNZIPPED_BYTES`, `ZIP_MAX_RATIO` | gw | 50 / 10 MB / 50 MB / 100 | † |
| `REPO_MAX_FILES` | gw | 500 | † |
| `MODEL_DIR` | ml | `/models` | |
| `ML_WORKERS`, `ORT_THREADS`, `ML_EXPLAIN_WORKER` | ml | 2 / 1 / 1 | |
| `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_SERVICE_NAME` | all | — | |
| `LOG_LEVEL` | all | `info` | |
| `FLAGS` | web, gw | `prBot=on,semanticSearch=off,llmFix=off` | §10 |
| `STATUS_BANNER_TEXT` | web | — | Shown when flag `statusBanner` is on |
| `AUTH_TEST_MODE` | web | unset | Test IdP for local/test only; boot refuses it in staging/prod ([ENVIRONMENT_CONFIGURATION §2](../operations/ENVIRONMENT_CONFIGURATION.md)) |
| `ML_SERVICE_JWT_KEY_PREV`, `*_TOKEN_KEY_PREV`, `INTERNAL_HMAC_KEY_PREV` | gw, ml, web | unset | Previous keys accepted during rotation ([ENVIRONMENT_CONFIGURATION §5](../operations/ENVIRONMENT_CONFIGURATION.md)) |
| `ML_ANALYZERS` | ml | `off` | Enables Semgrep/Bandit subprocesses (worker-only profile, [CODE_EXECUTION_SANDBOX](../security/CODE_EXECUTION_SANDBOX.md)) |

---

## 10. Feature Flags

Simple environment-driven flags, read at boot and exposed read-only to the Web via `GET /api/v1/config`.

| Flag | Default | Gates |
|---|---|---|
| `uploads` | on (R2) | FR-ANL-06/07 |
| `repoScan` | on (R2) | FR-ANL-10 |
| `prBot` | off until P7 | FR-INT-* |
| `mlExplain` | on (R2) | FR-RES-05/06 |
| `semanticSearch` | off | FR-SRCH-* |
| `llmFix` | off | FR-OPT-01 |
| `guestMode` | on | FR-GST-* |
| `maintenance` | off | Ops: Gateway rejects writes with 503 `DEPENDENCY_UNAVAILABLE` during restores ([BACKUP_AND_RECOVERY §4](../operations/BACKUP_AND_RECOVERY.md)) |
| `statusBanner` | off | Ops: Web shows `STATUS_BANNER_TEXT` during outages ([FAILURE_HANDLING](../operations/FAILURE_HANDLING.md)) |

---

## 11. Repository Layout

```
codesentinel-ai/
├── apps/{web,gateway,ml}/
├── packages/
│   ├── contracts/          # OpenAPI YAML (gateway.yaml, ml.yaml) + generated TS types
│   ├── config/             # shared eslint, tsconfig, prettier
│   └── ui-tokens/          # design tokens (CSS variables + TS)
├── ml-research/            # notebooks, training scripts, reports (not deployed)
├── infra/                  # docker-compose.yml, otel, grafana, k6
├── docs/{requirements,architecture}/
├── .github/workflows/
├── turbo.json  pnpm-workspace.yaml  .env.example
└── README.md
```

---

## 12. Test Seams

| Seam | How it is replaced in tests |
|---|---|
| ML client | `MlClient` interface; fake returning fixture results; contract tests against ML OpenAPI |
| Clock | `now()` from `lib/time` (injectable) |
| Redis / Mongo | Testcontainers in integration tests |
| GitHub | Recorded fixtures + `@octokit/webhooks` test signatures |
| Better Auth | Test JWKS + signed test JWTs in Gateway tests; Playwright uses a seeded session for E2E |
| Models | Tiny fixture models (same interfaces, small files) in ML CI |
