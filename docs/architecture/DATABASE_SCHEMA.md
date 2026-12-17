# Database Schema: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-04 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [SYSTEM_DESIGN](SYSTEM_DESIGN.md) · [DATA_FLOW](DATA_FLOW.md) · [SECURITY](SECURITY.md) · [ADR-0005](ADR/0005-mongodb-redis-persistence.md) · [ADR-0014](ADR/0014-source-code-retention.md) |

---

## 1. Stores and Their Roles

| Store | Role | Durability | Contents |
|---|---|---|---|
| **MongoDB Atlas** | Long-term memory, system of record | Durable, backed up | Identity, scans, issues, feedback, preferences, weaknesses, embeddings, integrations, audit, events |
| **Redis** | Short-term memory, coordination | Ephemeral (rebuildable) | Cache, sessions cache, rate limits, quotas, queues, pub/sub, recent scans, suppression snapshot, transient code |

**Rule:** nothing exists *only* in Redis except data that is allowed to disappear (cache, counters, transient code, in-flight job state that BullMQ persists).

Database name per environment: `codesentinel_{env}` (e.g. `codesentinel_prod`).

---

## 2. Ownership

| Collection group | Owner (writes) | Readers | DB user |
|---|---|---|---|
| Identity: `user`, `session`, `account`, `verification`, `jwks` | **Web** (Better Auth) | Gateway reads `user` (admin lists only) | `cs_web` (readWrite on identity collections) |
| Domain: everything else | **Gateway** (API + Worker) | Web never reads domain collections directly | `cs_gateway` (readWrite on domain; read on `user`) |
| Reference corpus: `corpus_units` | ML research scripts (offline import) | Gateway (vector search) | `cs_ingest` (offline only) |
| Schema: collections, indexes, validators, `migrations`, `migrations_lock` | **Migration runner** (deploy job only, never a running service) | — | `cs_migrate` (deploy job only; `MONGODB_MIGRATE_URI`) |

Each service connects with its own database user whose role grants only these collections (MongoDB custom roles with collection-level privileges). This limits the impact of one service's credentials leaking (ARCHITECTURE AR-4). Creating collections and indexes needs rights a running service should not hold, so migrations run as `cs_migrate`, a fourth user that only the deploy job uses. Role definitions: [DATABASE_USERS](../data/DATABASE_USERS.md). The database name comes only from `MONGODB_DB` (default `codesentinel_{env}`); connection strings carry no database name.

---

## 3. Entity–Relationship Diagram

> Phase 2 diagram kept for history. The current diagram (with `code_units`, `scan_units` and AI collections) and the full reference/cascade rules are in [DATABASE_RELATIONSHIPS](../data/DATABASE_RELATIONSHIPS.md).

```mermaid
erDiagram
    USER ||--o{ SESSION : has
    USER ||--o{ ACCOUNT : "linked via"
    USER ||--|| PREFERENCES : has
    USER ||--|| USER_LIMITS : has
    USER ||--o{ SCAN : runs
    SCAN ||--o{ ISSUE : contains
    SCAN ||--o| SCAN_SOURCE : "stores code (opt-in)"
    SCAN ||--o| SCAN : "parentScanId (re-scan)"
    ISSUE ||--o{ FEEDBACK : receives
    USER ||--o{ FEEDBACK : gives
    USER ||--o{ SUPPRESSION : maintains
    USER ||--o{ WEAKNESS : "aggregated into"
    USER ||--o{ UNIT_EMBEDDING : owns
    USER ||--o{ GITHUB_INSTALLATION : connects
    GITHUB_INSTALLATION ||--o{ REPO_LINK : grants
    REPO_LINK ||--o{ SCAN : "scanned by"
    USER ||--o{ AUDIT_LOG : "acted on / by"
    USER ||--o{ EVENT : produces
    CORPUS_UNIT }o--o{ UNIT_EMBEDDING : "compared in search"
```

Relationships are **references by ID** (no joins in hot paths); `$lookup` is used only in admin and report queries.

---

## 4. Conventions

