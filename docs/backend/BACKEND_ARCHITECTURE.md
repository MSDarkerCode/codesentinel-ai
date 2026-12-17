# Backend Architecture: CodeSentinel AI Gateway (Node.js / Express)

| Field | Value |
|---|---|
| Document ID | BE-01 |
| Version | 1.0 (Draft) |
| Owner | DA-BE (implementation) · Manav Sharma (approval) |
| Date | 2026-12-16 |
| Code | `apps/gateway` (one codebase, two processes: **API** and **Worker**) |
| Related | [SYSTEM_DESIGN §4–§6](../architecture/SYSTEM_DESIGN.md) · [SERVICE_BOUNDARIES §3.2–3.3](../architecture/SERVICE_BOUNDARIES.md) · [DATABASE_SCHEMA](../architecture/DATABASE_SCHEMA.md) · [REDIS_DESIGN](../architecture/REDIS_DESIGN.md) · [ERROR_HANDLING](../architecture/ERROR_HANDLING.md) · [AGENTS.md](../../AGENTS.md) |

**Backend documents:** BACKEND_ARCHITECTURE (this) · [API_SPECIFICATION](API_SPECIFICATION.md) · [BUSINESS_LOGIC](BUSINESS_LOGIC.md) · [AUTHENTICATION_FLOW](AUTHENTICATION_FLOW.md) · [AUTHORIZATION_RULES](AUTHORIZATION_RULES.md) · [SERVICE_COMMUNICATION](SERVICE_COMMUNICATION.md) · [REQUEST_VALIDATION](REQUEST_VALIDATION.md) · [API_RESPONSE_FORMAT](API_RESPONSE_FORMAT.md)

Words used as rules: **MUST** = required, CI or review rejects violations. **MUST NOT** = forbidden. **SHOULD** = default unless the PR explains why not.

---

## 1. What the Gateway Is

The Gateway is the **system of record**: it authenticates API calls, enforces business rules and limits, owns all domain data, orchestrates the ML service, runs background jobs and talks to GitHub and AI providers. It never scores code itself (SB-6) and never renders UI (SB-5).

| Process | Entry | Serves | Scales by |
|---|---|---|---|
| **API** | `src/main.ts` | REST `/api/v1`, SSE, uploads, webhooks, `/healthz`, `/readyz`, `/metrics` (internal port) | Replicas |
| **Worker** | `src/worker.ts` | BullMQ queues `analysis`, `pr-review`, `maintenance`, `assist`; health on internal port | Processes × concurrency |

Both processes share `modules/` and `data/`. Only `http/` is API-only and only `workers/` is Worker-only.

---

## 2. Technology (pinned majors)

| Concern | Choice |
|---|---|
| Runtime | Node.js 26 LTS, ESM, TypeScript 6.0.x `strict` |
| HTTP | Express 5.3 (async errors forwarded natively), helmet, cors |
| Validation | Zod 4 ([REQUEST_VALIDATION](REQUEST_VALIDATION.md)) |
| MongoDB | Mongoose 9 (domain models); migrations via `pnpm migrate` |
| Redis | ioredis 6 (clients `cmd`, `pub`, `sub`) |
| Queues | BullMQ 6 |
| Auth | jose (JWKS verification, HS256 tokens) |
| HTTP client | undici `Pool` (ML), Octokit (GitHub), `@anthropic-ai/sdk`, `voyageai` (AI) |
| Resilience | opossum circuit breaker |
| Logs / traces / metrics | pino (request lines from the `httpLogger` middleware) · OpenTelemetry SDK · prom-client |
| PDF | PDFKit |
| Tests | Vitest 5, Supertest 7, Testcontainers 12, fast fixtures |

Adding a runtime dependency MUST update [DEPENDENCIES](../architecture/DEPENDENCIES.md) and pass the licence check.

---

## 3. Layering

```mermaid
flowchart TB
    R[http/routes<br/>Express routers] --> MW[http/middleware]
    R --> M[modules/*<br/>business logic]
    W[workers/*<br/>BullMQ processors] --> M
    M --> D[data/*<br/>Mongoose models, Redis keys]
    M --> C[clients/*<br/>ML, GitHub, AI providers]
    M --> L[lib/*<br/>ids, errors, time, hashing, logger]
    D --> L
    C --> L
```

