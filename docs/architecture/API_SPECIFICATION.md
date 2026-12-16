# API Specification: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-05 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Source of truth | `packages/contracts/gateway.yaml` and `packages/contracts/ml.yaml` (OpenAPI 3.1), generated from this spec in P0 |
| Related | [ERROR_HANDLING](ERROR_HANDLING.md) · [AUTHENTICATION](AUTHENTICATION.md) · [DATA_FLOW](DATA_FLOW.md) · [ADR-0024](ADR/0024-api-conventions.md) |

> Implementation map (route → middleware → schema → module → errors): [backend/API_SPECIFICATION](../backend/API_SPECIFICATION.md). Response conventions: [backend/API_RESPONSE_FORMAT](../backend/API_RESPONSE_FORMAT.md).

---

## 1. APIs at a Glance

| API | Base URL | Audience | Auth |
|---|---|---|---|
| **Gateway public API** | `https://api.<domain>/api/v1` | Web BFF (server-side), browser for SSE and uploads only | Bearer JWT · stream token · upload token · guest |
| **Gateway webhooks** | `https://api.<domain>/webhooks/github` | GitHub | HMAC signature |
| **ML internal API** | `http://ml.internal:8000/v1` | Gateway API and Worker only | Service JWT |
| **Auth endpoints** | `https://<domain>/api/auth/*` | Browser (Better Auth) | Cookies; documented by Better Auth |

---

## 2. Conventions

| Topic | Rule |
|---|---|
| Format | JSON (`application/json; charset=utf-8`), UTF-8; field names **camelCase** (Gateway) and **snake_case** (ML, converted at the Gateway boundary) |
| IDs | Opaque prefixed strings: `scn_…` scan, `iss_…` issue, `job_…` job, `fbk_…` feedback, `rpo_…` repo link, `usr_…` user (admin views) |
| Times | ISO 8601 UTC (`2026-12-16T05:30:00Z`) |
| Versioning | Path (`/api/v1`). Additive changes only within v1 (NFR-CMP-03) |
| Pagination | Cursor-based: `?limit=20&cursor=<opaque>` → `{ items, nextCursor }`; `limit` 1–100, default 20 |
| Sorting | `?sort=-createdAt` (prefix `-` = descending); allow-listed fields per endpoint |
| Filtering | Explicit query params (e.g. `language=c&minRisk=50&from=…&to=…`) |
| Partial responses | `?include=issues,models,files` on scan detail |
| Request ID | `X-Request-Id` accepted (≤ 64 chars, `[A-Za-z0-9-_]`) or generated; always echoed |
| Idempotency | `Idempotency-Key` (UUID v4) on `POST /analyze`, `POST /jobs`, `POST /uploads` |
| Rate-limit headers | `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset`; `Retry-After` on 429 |
| Errors | Envelope in §3; catalogue in [ERROR_HANDLING](ERROR_HANDLING.md) |
| Body limits | JSON 256 KB; uploads per §6.3; webhooks 25 MB (raw) |
| Compression | `gzip`/`br` for responses > 1 KB (except SSE) |

---

## 3. Error Envelope

```json
{
  "error": {
    "code": "PAYLOAD_TOO_LARGE",
    "message": "Snippet too large (max 2,000 lines). Try uploading files instead.",
    "details": { "limitLines": 2000, "actualLines": 2412 },
    "retryable": false,
    "requestId": "req_01JF5W3Q8M2Z",
    "docs": "https://<domain>/docs/errors#PAYLOAD_TOO_LARGE"
  }
}
```

---

## 4. Shared Schemas