| Topic | Convention |
|---|---|
| IDs | `_id: ObjectId`. API exposes prefixed opaque IDs: `scn_<hex>`, `iss_<hex>`, `job_<hex>`, `fbk_<hex>`, `rpo_<hex>` |
| User reference | `userId: string`: Better Auth's user ID (string). Every domain document carries `userId` for ownership checks |
| Timestamps | `createdAt`, `updatedAt` (`Date`, UTC), managed by Mongoose `timestamps: true` |
| Enums | Lowercase strings; validated by Mongoose schema and a MongoDB `$jsonSchema` validator (`validationLevel: moderate`) |
| Soft delete | Not used; deletes are real (privacy). Audit log records the action, not the content |
| Schema version | `schemaVersion: number` on large documents (`scans`, `issues`) for lazy migrations |
| Size guard | No unbounded arrays inside a document; per-file summaries in `scans.files` are capped at `REPO_MAX_FILES` (500) |

---

## 5. Identity Collections (Better Auth)

Managed by Better Auth's MongoDB adapter; listed for completeness. Field names follow Better Auth's core schema (verify on the pinned version, [ADR-0006](ADR/0006-better-auth-and-gateway-jwt.md)).

### 5.1 `user`

| Field | Type | Notes |
|---|---|---|
| `_id` / `id` | string / ObjectId | Better Auth user ID |
| `name` | string | From Google |
| `email` | string | Unique |
| `emailVerified` | boolean | Must be `true` for Google sign-in to succeed |
| `image` | string? | Avatar URL |
| `role` | `"user" \| "admin"` | Admin plugin field; default `user` |
| `banned` | boolean | Admin plugin; used for FR-AUTH-07 |
| `banReason` | string? | |
| `banExpires` | Date? | |
| `plan` | `"free"` | additionalField (future-proof) |
| `lastLoginAt` | Date | additionalField, set on session create (hook) |
| `createdAt`, `updatedAt` | Date | |

Indexes: `{ email: 1 }` unique.

### 5.2 `session`, `account`, `verification`, `jwks`

| Collection | Purpose | Key fields | Notes |
|---|---|---|---|
| `session` | Active sessions | `token`, `userId`, `expiresAt`, `ipAddress`, `userAgent` | TTL index on `expiresAt`; also cached in Redis (secondary storage) |
| `account` | Linked OAuth accounts | `providerId: "google"`, `accountId` (Google `sub`), `userId`, tokens (encrypted) | Unique `{ providerId, accountId }`. Google access/refresh tokens are not needed after sign-in and are not requested beyond basic scopes |
| `verification` | Short-lived verification values (OAuth state etc.) | `identifier`, `value`, `expiresAt` | TTL index |
| `jwks` | Signing keys for the JWT plugin | `publicKey`, `privateKey` (encrypted), `createdAt` | Rotated per [AUTHENTICATION §5.3](AUTHENTICATION.md) |

---

## 6. Domain Collections (Gateway)

### 6.1 `preferences` (1 per user, created lazily)

```ts
{
  _id: ObjectId,
  userId: string,                                  // unique
  defaultLanguage: "auto" | "c" | "cpp" | "python" | "javascript",
  policy: "balanced" | "precision" | "recall",     // default "balanced"
  minSeverity: "low" | "medium" | "high" | "critical", // default "low"
  rulePacks: string[],                             // default all core packs
  theme: "system" | "light" | "dark",
  saveCode: boolean,                               // default false (NFR-PRIV-01)
  prBot: { minSeverity: "medium" | "high" | "critical", maxInlineComments: number },
  createdAt: Date, updatedAt: Date
}
```
Indexes: `{ userId: 1 }` unique.

### 6.2 `user_limits`

```ts
{ _id, userId: string /*unique*/, dailyQuota: number /*default 100*/, disabled: boolean,
  disabledReason?: string, updatedBy?: string, updatedAt: Date }
```
Used by FR-ADM-03. `disabled` is mirrored to the Redis denylist `cs:auth:deny` (a set of userIds) and to Better Auth's `user.banned`.

### 6.3 `scans`

