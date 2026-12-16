# Backend API Specification: Endpoint Implementation Map

| Field | Value |
|---|---|
| Document ID | BE-02 |
| Version | 1.0 (Draft) |
| Owner | DA-BE |
| Date | 2026-12-16 |
| Wire contract (source of truth) | `packages/contracts/gateway.yaml`, described in [architecture/API_SPECIFICATION](../architecture/API_SPECIFICATION.md) |
| Related | [BACKEND_ARCHITECTURE](BACKEND_ARCHITECTURE.md) · [AUTHORIZATION_RULES](AUTHORIZATION_RULES.md) · [REQUEST_VALIDATION](REQUEST_VALIDATION.md) · [API_RESPONSE_FORMAT](API_RESPONSE_FORMAT.md) · [BUSINESS_LOGIC](BUSINESS_LOGIC.md) · [AI_SYSTEM_DESIGN §8](../ai/AI_SYSTEM_DESIGN.md) |

> **Scope.** The architecture-level [API_SPECIFICATION](../architecture/API_SPECIFICATION.md) defines *what goes over the wire* (request/response bodies). This document defines *how each endpoint is implemented in the Gateway*: access, middleware, schema, module function, response helper and errors. Endpoint numbers (#) match the architecture catalogue. If the two disagree on wire shape, the contract wins and this map is fixed.

---

## 1. Route Registry

Every route MUST be declared through the registry so middleware order, authorization and tests are generated from one place.

```ts
// http/routes/registry.ts (sketch)
export type RouteDef = {
  id: string;                                    // "scans.get"
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  path: string;                                  // "/scans/:scanId"
  auth: "user" | "optionalUser" | "admin" | "streamToken" | "uploadToken" | "webhook" | "none";
  flag?: FlagName;                               // requireFlag
  rate: RateTier;                                // §3
  quota?: true; idempotent?: true;
  schemas: { params?: ZodType; query?: ZodType; body?: ZodType; headers?: ZodType };
  handler: (ctx: Ctx, input: ValidatedInput) => Promise<Reply>;   // calls one module function
  owned?: "scan" | "issue" | "job" | "repo";     // resource ownership check (AUTHORIZATION_RULES §4)
};
```

`registerRoutes(router, defs)` composes: `authenticate(auth)` → `denylist` → `authorize` → `rateLimit(rate)` → `quota?` → `idempotency?` → `validate(schemas)` → handler → `respond`. The authz matrix test and the OpenAPI route-coverage test iterate over the same `defs` array.

---

## 2. Endpoint Map

Legend for **Access**: 🔒 user · 👤 user or guest · 👑 admin · 🎫 token · 🪝 webhook signature · ⚙ internal. **Mods**: Q = quota, I = idempotency, F = feature flag.

### 2.1 Identity, config, analysis

| # | Method & path | Access | Rate | Mods | Schema (`http/schemas/`) | Module function | Success | Errors (beyond global) |
|---|---|---|---|---|---|---|---|---|
| 1 | `GET /me` | 🔒 | `read` | — | — | `account.getMe(ctx)` | 200 `{ user, limits, preferences, recent }` | — |
| 2 | `GET /config` | 👤 | `read` | — | — | `flags.publicConfig()` | 200 `{ flags, limits, languages }` | — |
| 3 | `POST /analyze` | 👤 | `analyze` / `guest-analyze` | Q, I | `analyze.body` | `analysis.analyzeSnippet(ctx, input)` | 200 `{ scan }` (guest: `persisted:false`) | `PAYLOAD_TOO_LARGE`, `UNSUPPORTED_LANGUAGE`, `LANGUAGE_AMBIGUOUS`, `PARSE_ERROR`, `QUOTA_EXCEEDED`, `GUEST_LIMIT_REACHED`, `ML_TIMEOUT` |
| 35 | `POST /client-errors` | 👤 | `beacon` | — | `clientErrors.body` | `telemetry.recordClientError(ctx, e)` | 204 | — |

### 2.2 Uploads and jobs (R2)

| # | Method & path | Access | Rate | Mods | Schema | Module function | Success | Errors |
|---|---|---|---|---|---|---|---|---|
| 10 | `POST /uploads/token` | 🔒 | `write` | F `uploads` | — | `jobs.issueUploadToken(ctx)` | 200 `{ uploadToken, expiresAt, maxFiles, maxBytes }` | — |
| 4 | `POST /uploads` | 🎫 upload | `write` | Q, I, F | `uploads.multipart` | `uploads.acceptUpload(ctx, files)` → `jobs.enqueueUploadScan` | 202 `{ job }` | `UPLOAD_TOO_LARGE`, `TOO_MANY_FILES`, `ZIP_UNSAFE`, `NO_SUPPORTED_FILES`, `TOKEN_REUSED` |
| 5 | `POST /jobs` | 🔒 | `write` | Q, I, F `repoScan` | `jobs.createRepoScan` | `jobs.enqueueRepoScan(ctx, input)` | 202 `{ job }` | `NOT_FOUND` (repo not linked), `CONFLICT` (active-job cap) |
| 6 | `GET /jobs/:jobId` | 🔒 owned job | `read` | — | `ids.jobParams` | `jobs.getState(ctx, jobId)` | 200 `{ job }` | — |
| 7 | `POST /jobs/:jobId/stream-token` | 🔒 owned job | `write` | — | `ids.jobParams` | `jobs.issueStreamToken(ctx, jobId)` | 200 `{ streamToken, expiresAt }` | — |
| 8 | `GET /jobs/:jobId/events?st=` | 🎫 stream `job:events` | `stream` | — | `jobs.eventsQuery` | `sse.attach(ctx, jobId, res, lastEventId)` | 200 `text/event-stream` | `TOKEN_REUSED`, `TOKEN_EXPIRED` |
| 9 | `POST /jobs/:jobId/cancel` | 🔒 owned job | `write` | — | `ids.jobParams` | `jobs.cancel(ctx, jobId)` | 202 `{ job }` | `CONFLICT` (already finished) |

### 2.3 Scans, issues, feedback

| # | Method & path | Access | Rate | Mods | Schema | Module function | Success | Errors |
|---|---|---|---|---|---|---|---|---|
| 11 | `GET /scans` | 🔒 | `read` | — | `scans.listQuery` | `history.listScans(ctx, q)` | 200 `{ items, nextCursor }` | — |
| 12 | `GET /scans/:scanId` | 🔒 owned scan | `read` | — | `scans.getQuery` (`include`) | `scans.getScan(ctx, id, include)` | 200 `{ scan }` | — |
| 13 | `GET /scans/:scanId/issues` | 🔒 owned scan | `read` | — | `issues.listQuery` | `issues.list(ctx, scanId, q)` | 200 `{ items, nextCursor }` | — |
| 14 | `GET /scans/:scanId/code` | 🔒 owned scan | `read` | — | `ids.scanParams` | `scans.getCode(ctx, id)` | 200 `{ files, source: "transient"\|"stored", expiresAt? }` | `EXPLAIN_UNAVAILABLE` (code not available) |
| 15 | `POST /scans/:scanId/reevaluate` | 🔒 owned scan | `write` | — | `scans.reevaluateBody` | `scans.reevaluate(ctx, id, policy)` | 200 `{ scan }` | — |
| 16 | `GET /scans/:scanId/diff` | 🔒 owned scan | `read` | — | `ids.scanParams` | `diff.compareWithParent(ctx, id)` | 200 `{ parentScanId, risk, fixed, new, persisting, … }` | `NOT_FOUND` (no parent) |
| 17 | `POST /scans/:scanId/rescan` | 🔒 owned scan | `analyze` | Q, I | `analyze.body` | `analysis.rescan(ctx, parentId, input)` | 200 `{ scan }` | as #3 |
| 18 | `DELETE /scans/:scanId` | 🔒 owned scan | `write` | — | `ids.scanParams` | `scans.deleteScan(ctx, id)` | 204 | — |
| 19 | `GET /scans/:scanId/export` | 🔒 owned scan | `export` | F (per format) | `exports.query` | `exports.stream(ctx, id, format, res)` | 200 file stream | — |
| 20 | `POST /issues/:issueId/explain` | 🔒 owned issue | `explain` | F `mlExplain` | `explain.body` | `explain.forIssue(ctx, issueId, models)` | 200 `{ cached, shap, attributions }` | `EXPLAIN_UNAVAILABLE`, `ML_UNAVAILABLE`, `ML_TIMEOUT` |
| 21 | `PUT /issues/:issueId/feedback` | 🔒 owned issue | `write` | — | `feedback.body` | `feedback.setVerdict(ctx, issueId, v)` | 200 `{ feedback, issue }` | — |
| 22 | `DELETE /issues/:issueId/feedback` | 🔒 owned issue | `write` | — | `ids.issueParams` | `feedback.clearVerdict(ctx, issueId)` | 200 `{ issue }` | — |

### 2.4 Dashboard, history, insights, preferences, search

| # | Method & path | Access | Rate | Schema | Module function | Success |
|---|---|---|---|---|---|---|
| 23 | `GET /dashboard/summary` | 🔒 | `read` | `dashboard.query` | `history.dashboardSummary(ctx, q)` | 200 `{ kpis, latestScan, recent, trend, byCategory }` |
| 24 | `GET /history/trends` | 🔒 | `read` | `trends.query` | `history.trends(ctx, range)` | 200 `{ range, points, byCategory, byLanguage }` |
| 25 | `GET /insights/weaknesses` | 🔒 | `read` | — | `insights.list(ctx)` | 200 `{ items }` |
| 26 | `GET /preferences` | 🔒 | `read` | — | `preferences.get(ctx)` | 200 `{ preferences }` |
| 27 | `PATCH /preferences` | 🔒 | `write` | `preferences.patch` | `preferences.update(ctx, patch)` | 200 `{ preferences }` |
| 28 | `POST /search/similar` | 🔒 (F `semanticSearch`) | `search` | `search.body` | `search.similar(ctx, input)` | 200 `{ results }` |

### 2.5 GitHub and repositories (R2)

| # | Method & path | Access | Rate | Schema | Module function | Success | Errors |
|---|---|---|---|---|---|---|---|
| 29 | `GET /integrations/github/install-url` | 🔒 (F `repoScan`) | `write` | — | `github.installUrl(ctx)` | 200 `{ url }` | — |
| 30 | `GET /integrations/github/callback` | 🔒 | `write` | `github.callbackQuery` | `github.completeInstall(ctx, q)` | 302 → `${PUBLIC_WEB_URL}/repos?connected=1` | `VALIDATION_ERROR` (bad/expired `state`) |
| 31 | `GET /repos` | 🔒 | `read` | — | `github.listRepos(ctx)` | 200 `{ items }` | — |
| 32 | `GET /repos/:repoId/branches` | 🔒 owned repo | `read` | `ids.repoParams` | `github.listBranches(ctx, repoId)` | 200 `{ items }` | `GITHUB_UNAVAILABLE`, `GITHUB_RATE_LIMITED` |
| 33 | `PATCH /repos/:repoId` | 🔒 owned repo | `write` | `repos.patch` | `github.updateRepoLink(ctx, repoId, patch)` | 200 `{ repo }` | — |
| — | `POST /webhooks/github` | 🪝 | `webhook` | raw body + headers | `github.handleWebhook(delivery)` | 202 / 200 duplicate | 401 bad signature, 400 malformed |

### 2.6 Account and AI assistance

| # | Method & path | Access | Rate | Schema | Module function | Success |
|---|---|---|---|---|---|---|
| 34 | `DELETE /account` | 🔒 | `write` | `account.deleteBody` (`confirm: "delete my account"`) | `account.requestDeletion(ctx)` | 202 `{ job }` |
| 45 | `DELETE /account/stored-code` | 🔒 | `write` | — | `account.deleteStoredCode(ctx)` | 204 |
| A1 | `PUT /assist/consent` | 🔒 (F `assist`) | `write` | `assist.consent` | `assist.setConsent(ctx, input)` | 200 `{ consent }` |
| A2 | `POST /assist/stream-token` (proposed, OQ-30) | 🔒 (F `assist`) | `write` | `assist.streamTokenBody` | `assist.issueStreamToken(ctx, input)` | 200 `{ streamToken, expiresAt }` |
| A3 | `POST /assist/explain` | 🎫 stream `assist:explain` or 🔒 (non-streamed fallback) | `assist` | `assist.explainBody` | `assist.explain(ctx, issueId, sink)` | 200 SSE or `{ explanation }` |
| A4 | `POST /assist/fix` | same as A3 (R3) | `assist` | `assist.fixBody` | `assist.fix(ctx, input, sink)` | 200 SSE |
| A5 | `POST /assist/summary` | 🔒 (R3) | `assist` | `assist.summaryBody` | `assist.summary(ctx, scanId)` | 200 `{ summary }` |
| A6 | `POST /assist/triage` | 🔒 (R3) | `write` | `assist.triageBody` | `assist.enqueueTriage(ctx, input)` | 202 `{ job }` |
| A7 | `PUT /assist/interactions/:id/feedback` | 🔒 owned interaction | `write` | `assist.feedbackBody` | `assist.rate(ctx, id, input)` | 200 `{ feedback }` |

AI error codes: `AI_CONSENT_REQUIRED` 403, `AI_BUDGET_EXCEEDED` 429, `AI_UNAVAILABLE` 503, `AI_OUTPUT_REJECTED` 422 ([AI_SYSTEM_DESIGN §8](../ai/AI_SYSTEM_DESIGN.md)). Chat (`/assist/threads`) and lessons follow the same pattern when F-19 is scheduled.

### 2.7 Admin (👑, all audited for writes)

| # | Method & path | Rate | Schema | Module function | Success |
|---|---|---|---|---|---|
| 36 | `GET /admin/overview` | `admin` | — | `admin.overview()` | 200 `{ services, traffic, users, cache, queues, ai }` |
| 37 | `GET /admin/queues` | `admin` | `admin.queuesQuery` | `admin.queues(q)` | 200 `{ queues, failed: { items, nextCursor } }` |
| 38 | `POST /admin/jobs/:jobId/retry` | `admin` | `ids.jobParams` | `admin.retryJob(ctx, jobId)` | 202 `{ job }` |
| 39 | `DELETE /admin/jobs/:jobId` | `admin` | `ids.jobParams` | `admin.discardJob(ctx, jobId)` | 204 |
| 40 | `GET /admin/users` | `admin` | `admin.usersQuery` | `admin.searchUsers(q)` | 200 `{ items, nextCursor }` |
| 41 | `PATCH /admin/users/:userId` | `admin` | `admin.userPatch` | `admin.updateUser(ctx, userId, patch)` | 200 `{ user }` |
| 42 | `GET /admin/models` | `admin` | — | `admin.models()` | 200 `{ modelSet, models, metrics, histogram }` |
| 43 | `POST /admin/feedback-exports` | `admin` | `admin.exportBody` | `admin.startFeedbackExport(ctx, input)` | 202 `{ job }` |
| A8 | `GET /admin/ai/usage` | `admin` | `admin.aiUsageQuery` | `admin.aiUsage(q)` | 200 `{ spend, cap, requests, fallbackRate }` |

### 2.8 Operational (not under `/api/v1`)

| # | Path | Access | Behaviour |
|---|---|---|---|
| 44 | `GET /healthz` | none | 200 if the process is up |
| 44 | `GET /readyz` | none | 200 when Mongo and Redis respond; body lists dependency status incl. ML (ML down ⇒ still 200, `degraded`) |
| 44 | `GET /metrics` | ⚙ internal port only | Prometheus format; never exposed publicly |
| 44 | `GET /version` | none | `{ sha, modelSet, builtAt }`; used by deploy verification ([DEPLOYMENT §5](../operations/DEPLOYMENT.md)) |

---

## 3. Rate-Limit Tiers

Tier values, subjects, quotas and abuse blocks are defined in [RATE_LIMITING §2–4](../security/RATE_LIMITING.md). The tier column in §2 is the route's binding; the registry generates both.

---

## 4. Router Files

| File | Routes |
|---|---|
| `routes/v1/me.ts` | #1, #2, #35 |
| `routes/v1/analyze.ts` | #3, #17 |
| `routes/v1/uploads.ts` | #4, #10 |
| `routes/v1/jobs.ts` | #5 – #9 |
| `routes/v1/scans.ts` | #11 – #16, #18, #19 |
| `routes/v1/issues.ts` | #20 – #22 |
| `routes/v1/dashboard.ts` | #23 – #25 |
| `routes/v1/preferences.ts` | #26, #27 |
| `routes/v1/search.ts` | #28 |
| `routes/v1/integrations.ts` | #29 – #33 |
| `routes/v1/account.ts` | #34 |
| `routes/v1/assist.ts` | A1 – A7 |
| `routes/v1/admin.ts` | #36 – #43, A8 |
| `routes/webhooks.ts` | GitHub webhooks |
| `routes/health.ts` | #44 |

---

## 5. Example Handler

```ts
// routes/v1/scans.ts (sketch)
export const scanRoutes: RouteDef[] = [
  {
    id: "scans.reevaluate", method: "POST", path: "/scans/:scanId/reevaluate",
    auth: "user", rate: "write", owned: "scan",
    schemas: { params: ScanParams, body: ReevaluateBody },
    handler: async (ctx, { params, body }) =>
      respond.ok("scan", await scans.reevaluate(ctx, params.scanId, body.policy)),
  },
  {
    id: "scans.delete", method: "DELETE", path: "/scans/:scanId",
    auth: "user", rate: "write", owned: "scan",
    schemas: { params: ScanParams },
    handler: async (ctx, { params }) => { await scans.deleteScan(ctx, params.scanId); return respond.noContent(); },
  },
];
```

---

## 6. Verification

| Check | Command |
|---|---|
| Every registry route exists in `gateway.yaml` and vice versa | `pnpm --filter gateway test:contract -- openapi-routes` |
| Every response validates against the contract | `pnpm --filter gateway test:int` (response validator on in test mode) |
| Every 🔒 route returns 404 for another user's resource | `pnpm --filter gateway test:int -- authz-matrix` |
| Every 👑 route returns 403 for a non-admin | same suite |