```ts
type Language = "c" | "cpp" | "python" | "javascript";
type Severity = "low" | "medium" | "high" | "critical";
type Policy = "balanced" | "precision" | "recall";
type ModelName = "codebert" | "xgboost" | "gboost";

interface Range { startLine: number; startCol: number; endLine: number; endCol: number } // 1-based

interface ModelOutput { prob: number; label: 0 | 1; confidence: number; latencyMs: number; version: string }

interface UnitResult {
  id: string; file: string | null; name: string; kind: "function" | "method" | "module";
  startLine: number; endLine: number; risk: number;                // 0–100
  models: Record<ModelName, ModelOutput | null>;                    // null when degraded
  ensemble: { prob: number; label: 0 | 1; threshold: number; policy: Policy;
              weights: Record<ModelName, number>; agreement: "3/3" | "2/3" | "1/3" } | null;
}

interface Issue {
  id: string; file: string | null; unitId: string; range: Range;
  source: "rule" | "model" | "ensemble"; ruleId?: string; cwe?: string; category: string;
  severity: Severity; confidence: number; message: string; remediation?: string;
  fingerprint: string; status: "open" | "confirmed" | "false_positive" | "wont_fix" | "fixed";
  suppressed: boolean;
}

interface ScanSummary {
  id: string; title: string; source: "snippet" | "upload" | "repo" | "pr";
  language: Language | "mixed"; status: "queued" | "running" | "completed" | "failed" | "cancelled";
  degraded: boolean; cached: boolean; riskScore: number | null;
  issueCounts: Record<Severity | "suppressed", number>; createdAt: string; completedAt?: string;
}

interface Scan extends ScanSummary {
  policy: Policy; modelSet: string; modelVersions: Record<ModelName | "rules", string>;
  stats: { files: number; units: number; loc: number; skippedFiles: number };
  modelSummary: { /* per DATABASE_SCHEMA §6.3 */ };
  parentScanId?: string; codeAvailable: boolean;                 // ADR-0014
  units?: UnitResult[]; issues?: Page<Issue>; files?: FileSummary[];
  timings: { totalMs: number; mlMs?: number };
}

interface Page<T> { items: T[]; nextCursor: string | null }
```

---

## 5. Endpoint Catalogue (Gateway `/api/v1`)

Legend: 🔒 user JWT · 👑 admin · 👤 guest allowed · 🎫 stream/upload token · R = release