```ts
{
  _id: ObjectId,
  schemaVersion: 1,
  userId: string,
  title: string,                                   // e.g. "snippet.c" | "owner/repo@main" | "PR #42"
  source: "snippet" | "upload" | "repo" | "pr",
  repo?: { repoLinkId: ObjectId, owner: string, name: string, ref: string, commitSha: string, prNumber?: number },
  language: "c" | "cpp" | "python" | "javascript" | "mixed",
  status: "queued" | "running" | "completed" | "failed" | "cancelled",
  degraded: boolean,
  cached: boolean,
  codeHash: string,                                // sha256(normalized) (snippet) or tree hash (repo/upload)
  codeStored: boolean,                             // true only if prefs.saveCode at scan time (ADR-0014)
  parentScanId?: ObjectId,
  policy: "balanced" | "precision" | "recall",
  modelSet: string,                                // e.g. "2027.01.0"
  modelVersions: { codebert: string, xgboost: string, gboost: string, rules: string },
  ensembleConfig: { weights: { codebert: number, xgboost: number, gboost: number },
                    thresholds: { balanced: number, precision: number, recall: number } },  // from the model set used; needed to re-evaluate policy later
  stats: { files: number, units: number, loc: number, skippedFiles: number },
  riskScore: number,                               // 0–100 (ADR-0016)
  issueCounts: { critical: number, high: number, medium: number, low: number, suppressed: number },
  categoryCounts: Record<string, number>,          // e.g. { "memory-safety": 3 }
  modelSummary: {
    codebert: { meanProb: number, flagged: number, latencyMs: number },
    xgboost:  { meanProb: number, flagged: number, latencyMs: number },
    gboost:   { meanProb: number, flagged: number, latencyMs: number },
    ensemble: { threshold: number, flagged: number, agreement: { all3: number, two: number, one: number },
                pairwise: { cb_xgb: number, cb_gb: number, xgb_gb: number } }
  },
  files?: Array<{ path: string, loc: number, units: number, risk: number, issues: number }>, // ≤ 500
  timings: { totalMs: number, mlMs?: number },
  error?: { code: string, message: string },
  job?: { jobId: string, queue: string },
  createdAt: Date, completedAt?: Date, updatedAt: Date
}
```

| Index | Purpose |
|---|---|
| `{ userId: 1, createdAt: -1 }` | History list, recent |
| `{ userId: 1, status: 1, createdAt: -1 }` | Only completed scans in history |
| `{ userId: 1, language: 1, createdAt: -1 }` | Language filter |
| `{ userId: 1, "repo.repoLinkId": 1, createdAt: -1 }` | Repo timeline, re-scan parent lookup |
| `{ userId: 1, riskScore: -1 }` | Min-risk filter / sort |
| `{ userId: 1, title: "text" }` (text index) | History search (FR-HIST-02) |
| `{ status: 1, updatedAt: 1 }` partial on `status ∈ {queued, running}` | Stuck-job sweeper |

### 6.4 `issues`

```ts
{
  _id: ObjectId,
  schemaVersion: 1,
  scanId: ObjectId,
  userId: string,
  file: string | null,                             // null for snippets
  unit: { id: string, name: string, kind: "function" | "method" | "module", startLine: number, endLine: number, unitHash: string },
  range: { startLine: number, startCol: number, endLine: number, endCol: number },
  source: "rule" | "model" | "ensemble",
  minPolicy?: "recall" | "balanced" | "precision",   // ensemble candidates only (INFERENCE_PIPELINE §6.2)
  kind: "security" | "bug" | "quality",          // derived from category (MODEL_OUTPUT_SCHEMA §4)
  engine: "fast" | "semgrep" | "bandit" | "ensemble",
  experimental?: boolean,                         // model finding on an experimental language (Python/JS)
  ruleId?: string,
  cwe?: string,                                    // "CWE-120"
  category: string,                                // "memory-safety" | "injection" | ...
  severity: "low" | "medium" | "high" | "critical",
  confidence: number,                              // 0–1
  message: string,
  remediation?: string,                            // short guidance (rules)
  modelScores?: { codebert: number, xgboost: number, gboost: number, ensemble: number },
  fingerprint: string,                             // ADR-0015
  status: "open" | "confirmed" | "false_positive" | "wont_fix" | "fixed",
  suppressed: boolean,                             // computed at write from the suppression set
  createdAt: Date
}
```

| Index | Purpose |
|---|---|
| `{ scanId: 1, severity: 1, _id: 1 }` | Issue list for a scan (sorted, paginated) |
| `{ scanId: 1, fingerprint: 1, "range.startLine": 1 }` **unique** | Idempotent batch upserts ([SYSTEM_DESIGN §5.3](SYSTEM_DESIGN.md)) |
| `{ userId: 1, fingerprint: 1 }` | Suppression and re-scan diff |
| `{ userId: 1, category: 1, createdAt: -1 }` | Weakness aggregation |

Severity sort order is stored as a numeric helper `sevRank` (critical = 4 … low = 1) to sort correctly; the first index uses `sevRank: -1` in implementation.