| Rule | Detail |
|---|---|
| L-1 | `routes` → `modules` → `data`/`clients`. Arrows only point down |
| L-2 | `modules/**` MUST NOT import Express, `req`, `res` or HTTP status codes. They take a `Ctx` and plain inputs, return plain outputs, and throw `AppError` |
| L-3 | `routes/**` MUST NOT import Mongoose models or Redis clients |
| L-4 | Every repository function that reads or writes user data MUST take `userId` and put it in the filter ([AUTHORIZATION_RULES §4](AUTHORIZATION_RULES.md)) |
| L-5 | All Redis keys MUST come from `data/keys.ts` with a TTL ([REDIS_DESIGN §3, §6](../architecture/REDIS_DESIGN.md)) |
| L-6 | All outbound HTTP MUST go through `clients/*` (timeouts, retries, breaker, tracing) |
| L-7 | Time comes from `lib/time.now()` (injectable); randomness from `lib/ids` |

Enforced by ESLint `no-restricted-imports` + `import/no-cycle` (`pnpm --filter gateway lint`).

### 3.1 Request context

```ts
// lib/ctx.ts
export type Ctx = {
  requestId: string;
  traceparent?: string;
  user: { id: string; role: "user" | "admin" } | null;   // null = guest
  guest?: { ipHash: string };
  now: Date;
  log: Logger;                                            // child logger with requestId
};
```

Routes build `Ctx` from `req` once (`ctxFrom(req)`); modules receive only `Ctx`.

---

## 4. Directory Layout

```
apps/gateway/
├── src/
│   ├── main.ts                 # API: config → telemetry → mongo/redis → app.listen → graceful shutdown
│   ├── worker.ts               # Worker: config → telemetry → mongo/redis → register processors → shutdown
│   ├── app.ts                  # express() + middleware chain (§5) + routers
│   ├── config/env.ts           # Zod-validated env (refuse to start on error)
│   ├── http/
│   │   ├── middleware/         # requestId, otel, httpLogger, security, auth, denylist, rateLimit,
│   │   │                       # quota, idempotency, validate, flags, notFound, error
│   │   ├── routes/v1/          # one router per resource (API_SPECIFICATION §2)
│   │   ├── schemas/            # Zod request schemas per route (REQUEST_VALIDATION)
│   │   └── respond.ts          # response helpers (API_RESPONSE_FORMAT §6)
│   ├── modules/
│   │   ├── analysis/           # orchestrator, normalizeCode, personalize, fallbackRules
│   │   ├── scans/ issues/ feedback/ preferences/ history/ memory/ insights/ diff/
│   │   ├── jobs/               # producers, job state, stream & upload tokens, cancel
│   │   ├── uploads/            # multipart intake, ZIP safety
│   │   ├── sse/                # broker
│   │   ├── exports/            # json, sarif, pdf
│   │   ├── github/             # install flow, webhooks, repo fetch, PR comments
│   │   ├── assist/             # AI layer (AI_SYSTEM_DESIGN)
│   │   ├── quota/ ratelimit/ idempotency/ flags/
│   │   ├── account/            # deletion orchestration
│   │   └── admin/              # overview, queues, users, models, AI usage
│   ├── workers/                # analysis.ts, pr-review.ts, maintenance.ts, assist.ts
│   ├── clients/                # ml.ts, github.ts, llm/, embed/ (wrappers with breaker + retry)
│   ├── data/
│   │   ├── mongo.ts  migrate.ts  migrate-cli.ts  redis.ts  keys.ts  ttl.ts
│   │   └── models/             # Mongoose schemas (DATABASE_SCHEMA §5–§6)
│   └── lib/                    # ctx, errors (catalogue), ids, time, hashing, logger, metrics, otel
├── migrations/                 # NNNN_name.ts (indexes + data changes)
├── test/
│   ├── unit/ integration/ contract/ fixtures/ helpers/
└── package.json
```

---

## 5. HTTP Pipeline

Global order is fixed; per-route middleware is declared in the route registry ([API_SPECIFICATION §1](API_SPECIFICATION.md)).