| # | Method | Path | Auth | R | FR | Summary |
|---|---|---|---|---|---|---|
| 1 | GET | `/me` | 🔒 | R1 | FR-AUTH-03 | Current user, role, limits, preferences |
| 2 | GET | `/config` | 👤 | R1 | — | Public flags, limits, supported languages |
| 3 | POST | `/analyze` | 🔒 👤 | R1 | FR-ANL-05 | Synchronous snippet analysis |
| 4 | POST | `/uploads` | 🎫 | R2 | FR-ANL-06 | Upload files / ZIP → job |
| 5 | POST | `/jobs` | 🔒 | R2 | FR-ANL-08 | Create repo scan job |
| 6 | GET | `/jobs/{jobId}` | 🔒 | R2 | FR-ANL-08 | Job state (polling) |
| 7 | POST | `/jobs/{jobId}/stream-token` | 🔒 | R2 | FR-ANL-09 | Issue a 60 s SSE token |
| 8 | GET | `/jobs/{jobId}/events` | 🎫 | R2 | FR-ANL-09 | SSE progress stream |
| 9 | POST | `/jobs/{jobId}/cancel` | 🔒 | R2 | FR-ANL-13 | Cancel job |
| 10 | POST | `/uploads/token` | 🔒 | R2 | FR-ANL-06 | Issue a 5 min upload token |
| 11 | GET | `/scans` | 🔒 | R1 | FR-HIST-02 | List scans (filters, cursor) |
| 12 | GET | `/scans/{scanId}` | 🔒 | R1 | FR-RES-01 | Scan detail (`include=`) |
| 13 | GET | `/scans/{scanId}/issues` | 🔒 | R1 | FR-RES-03 | Issues (filter/sort/cursor) |
| 14 | GET | `/scans/{scanId}/code` | 🔒 | R1 | ADR-0014 | Stored or transient code if available |
| 15 | POST | `/scans/{scanId}/reevaluate` | 🔒 | R1 | FR-ML-08 | Re-apply a policy (no model re-run) |
| 16 | GET | `/scans/{scanId}/diff` | 🔒 | R2 | FR-HIST-05 | Fixed / new / persisting vs parent |
| 17 | POST | `/scans/{scanId}/rescan` | 🔒 | R2 | FR-HIST-05 | Re-scan with new code (links parent) |
| 18 | DELETE | `/scans/{scanId}` | 🔒 | R1 | FR-HIST-06 | Delete scan |
| 19 | GET | `/scans/{scanId}/export` | 🔒 | R2 | FR-EXP-01–03 | `?format=json\|sarif\|pdf&includeSuppressed=false` |
| 20 | POST | `/issues/{issueId}/explain` | 🔒 | R2 | FR-RES-05/06 | SHAP + IG (`models=` filter) |
| 21 | PUT | `/issues/{issueId}/feedback` | 🔒 | R2 | FR-MEM-01 | Set verdict |
| 22 | DELETE | `/issues/{issueId}/feedback` | 🔒 | R2 | FR-MEM-01 | Clear verdict (undo) |
| 23 | GET | `/dashboard/summary` | 🔒 | R1 | FR-DASH-01/03 | KPIs + latest scan + trend points |
| 24 | GET | `/history/trends` | 🔒 | R1 | FR-HIST-03 | `?range=7d\|30d\|90d` |
| 25 | GET | `/insights/weaknesses` | 🔒 | R2 | FR-MEM-03/04 | Recurring weaknesses |
| 26 | GET | `/preferences` | 🔒 | R1 | FR-PREF-01 | Read |
| 27 | PATCH | `/preferences` | 🔒 | R1 | FR-PREF-01 | Partial update |
| 28 | POST | `/search/similar` | 🔒 | R2 | FR-SRCH-01 | Similar units |
| 29 | GET | `/integrations/github/install-url` | 🔒 | R2 | FR-INT-01 | GitHub App install link (with `state`) |
| 30 | GET | `/integrations/github/callback` | 🔒 | R2 | FR-INT-01 | Post-install callback |
| 31 | GET | `/repos` | 🔒 | R2 | FR-INT-01 | Linked repos |
| 32 | GET | `/repos/{repoId}/branches` | 🔒 | R2 | FR-INT-01 | Branches |
| 33 | PATCH | `/repos/{repoId}` | 🔒 | R2 | FR-INT-04 | Toggle PR bot |
| 34 | DELETE | `/account` | 🔒 | R2 | FR-AUTH-06 | Start account purge |
| 45 | DELETE | `/account/stored-code` | 🔒 | R1 | FR-HIST-06 | Delete all opt-in stored code (`scan_sources`); scans remain ([USER_MEMORY_LIFECYCLE §4](../data/USER_MEMORY_LIFECYCLE.md)) |
| 35 | POST | `/client-errors` | 👤 | R1 | NFR-OBS-01 | Frontend error beacon (rate-limited) |
| 36 | GET | `/admin/overview` | 👑 | R1 | FR-ADM-01 | Health, RPM, error rate, active users |
| 37 | GET | `/admin/queues` | 👑 | R2 | FR-ADM-02 | Depth + failed jobs |
| 38 | POST | `/admin/jobs/{jobId}/retry` | 👑 | R2 | FR-ADM-02 | Retry |
| 39 | DELETE | `/admin/jobs/{jobId}` | 👑 | R2 | FR-ADM-02 | Discard |
| 40 | GET | `/admin/users` | 👑 | R2 | FR-ADM-03 | Search users |
| 41 | PATCH | `/admin/users/{userId}` | 👑 | R2 | FR-ADM-03 | Disable/enable, quota |
| 42 | GET | `/admin/models` | 👑 | R2 | FR-ADM-04 | Versions, metrics, prediction histogram |
| 43 | POST | `/admin/feedback-exports` | 👑 | R2 | FR-MEM-05 | Start JSONL export job |
| 44 | GET | `/healthz` · `/readyz` · `/metrics` | none / internal | R1 | FR-SYS-01 | Probes; metrics on internal port only |

---

## 6. Endpoint Details

### 6.1 `POST /analyze`

**Request**
```json
{
  "code": "int copy(char *src) {\n  char buf[16];\n  strcpy(buf, src);\n  return 0;\n}\n",
  "language": "auto",
  "title": "copy.c",
  "options": { "policy": "balanced" }
}
```

| Field | Type | Rules |
|---|---|---|
| `code` | string | Required; ≤ 2,000 lines and ≤ 200 KB † |
| `language` | `Language \| "auto"` | Default `auto` |
| `title` | string | Optional, ≤ 120 chars |
| `options.policy` | Policy | Default from preferences |
| Query `guest=true` | boolean | Only via BFF for unauthenticated users |