### 6.5 `scan_sources` (opt-in only)

```ts
{ _id: ObjectId, scanId: ObjectId /*unique*/, userId: string,
  files: Array<{ path: string | null, content: string, bytes: number }>,  // total ≤ 1 MB per document
  createdAt: Date }
```
Exists only when `preferences.saveCode = true` at scan time ([ADR-0014](ADR/0014-source-code-retention.md)). Larger uploads store only the files that contain issues.

### 6.6 `feedback`

```ts
{ _id, userId: string, issueId: ObjectId, scanId: ObjectId, fingerprint: string,
  verdict: "confirmed" | "false_positive" | "wont_fix", note?: string /* ≤ 500 chars */,
  context: { language: string, category: string, source: string, modelScores?: {...} },
  createdAt: Date, updatedAt: Date }
```
Indexes: `{ userId: 1, issueId: 1 }` unique (one current verdict per issue), `{ verdict: 1, createdAt: -1 }` (export, FR-MEM-05).

### 6.7 `suppressions`

```ts
{ _id, userId: string, fingerprint: string, reason: "false_positive", issueId: ObjectId, createdAt: Date }
```
Index: `{ userId: 1, fingerprint: 1 }` unique. Source of truth for the Redis set `cs:mem:{uid}:supp`.

### 6.8 `weaknesses` (materialized aggregate)

```ts
{ _id, userId: string, category: string,
  count30d: number, count90d: number, prev30d: number,
  trend: "up" | "down" | "flat",                   // compare count30d vs prev30d (±20% band)
  examples: Array<{ scanId: ObjectId, issueId: ObjectId }>,  // ≤ 3
  computedAt: Date }
```
Index: `{ userId: 1, category: 1 }` unique. Rebuilt by `maintenance/aggregate-weaknesses` with an aggregation over `issues` (excluding `suppressed` and `false_positive`).

> **Phase 3 change:** §6.9 and §6.10 are merged into a single `code_units` collection embedded with `voyage-code-4` (512 dims), and AI collections are added (`knowledge_chunks`, `ai_interactions`, `ai_feedback`, `lessons`). See [VECTOR_DATABASE](../ai/VECTOR_DATABASE.md), [MEMORY_DESIGN](../ai/MEMORY_DESIGN.md), [ADR-0029](ADR/0029-embeddings-voyage.md), [ADR-0030](ADR/0030-knowledge-store-and-index-budget.md). The original design is kept below for history.

### 6.9 `unit_embeddings` (R2, Could)

```ts
{ _id, userId: string, scanId: ObjectId, unitHash: string, language: string,
  vector: BinData(vector, float32, 768),           // Atlas BSON vector subtype ≈ 3 KB
  label?: "risky" | "safe", createdAt: Date }
```
Atlas Vector Search index `uv_idx` on `vector` (cosine) with **filter fields** `userId`, `language` (FR-SRCH-02 isolation). Unique `{ userId: 1, unitHash: 1 }`.

### 6.10 `corpus_units` (reference corpus, read-only at runtime)

```ts
{ _id, dataset: "devign" | "bigvul", language: "c" | "cpp", label: "vulnerable" | "safe",
  cwe?: string, snippet: string /* ≤ 4 KB */, vector: BinData(vector, float32, 768) }
```
Vector index `cu_idx` with filter field `language`. Only data whose licence allows hosting is imported (C-BUS-04).

### 6.11 `github_installations` and `repo_links` (R2)

```ts
// github_installations
{ _id, installationId: number /*unique*/, accountLogin: string, accountType: "User" | "Organization",
  userId: string /* CodeSentinel owner who connected it */, suspended: boolean, createdAt, updatedAt }

// repo_links
{ _id, userId: string, installationId: number, githubRepoId: number, owner: string, name: string,
  defaultBranch: string, private: boolean, prBotEnabled: boolean, lastScanId?: ObjectId, createdAt, updatedAt }
```
Indexes: `repo_links { userId: 1, owner: 1, name: 1 }` unique; `{ githubRepoId: 1 }`.

### 6.12 `webhook_deliveries`

```ts
{ _id: string /* X-GitHub-Delivery */, event: string, action?: string, installationId?: number,
  receivedAt: Date, processed: boolean }
```
TTL index on `receivedAt` (30 days). Insert-first dedupe (NFR-SEC-12).

### 6.13 `audit_logs`