| # | Middleware | Scope | Spec |
|---|---|---|---|
| 1 | `requestId` | all | [API_RESPONSE_FORMAT §4](API_RESPONSE_FORMAT.md) |
| 2 | `otel` | all | Continue `traceparent` |
| 3 | `httpLogger` | all | One pino line per request with the route template; never logs URLs (`?st=`), headers or bodies; redaction paths as a second line of defence |
| 4 | `security` | all | helmet; CORS allow `PUBLIC_WEB_URL` only (for SSE/uploads/assist streams) |
| 5 | `bodyParser` | per route | JSON ≤ 256 KB; raw ≤ 25 MB for webhooks; multipart for uploads |
| 6 | `authenticate(kind)` | per route | `user` · `optionalUser` (guest-capable) · `streamToken(scope)` · `uploadToken` · `webhookSignature` ([AUTHENTICATION_FLOW §4](AUTHENTICATION_FLOW.md)) |
| 7 | `denylist` | authenticated | `ACCOUNT_DISABLED` |
| 8 | `authorize(rule)` | per route | `requireRole("admin")`, `requireFlag(...)` ([AUTHORIZATION_RULES](AUTHORIZATION_RULES.md)) |
| 9 | `rateLimit(tier)` | per route | [BUSINESS_LOGIC §8](BUSINESS_LOGIC.md) |
| 10 | `quota` | analysis + job creation | [BUSINESS_LOGIC §8](BUSINESS_LOGIC.md) |
| 11 | `idempotency` | creating POSTs | [REDIS_DESIGN §5.2](../architecture/REDIS_DESIGN.md) |
| 12 | `validate(schemas)` | per route | [REQUEST_VALIDATION](REQUEST_VALIDATION.md) |
| 13 | handler | — | Calls one module function, returns via `respond.*` |
| 14 | `notFound` → `errorHandler` | all | [ERROR_HANDLING §4.1](../architecture/ERROR_HANDLING.md) |

Order rule: authentication **before** rate limiting (so limits key on the user), validation **after** limits (so floods of bad requests are still limited).

### 5.1 App assembly

```ts
// src/app.ts (sketch)
export function createApp(deps: Deps) {
  const app = express();
  app.disable("x-powered-by");
  app.set("trust proxy", env.TRUST_PROXY_HOPS);          // correct client IP behind the host's proxy
  app.use(requestId(), otel(), httpLogger(), security());
  app.use("/healthz", health.live);
  app.use("/readyz", health.ready(deps));                 // Mongo ping, Redis ping, ML /readyz (cached 10 s)
  app.use("/webhooks", webhooksRouter(deps));             // raw body; registered before JSON parser
  app.use("/api/v1", express.json({ limit: "256kb" }), v1Router(deps));
  app.use(notFound(), errorHandler());
  return app;
}
```

### 5.2 Process lifecycle

| Phase | API | Worker |
|---|---|---|
| Start | Validate env → init OTel → connect Mongo + Redis → warm JWKS + model set → listen | Same → create BullMQ `Worker`s per queue |
| Ready | `/readyz` 200 when Mongo, Redis reachable and ML `readyz` OK (ML down ⇒ still ready, degraded mode) | Health 200 when connected |
| Shutdown (SIGTERM) | Stop accepting → close SSE streams with `retry` hint → drain in-flight requests (≤ 25 s) → close clients | `worker.close()` (finish current batch, checkpoint) → close clients |
| Crash | `unhandledRejection` / `uncaughtException` → log `fatal` → exit 1 (host restarts) | Same; BullMQ stalled-job recovery resumes |

---

## 6. Worker Architecture

| Queue | Processor | Concurrency † | Attempts | Spec |
|---|---|---|---|---|
| `analysis` | `workers/analysis.ts` (`upload-scan`, `repo-scan`) | 2 | 3 | [SYSTEM_DESIGN §5.3](../architecture/SYSTEM_DESIGN.md) |
| `pr-review` | `workers/pr-review.ts` | 2 | 3 | SYSTEM_DESIGN §5.4 |
| `maintenance` | `workers/maintenance.ts` (aggregates, purges, embeddings, exports, stuck-scan sweeper) | 1 | 5 | [BUSINESS_LOGIC §10](BUSINESS_LOGIC.md) |
| `assist` | `workers/assist.ts` (triage agent) | 1 | 2 | [AGENT_WORKFLOWS](../ai/AGENT_WORKFLOWS.md) |

Processors MUST: validate job data against its schema ([API_CONTRACTS §4](../architecture/API_CONTRACTS.md)); checkpoint after every batch; check the cancel flag between batches; publish events through `modules/jobs/events.ts` only; write with idempotent upserts.

---

## 7. Data Access