**200 OK**
```json
{
  "scan": {
    "id": "scn_675f3c2a9b1e4a0012ab34cd",
    "title": "copy.c", "source": "snippet", "language": "c",
    "status": "completed", "degraded": false, "cached": false,
    "riskScore": 82, "policy": "balanced", "modelSet": "2027.01.0",
    "modelVersions": { "codebert": "1.0.0", "xgboost": "1.0.0", "gboost": "1.0.0", "rules": "2027.01" },
    "issueCounts": { "critical": 0, "high": 1, "medium": 0, "low": 0, "suppressed": 0 },
    "stats": { "files": 1, "units": 1, "loc": 5, "skippedFiles": 0 },
    "codeAvailable": true,
    "units": [ { "id": "u_1-5", "file": null, "name": "copy", "kind": "function", "startLine": 1, "endLine": 5, "risk": 82,
      "models": { "codebert": { "prob": 0.88, "label": 1, "confidence": 0.76, "latencyMs": 41, "version": "1.0.0" },
                  "xgboost": { "prob": 0.79, "label": 1, "confidence": 0.58, "latencyMs": 2, "version": "1.0.0" },
                  "gboost":  { "prob": 0.74, "label": 1, "confidence": 0.48, "latencyMs": 3, "version": "1.0.0" } },
      "ensemble": { "prob": 0.83, "label": 1, "threshold": 0.47, "policy": "balanced",
                    "weights": { "codebert": 0.5, "xgboost": 0.3, "gboost": 0.2 }, "agreement": "3/3" } } ],
    "issues": { "items": [ { "id": "iss_…", "file": null, "unitId": "u_1-5",
      "range": { "startLine": 3, "startCol": 3, "endLine": 3, "endCol": 19 },
      "source": "rule", "ruleId": "c.unsafe-strcpy", "cwe": "CWE-120", "category": "memory-safety",
      "severity": "high", "confidence": 0.95,
      "message": "strcpy into fixed-size buffer 'buf' without a bounds check.",
      "remediation": "Check the length first or use a bounded copy (e.g. snprintf / strlcpy).",
      "fingerprint": "fp1_a91f…", "status": "open", "suppressed": false } ], "nextCursor": null },
    "timings": { "totalMs": 412, "mlMs": 288 },
    "createdAt": "2026-12-16T05:30:00Z", "completedAt": "2026-12-16T05:30:00Z"
  }
}
```
*Numbers are illustrative of shape only.* `confidence` = `|2·prob − 1|` for model outputs.

**Errors:** `VALIDATION_ERROR`, `PAYLOAD_TOO_LARGE`, `UNSUPPORTED_LANGUAGE`, `LANGUAGE_AMBIGUOUS` (asks the user to confirm; `details.candidates`), `PARSE_ERROR` (`details.line`), `RATE_LIMITED`, `QUOTA_EXCEEDED`, `GUEST_LIMIT_REACHED`, `ML_TIMEOUT`, `IDEMPOTENCY_*`. ML unavailability is **not** an error: 200 with `degraded: true`.

Guest responses omit `scan.id` (nothing is persisted) and set `"persisted": false`.

### 6.2 `POST /scans/{scanId}/reevaluate`

```json
{ "policy": "precision" }
```
→ `200 { "scan": Scan }`. Thresholds come from the scan's `modelSet` (stored calibrated probabilities), so models are not re-run.

### 6.3 Uploads: `POST /uploads/token` → `POST /uploads`

1. BFF: `POST /uploads/token` → `{ "uploadToken": "ut_…", "expiresAt": "…", "maxFiles": 50, "maxBytes": 10485760 }`
2. Browser: `POST /uploads` (`multipart/form-data`, header `Authorization: Upload ut_…`, `Idempotency-Key`)
   - parts: `files[]` (≤ 50) **or** `archive` (one `.zip`), plus `meta` JSON `{ "title": "…", "policy": "balanced" }`
3. → `202 Accepted`
```json
{ "job": { "id": "job_…", "scanId": "scn_…", "status": "queued", "acceptedFiles": 37, "skippedFiles": [ { "path": "logo.png", "reason": "EXTENSION_NOT_ALLOWED" } ] } }
```
Errors: `UPLOAD_TOO_LARGE`, `TOO_MANY_FILES`, `ZIP_UNSAFE` (`details.reason`: `RATIO` | `TRAVERSAL` | `SYMLINK` | `NESTED_ARCHIVE` | `CORRUPT`), `NO_SUPPORTED_FILES`.