```ts
{ _id, actorId: string, actorRole: "admin" | "user" | "system",
  action: "user.disable" | "user.enable" | "quota.update" | "job.retry" | "job.discard" | "feedback.export" | "account.delete"
        | "storedcode.delete" | "github.install" | "github.uninstall" | "ai.consent.grant" | "ai.consent.revoke"
        | "admin.role.change" | "modelset.deploy" | "modelset.rollback" | "flag.change",   // AUDIT_LOGGING §1
  targetType: "user" | "job" | "dataset" | "installation", targetId: string, meta?: object /* no code, no secrets */,
  requestId: string, createdAt: Date }
```
Indexes: `{ createdAt: -1 }`, `{ targetType: 1, targetId: 1 }`. TTL 365 days.

### 6.14 `events` (product analytics, [ADR-0020](ADR/0020-product-analytics-events.md))

```ts
{ _id, name: string, anonId?: string, userHash?: string /* sha256(userId + salt) */,
  props: Record<string, string | number | boolean>, at: Date }
```
Indexes: `{ name: 1, at: -1 }`; TTL on `at` (180 days).

---

### 6.15 `scan_units` (per-unit model outputs)

Added in the data-documentation pass: the scan-detail **Models** view (`GET /scans/{id}?include=models`, FR-MOD-01–04) and policy re-evaluation (US-021) need every unit's model scores, not only the units that produced findings.

```ts
{
  _id: ObjectId,
  scanId: ObjectId,
  userId: string,
  file: string | null,
  unitId: string,                                  // "u_1-5" or "src/a.c:u_10-42"
  name: string, kind: "function" | "method" | "module",
  startLine: number, endLine: number,
  unitHash: string,
  scored: boolean,                                 // false: too small / empty after cleaning / window budget
  partial: boolean,                                // a model was missing for this unit
  experimental: boolean,                           // Python/JS
  scores: {
    codebert: { probRaw: number, prob: number, latencyMs: number, windows: number } | null,
    xgboost:  { probRaw: number, prob: number, latencyMs: number } | null,
    gboost:   { probRaw: number, prob: number, latencyMs: number } | null
  },
  ensemble: { prob: number, weightsUsed: Record<string, number>, agreement: number, agreementRatio: number } | null,
  risk: number,                                    // ML risk before suppressions (Gateway recomputes for display)
  metrics: { loc: number, sloc: number, cc: number, nesting: number, params: number, mi: number | null },  // CODE_QUALITY_METRICS §2
  createdAt: Date
}
```

| Index | Purpose |
|---|---|
| `{ scanId: 1, unitId: 1 }` **unique** | Idempotent batch upserts; one document per unit |
| `{ scanId: 1, "ensemble.prob": -1 }` | Models view sorted by ensemble probability; "disagreement" filter runs on this subset |

Size ≈ 0.5 KB per unit. Deleted with its scan and with the account (same cascade as `issues`). Not created for guests or degraded (rules-only) scans.

---

## 7. Redis Key Space

> Summary only. The authoritative key catalogue, TTL policy, memory budget and failure behaviour are in [REDIS_DESIGN](REDIS_DESIGN.md), which also lists the AI-layer keys (`cs:ai:*`, `cs:emb:*`, `cs:ret:*`) and job helpers (`cs:job:{id}:seq`, `cs:jobs:active:{uid}`).

All keys start with `cs:` (environment prefix added when instances are shared).

| Key | Type | TTL | Owner | Purpose |
|---|---|---|---|---|
| `cs:cache:an:{hash}:{lang}:{modelSet}` | string (gzip JSON) | 7 d | GW | Analysis cache |
| `cs:cache:ex:{unitHash}:{model}:{ver}` | string | 7 d | GW | Explanation cache |
| `cs:ml:modelset` | string | 60 s | GW | Active model set |
| `cs:mem:{uid}:prefs` | hash | 1 d | GW | Preferences snapshot |
| `cs:mem:{uid}:supp` | set | 1 d | GW | Suppressed fingerprints |
| `cs:mem:{uid}:recent` | list ≤ 10 | 30 d | GW | Recent scan summaries |
| `cs:dash:{uid}:{range}` | string | 5 min | GW | Dashboard summary |
| `cs:code:{scanId}` | string | 24 h | GW | Transient code for viewing (ADR-0014) |
| `cs:rl:{subject}:{route}` | zset | window | GW | Rate limit |
| `cs:quota:{uid}:{yyyymmdd}` | counter | 36 h | GW | Daily quota |
| `cs:idem:{uid}:{key}` | string | 24 h | GW | Idempotency |
| `cs:auth:deny` | set | none | GW | Disabled/banned user IDs |
| `cs:st:{jti}` | string | 60 s | GW | Single-use stream/upload token marker |
| `cs:job:{id}:state` | hash | 1 d | Worker | Last progress (catch-up) |
| `cs:job:{id}:ev` | pub/sub channel | — | Worker → API | Progress events |
| `cs:job:{id}:cancel` | string | 1 h | GW | Cancellation flag |
| `cs:upload:{uploadId}` | string (bytes) | 1 h | GW | Uploaded archive awaiting worker |
| `bull:{queue}:*` | BullMQ | per BullMQ | GW/Worker | Queues |
| `ba:*` (Better Auth secondary storage) | string | session TTL | Web | Session cache, auth rate limits |