| Store | Access | Rules |
|---|---|---|
| MongoDB | `data/models/*` via repository functions in each module (`modules/scans/repo.ts`) | `lean()` for reads; projections always; `userId` in every user-data filter; transactions only where [SYSTEM_DESIGN §8](../architecture/SYSTEM_DESIGN.md) lists them; `autoIndex` off in production |
| Redis | `data/redis.ts` + `data/keys.ts` | Typed keys with TTL; pipelines for multi-key reads; Lua for atomic limiters |
| Migrations | `migrations/NNNN_*.ts`, recorded in `migrations` collection | Run in deploy before the new version serves traffic: `pnpm --filter gateway migrate` |

---

## 8. Configuration

All variables in [SYSTEM_DESIGN §9](../architecture/SYSTEM_DESIGN.md), validated by `config/env.ts` (Zod). Additional Gateway variables: `TRUST_PROXY_HOPS` (default 1 in local/test; required in staging and prod), `PORT` (8080), `GIT_SHA` and `BUILT_AT` (set at image build, required in staging and prod, served by `GET /version`), `INTERNAL_PORT` (9464, metrics/health for worker), `ANTHROPIC_API_KEY`, `ATLAS_EMBEDDING_API_KEY` (AI, server-only), `INTERNAL_HMAC_KEY`, `REDIS_KEY_ENV`, `JWT_ALG` (default `EdDSA`, must match Better Auth's signing algorithm), `ML_CLIENT` (`http` \| `fake`, dev/test only).

- Secrets MUST come from the host's secret store; `.env` files are for local development only and MUST NOT be committed (`.env.example` lists names only).
- Limits marked † MUST be read from config, never hard-coded (NFR-MNT-07).

---

## 9. Observability

| Signal | Rule |
|---|---|
| Logs | JSON via pino; every line has `requestId`, `userId` (hashed for guests), `route`, `durationMs`; **no** code, tokens, emails, request bodies |
| Traces | Span per request, per ML call, per Mongo/Redis command > 10 ms, per job batch; `traceparent` into jobs |
| Metrics | `http_server_duration_seconds{route,status}`, `ml_client_duration_seconds{endpoint,outcome}`, `ml_breaker_state`, `cache_hits_total{cache}`, `bullmq_queue_depth{queue,state}`, `rate_limited_total{tier}`, `analysis_degraded_total` |

Details: [LOGGING_MONITORING](../architecture/LOGGING_MONITORING.md).

---

## 10. Commands

Run from the repository root (available after T-INF-001 / T-GW-001).

| Task | Command |
|---|---|
| Install | `pnpm install` |
| Start dependencies only | `docker compose -f infra/docker-compose.yml up -d mongo redis ml` |
| API dev server (watch) | `pnpm --filter gateway dev` |
| Worker dev (watch) | `pnpm --filter gateway dev:worker` |
| Lint / types | `pnpm --filter gateway lint && pnpm --filter gateway typecheck` |
| Unit tests | `pnpm --filter gateway test:unit` |
| Integration tests (Testcontainers) | `pnpm --filter gateway test:int` |
| Contract tests | `pnpm --filter gateway test:contract` |
| All tests + coverage | `pnpm --filter gateway test -- --coverage` |
| Migrations | `pnpm --filter gateway migrate` (`migrate:status`, `migrate:down` local only) |
| Regenerate contract types | `pnpm --filter contracts build` |
| Production build / start | `pnpm --filter gateway build` · `node dist/main.js` · `node dist/worker.js` |

---

## 11. Adding an Endpoint (checklist)

1. Contract first: add the operation to `packages/contracts/gateway.yaml` (contract PR, [API_CONTRACTS §8](../architecture/API_CONTRACTS.md)).
2. Add a row to the route registry and to [API_SPECIFICATION](API_SPECIFICATION.md).
3. Zod schema in `http/schemas/` matching the contract ([REQUEST_VALIDATION §6](REQUEST_VALIDATION.md)).
4. Authorization rule ([AUTHORIZATION_RULES](AUTHORIZATION_RULES.md)); add the route to the authz matrix test.
5. Module function with business rules ([BUSINESS_LOGIC](BUSINESS_LOGIC.md)); no Express types.
6. Respond with `respond.*` ([API_RESPONSE_FORMAT](API_RESPONSE_FORMAT.md)); new error codes go into the catalogue first.
7. Tests: unit (module), integration (route with real Mongo/Redis), contract (response validates), authz (foreign resource → 404).
8. Update the BFF allow-list if the Web calls it ([FRONTEND_API_INTEGRATION §3.1](../frontend/FRONTEND_API_INTEGRATION.md)).