### 6.4 `POST /jobs` (repo scan)

```json
{ "type": "repo-scan", "repoId": "rpo_…", "ref": "main",
  "filters": { "include": ["src/**"], "exclude": ["**/vendor/**"] }, "options": { "policy": "balanced" },
  "confirm": true }
```
- With `confirm: false` → `200 { "plan": { "files": 612, "willScan": 500, "truncated": true } }` (UC-04 step 3).
- With `confirm: true` → `202 { "job": { "id": "job_…", "scanId": "scn_…", "status": "queued" } }`.

### 6.5 `GET /jobs/{jobId}`

```json
{ "job": { "id": "job_…", "scanId": "scn_…", "type": "repo-scan", "status": "running",
  "progress": { "phase": "inference", "done": 34, "total": 120, "file": "src/net/parse.c" },
  "attempts": 1, "createdAt": "…", "updatedAt": "…" } }
```

### 6.6 SSE: `GET /jobs/{jobId}/events?st=<streamToken>`

- Get the token first: `POST /jobs/{jobId}/stream-token` → `{ "streamToken": "st_…", "expiresAt": "…(60 s)" }`. Single use, bound to `jobId` and `userId`.
- Response `200 text/event-stream`:

```
retry: 3000

id: 41
event: progress
data: {"jobId":"job_…","phase":"inference","done":34,"total":120,"file":"src/net/parse.c"}

id: 42
event: partial
data: {"file":"src/net/parse.c","risk":71,"issues":3}

: ping

id: 97
event: completed
data: {"jobId":"job_…","scanId":"scn_…","riskScore":64}
```
Event types: `state` (first event, catch-up), `progress`, `partial`, `completed`, `failed` (`{code,message,retryable}`), `cancelled`.

### 6.7 `GET /scans`

Query: `limit`, `cursor`, `sort` (`-createdAt` | `-riskScore`), `q` (title search), `language`, `source`, `minRisk`, `from`, `to`, `category`.
→ `200 { "items": ScanSummary[], "nextCursor": "…" }`

### 6.8 `GET /scans/{scanId}/issues`

Query: `limit` (≤ 100), `cursor`, `severity` (multi), `category` (multi), `source` (multi), `file`, `unitId`, `model` (flagged by model, FR-MOD-05), `includeSuppressed` (default false), `sort` (`-severity` default, `file`, `line`).

### 6.9 `GET /scans/{scanId}/diff`

```json
{ "parentScanId": "scn_…", "risk": { "before": 72, "after": 58, "delta": -14 },
  "modelSetChanged": false,
  "fixed": Issue[], "new": Issue[], "persisting": Issue[] }
```
Limits each list to 200 items with `truncated` flags.

### 6.10 `PUT /issues/{issueId}/feedback`

```json
{ "verdict": "false_positive", "note": "Length is checked by the caller." }
```
→ `200 { "feedback": { "id": "fbk_…", "verdict": "false_positive", "updatedAt": "…" }, "issue": { "status": "false_positive", "suppressed": true } }`

### 6.11 `POST /issues/{issueId}/explain`

```json
{ "models": ["xgboost", "gboost", "codebert"] }
```
→ `200`
```json
{
  "cached": false,
  "shap": { "xgboost": { "base": 0.31, "top": [ { "feature": "risky_api.strcpy", "label": "Calls to strcpy", "value": 1, "contribution": 0.22 } ] },
            "gboost": { "base": 0.29, "top": [ … ] } },
  "attributions": { "codebert": { "window": { "startLine": 1, "endLine": 5 }, "tokens": [ { "text": "strcpy", "line": 3, "col": 3, "score": 0.91 } ] } }
}
```
Errors: `EXPLAIN_UNAVAILABLE` (degraded scan or code not available), `ML_TIMEOUT`.

### 6.12 `GET /dashboard/summary?range=30d`

```json
{ "kpis": { "scans": 18, "avgRisk": 41, "openIssues": 23, "fixRate": 0.38 },
  "latestScan": ScanSummary, "recent": ScanSummary[],
  "trend": [ { "date": "2026-12-01", "avgRisk": 52, "scans": 2 } ],
  "byCategory": [ { "category": "memory-safety", "count": 9 } ] }
```
`fixRate` = issues marked `fixed` (via diff) ÷ all non-suppressed issues in range.