**Memory policy:** `maxmemory-policy noeviction` is required by BullMQ. Because the instance cannot evict, every non-queue key **must** have a TTL, and cache sizes are monitored (LOGGING_MONITORING alert *RedisMemoryHigh*). If the provider allows two databases, cache and queue are split, and the cache DB uses `allkeys-lru`.

---

## 8. Data Lifecycle & Retention

> Summary. Authoritative retention and deletion policy for every store (incl. logs, backups, AI data): [DATA_RETENTION](../data/DATA_RETENTION.md). Relationships and cascades: [DATABASE_RELATIONSHIPS](../data/DATABASE_RELATIONSHIPS.md).

| Data | Retention | Deletion trigger |
|---|---|---|
| Identity (`user`, `account`) | Until account deletion | FR-AUTH-06 |
| Sessions | 7 days idle (FR-AUTH-02) | TTL |
| Scans, issues, feedback, suppressions, weaknesses | Until user deletes scan or account | FR-HIST-06, FR-AUTH-06 |
| `scan_sources` | While scan exists **and** opt-in was on | Scan / account delete |
| Transient code (Redis) | 24 h | TTL |
| Embeddings | Until scan / account delete | Cascade |
| Webhook deliveries | 30 days | TTL |
| Audit logs | 365 days | TTL |
| Events | 180 days | TTL |
| Cache entries | 7 days | TTL |

Account purge order (idempotent worker job): `code_units` (owner = user) → `scan_units` → `issues` → `feedback` → `suppressions` → `weaknesses` → `scan_sources` → `scans` → `repo_links` → `github_installations` → `preferences` → `user_limits` → Redis keys `cs:mem:{uid}:*`, `cs:quota:{uid}:*` → audit entry → Web deletes identity (`session`, `account`, `user`).

---

## 9. Size Estimates

| Item | Approx. size | Basis |
|---|---|---|
| Scan (snippet) | 1.5 KB | Summary fields, no files array |
| Scan (repo, 200 files) | 25 KB | `files[]` summaries |
| Issue | 0.6–0.8 KB | Fields + indexes overhead excluded |
| Feedback | 0.4 KB | |
| Unit embedding | 3.2 KB | 768 × float32 + metadata |
| Corpus unit | 4–7 KB | Snippet ≤ 4 KB + vector |

**Beta projection** (20 users × 60 scans × 8 issues): ~1,200 scans + ~10,000 issues ≈ **10 MB** plus indexes. This fits a free cluster comfortably.

**NFR-SCAL-04 projection** (50,000 scans, 1,000,000 issues): ≈ 75 MB scans + 700 MB issues + indexes (≈ 250 MB) ≈ **1 GB+**. This exceeds typical free-tier storage, so NFR-SCAL-04 needs a paid tier or a retention policy ([SCALABILITY §5](SCALABILITY.md)).

---

## 10. Migrations

> Full strategy: [DATA_MIGRATION](../data/DATA_MIGRATION.md). Index catalogue and query mapping: [DATABASE_INDEXING](../data/DATABASE_INDEXING.md).

- Mongoose schemas plus versioned **migration scripts** (`apps/gateway/migrations/NNNN_name.ts`) run by a CLI at deploy (`pnpm migrate`), recorded in a `migrations` collection.
- Index creation is part of the migrations, not `autoIndex` (disabled in production).
- Backward-compatible changes only within an API major version: add fields with defaults; `schemaVersion` handles lazy upgrades on read.