### 6.13 `PATCH /preferences`

```json
{ "policy": "precision", "minSeverity": "medium", "saveCode": false, "theme": "dark" }
```
→ `200 { "preferences": Preferences }`. Unknown fields → `VALIDATION_ERROR`.

### 6.14 `POST /search/similar`

```json
{ "unitRef": { "scanId": "scn_…", "unitId": "u_1-5" }, "k": 10, "scope": ["corpus", "mine"] }
```
→ `200 { "results": [ { "source": "corpus", "similarity": 0.87, "language": "c", "label": "vulnerable", "cwe": "CWE-120", "snippet": "…", "ref": null } ] }`. Own results include `ref: { scanId, unitId }`, never another user's.

### 6.15 Admin: `PATCH /admin/users/{userId}`

```json
{ "disabled": true, "reason": "Abuse of guest limits", "dailyQuota": 20 }
```
→ `200 { "user": AdminUserView }`; writes an `audit_logs` entry.

---

## 7. Webhooks: `POST /webhooks/github`

| Header | Use |
|---|---|
| `X-GitHub-Event` | `pull_request`, `installation`, `installation_repositories`, `ping` |
| `X-GitHub-Delivery` | Dedupe key |
| `X-Hub-Signature-256` | HMAC-SHA256 of the raw body |

| Event / action | Handling |
|---|---|
| `ping` | 200 |
| `installation.created/deleted/suspend/unsuspend` | Upsert / delete `github_installations` |
| `installation_repositories.added/removed` | Update `repo_links` |
| `pull_request.opened/synchronize/reopened` | If repo linked and `prBotEnabled` → enqueue `pr-scan` → `202` |
| others | 202 ignored |

Responses: `202` accepted, `200` duplicate, `401` bad signature, `400` malformed. Always respond within 10 s.

---

## 8. ML Internal API (`/v1`)

> Service implementation: [ml/MODEL_SERVING](../ml/MODEL_SERVING.md); step-by-step pipeline and full response fields (`min_policy`, `agreement`, `skipped`, …): [ml/INFERENCE_PIPELINE](../ml/INFERENCE_PIPELINE.md).

All requests carry `Authorization: Bearer <service JWT>` (`iss=codesentinel-gateway`, `aud=codesentinel-ml`, `exp ≤ 60 s`) and `X-Request-Id`, `traceparent`.

| Method | Path | Purpose | Timeout (caller) |
|---|---|---|---|
| POST | `/v1/analyze` | One snippet / file | 15 s |
| POST | `/v1/analyze/batch` | Many files/units (≤ 64 units) | 60 s |
| POST | `/v1/segment` | Units only (for planning and PR mapping) | 10 s |
| POST | `/v1/explain` | SHAP + IG for one unit | 20 s |
| POST | `/v1/embed` | *Deprecated, not implemented*: code-unit embeddings come from voyage-code-4 (ADR-0029) | — |
| POST | `/v1/embed/text` | Local fallback text embedder (voyage-4-nano) | 30 s |
| POST | `/v1/verify-patch` | Verify an AI-proposed patch ([TOOL_DEFINITIONS](../ai/TOOL_DEFINITIONS.md)) | 15 s |
| GET | `/v1/models` | Active model set, versions, thresholds, metrics ref | 2 s |
| GET | `/healthz`, `/readyz` | Probes (`readyz` = models loaded) | 1 s |

### 8.1 `POST /v1/analyze`

```json
{ "code": "…", "language": "auto", "file": null, "rule_packs": ["c-core"], "return_unit_code": false }
```
→
```json
{
  "language": "c", "language_confidence": 0.98,
  "model_set": "2027.01.0",
  "units": [ { "id": "u_1-5", "name": "copy", "kind": "function", "start_line": 1, "end_line": 5, "unit_hash": "…",
               "scores": { "codebert": { "prob_raw": 0.91, "prob_cal": 0.88, "latency_ms": 41, "windows": 1 },
                           "xgboost":  { "prob_raw": 0.83, "prob_cal": 0.79, "latency_ms": 2 },
                           "gboost":   { "prob_raw": 0.77, "prob_cal": 0.74, "latency_ms": 3 } },
               "ensemble": { "prob": 0.83, "weights": { "codebert": 0.5, "xgboost": 0.3, "gboost": 0.2 },
                             "thresholds": { "balanced": 0.47, "precision": 0.66, "recall": 0.31 } },
               "risk": 82, "features_digest": "…" } ],
  "findings": [ { "source": "rule", "rule_id": "c.unsafe-strcpy", "cwe": "CWE-120", "category": "memory-safety",
                  "severity": "high", "confidence": 0.95, "message": "…", "remediation": "…",
                  "range": { "start_line": 3, "start_col": 3, "end_line": 3, "end_col": 19 },
                  "unit_id": "u_1-5", "fingerprint": "fp1_…" } ],
  "timings_ms": { "detect": 3, "parse": 6, "rules": 12, "features": 4, "infer": 51, "total": 80 }
}
```
ML errors: `400 VALIDATION_ERROR`, `413 PAYLOAD_TOO_LARGE`, `422 UNSUPPORTED_LANGUAGE | LANGUAGE_AMBIGUOUS | PARSE_ERROR`, `503 MODELS_NOT_READY`, `500 INTERNAL`.

### 8.2 `POST /v1/analyze/batch`

```json
{ "files": [ { "path": "src/a.c", "code": "…", "language": "c" } ], "rule_packs": ["c-core"], "engine": "full" }
```
`engine: "full"` adds Semgrep/Bandit passes (async path only, [ADR-0012](ADR/0012-static-analysis-engine.md)). Response: `{ "files": [ { "path", "language", "units", "findings", "error"? } ], "model_set", "timings_ms" }`. A per-file `error` does not fail the batch.

### 8.3 `POST /v1/explain`

```json
{ "code": "…unit code…", "language": "c", "unit_id": "u_1-5", "models": ["xgboost", "gboost", "codebert"], "top_k": 10 }
```
→ `{ "shap": {…}, "attributions": {…}, "model_set": "…" }` (shape as §6.11, snake_case).

### 8.4 `GET /v1/models`

```json
{ "model_set": "2027.01.0",
  "models": { "codebert": { "version": "1.0.0", "format": "onnx-int8" }, "xgboost": { "version": "1.0.0" }, "gboost": { "version": "1.0.0" } },
  "ensemble": { "method": "weighted_average", "weights": {…}, "thresholds": {…} },
  "rules": { "pack_version": "2027.01", "packs": ["c-core", "py-core", "js-core"] },
  "languages": ["c", "cpp", "python", "javascript"],
  "metrics": { "test_split": "devign-test", "f1": { "codebert": null, "xgboost": null, "gboost": null, "ensemble": null } } }
```
`metrics` values come from the benchmark report; they are `null` until measured (C-BUS-07).

---

## 9. OpenAPI Excerpt (Gateway)

```yaml
openapi: 3.1.0
info: { title: CodeSentinel Gateway API, version: 1.0.0 }
servers: [ { url: https://api.example.com/api/v1 } ]
components:
  securitySchemes:
    bearerJwt: { type: http, scheme: bearer, bearerFormat: JWT }
    streamToken: { type: apiKey, in: query, name: st }
  schemas:
    Error:
      type: object
      required: [error]
      properties:
        error:
          type: object
          required: [code, message, retryable, requestId]
          properties:
            code: { type: string }
            message: { type: string }
            details: { type: object, additionalProperties: true }
            retryable: { type: boolean }
            requestId: { type: string }
paths:
  /analyze:
    post:
      operationId: analyzeSnippet
      security: [ { bearerJwt: [] }, {} ]
      parameters:
        - { in: header, name: Idempotency-Key, schema: { type: string, format: uuid } }
      requestBody:
        required: true
        content: { application/json: { schema: { $ref: '#/components/schemas/AnalyzeRequest' } } }
      responses:
        '200': { description: Analysis result, content: { application/json: { schema: { $ref: '#/components/schemas/AnalyzeResponse' } } } }
        '413': { $ref: '#/components/responses/Error' }
        '422': { $ref: '#/components/responses/Error' }
        '429': { $ref: '#/components/responses/Error' }
```

The complete specs live in `packages/contracts/`; CI checks that the Gateway and ML implementations match them (NFR-MNT-04).
