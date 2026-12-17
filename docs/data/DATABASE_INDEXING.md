# Database Indexing and Query Optimization

| Field | Value |
|---|---|
| Document ID | DATA-02 |
| Version | 1.0 (Draft) |
| Owner | DA-BE (B-tree) · DA-AI (search/vector) |
| Date | 2026-12-16 |
| Related | [DATABASE_SCHEMA §5–§6](../architecture/DATABASE_SCHEMA.md) · [VECTOR_DATABASE §3–§5](../ai/VECTOR_DATABASE.md) · [DATA_MIGRATION](DATA_MIGRATION.md) · [BUSINESS_LOGIC §3](../backend/BUSINESS_LOGIC.md) · NFR-PERF-07 |

Index **definitions** are created only by migrations ([DATA_MIGRATION](DATA_MIGRATION.md)); this document is the catalogue that maps every production query to its index. CI checks that the two agree (§6).

---

## 1. Principles

| ID | Rule |
|---|---|
| IX-1 | Every query on a user-facing path MUST be served by an index (no collection scans). Checked with `explain()` in CI (§6) |
| IX-2 | **Equality → Sort → Range** (ESR) order for compound keys; `userId` (or `scanId`) first |
| IX-3 | Pagination uses cursors on indexed sort keys (`createdAt, _id`), never `skip` |
| IX-4 | Projections on every read; no `SELECT *`-style reads of large documents in lists |
| IX-5 | An index is added only with the query it serves; an unused index (0 ops in `$indexStats` for 30 days after beta) is reviewed for removal |
| IX-6 | `autoIndex: false` in production; migrations create indexes with explicit names |
| IX-7 | Atlas Search / Vector Search indexes are limited to **3 on the free tier** (`kb_vec`, `kb_text`, `cu_vec`, ADR-0030) |

---

## 2. B-tree Index Catalogue

| Collection | Index name | Keys / options | Serves |
|---|---|---|---|
| `user` | `email_1` | `{ email: 1 }` unique | Sign-in, admin search |
| `session` | (Better Auth) | `token` unique, `expiresAt` TTL | Session lookup, expiry |
| `account` | `provider_account_1` | `{ providerId: 1, accountId: 1 }` unique | OAuth linking |
| `verification` | (Better Auth) | `expiresAt` TTL | OAuth state expiry |
| `preferences` | `userId_1` | `{ userId: 1 }` unique | Q1 |
| `user_limits` | `userId_1` | `{ userId: 1 }` unique | Quota, denylist rebuild |
| `scans` | `user_created` | `{ userId: 1, createdAt: -1 }` | Q2 (unfiltered history), recent |
| `scans` | `user_status_created` | `{ userId: 1, status: 1, createdAt: -1 }` | Q2 (completed only), Q5 |
| `scans` | `user_lang_created` | `{ userId: 1, language: 1, createdAt: -1 }` | Q3 |
| `scans` | `user_repo_created` | `{ userId: 1, "repo.repoLinkId": 1, createdAt: -1 }` | Q6, re-scan parent lookup |
| `scans` | `user_risk` | `{ userId: 1, riskScore: -1 }` | Q4 |
| `scans` | `user_title_text` | `{ userId: 1, title: "text" }` | Q7 |
| `scans` | `stuck_jobs` | `{ status: 1, updatedAt: 1 }` partial `status ∈ {queued, running}` | Sweeper (BR-2.4) |
| `scan_units` | `scan_unit_uq` | `{ scanId: 1, unitId: 1 }` unique | Q9, idempotent upserts |
| `scan_units` | `scan_ensprob` | `{ scanId: 1, "ensemble.prob": -1 }` | Q10 |
| `issues` | `scan_sev` | `{ scanId: 1, sevRank: -1, _id: 1 }` | Q11 |
| `issues` | `scan_fp_line_uq` | `{ scanId: 1, fingerprint: 1, "range.startLine": 1 }` unique | Idempotent upserts |
| `issues` | `user_fp` | `{ userId: 1, fingerprint: 1 }` | Q13 (diff, suppression apply) |
| `issues` | `user_cat_created` | `{ userId: 1, category: 1, createdAt: -1 }` | Q14 (weaknesses) |
| `scan_sources` | `scanId_1` | `{ scanId: 1 }` unique | Q12 |
| `feedback` | `user_issue_uq` | `{ userId: 1, issueId: 1 }` unique | Q15 |
| `feedback` | `verdict_created` | `{ verdict: 1, createdAt: -1 }` | Feedback export |
| `suppressions` | `user_fp_uq` | `{ userId: 1, fingerprint: 1 }` unique | Q16 |
| `weaknesses` | `user_cat_uq` | `{ userId: 1, category: 1 }` unique | Q17 |
| `code_units` | `owner_hash_uq` | `{ owner: 1, unitHash: 1 }` unique | Dedup on embed |
| `code_units` | `owner_scan` | `{ owner: 1, scanId: 1 }` | Cascade delete |
| `knowledge_chunks` | `kbv_kind` | `{ kbVersion: 1, kind: 1 }` | Ingest, version switch |
| `knowledge_chunks` | `ruleIds_1`, `cwe_1` | multikey | Mandatory rule-doc include |
| `github_installations` | `installationId_1` | unique | Webhooks |
| `repo_links` | `user_owner_name_uq` | `{ userId: 1, owner: 1, name: 1 }` unique | Repo list |
| `repo_links` | `githubRepoId_1` | `{ githubRepoId: 1 }` | Webhook → link |
| `webhook_deliveries` | `deliveryId_uq`, `received_ttl` | unique; TTL 30 d on `receivedAt` | Dedup, expiry |
| `audit_logs` | `created_desc`, `target`, TTL | `{ createdAt: -1 }`, `{ targetType: 1, targetId: 1 }`, TTL 365 d | Admin audit view |
| `events` | `name_at`, TTL | `{ name: 1, at: -1 }`, TTL 180 d on `at` | Analytics |
| `ai_interactions` | `user_created`, TTL | `{ userHash: 1, createdAt: -1 }`, TTL 180 d | Admin AI usage, purge |
| `ai_feedback` | `interaction_1`, `user_created` | `{ interactionId: 1 }`, `{ userId: 1, createdAt: -1 }` | Quality metrics |
| `migrations` | `name_uq` | `{ name: 1 }` unique | Migration runner |

`sevRank` is a numeric helper (critical 4 … low 1) written with each issue.

---

## 3. Search and Vector Indexes (Atlas)

| Name | Type | Collection | Key settings | Serves |
|---|---|---|---|---|
| `kb_vec` | vectorSearch | `knowledge_chunks` | `embedding` 1,024 dims; filters `kbVersion`, `kind`, `languages` | AI retrieval (dense) |
| `kb_text` | search | `knowledge_chunks` | Lexical analyzers on `title`, `header`, `text`, `ruleIds`, `cwe` | AI retrieval (lexical) |
| `cu_vec` | vectorSearch | `code_units` | `embedding` 512 dims, `dotProduct`, scalar quantization; filters `owner`, `language`, `label` | Similar-code search; **`owner` filter mandatory** |

Definitions: [VECTOR_DATABASE §5](../ai/VECTOR_DATABASE.md). Changing an embedding model needs a temporary second index, which the free tier cannot hold ([DATA_MIGRATION §6](DATA_MIGRATION.md)).

---

## 4. Query Catalogue

| ID | Query (repository function) | Filter / sort | Index | Target p95 |
|---|---|---|---|---|
| Q1 | `preferences.get` | `{ userId }` | `userId_1` | < 5 ms |
| Q2 | `history.listScans` | `{ userId, status: "completed" }` sort `createdAt desc, _id desc` + cursor | `user_status_created` | < 30 ms |
| Q3 | … with `language` | `{ userId, language }` sort `createdAt` (status filtered in-index via residual) | `user_lang_created` | < 50 ms |
| Q4 | … with `minRisk` | `{ userId, riskScore ≥ n }` | `user_risk` | < 50 ms |
| Q5 | `history.trends` / dashboard | `$match { userId, status, createdAt ≥ from }` → `$group` by day | `user_status_created` | < 150 ms (90 d) |
| Q6 | Repo timeline | `{ userId, repo.repoLinkId }` sort `createdAt` | `user_repo_created` | < 30 ms |
| Q7 | Title search | `$text` + `{ userId }` | `user_title_text` | < 100 ms |
| Q8 | `scans.getScan` | `{ _id, userId }` | `_id_` | < 5 ms |
| Q9 | Units for a scan | `{ scanId }` sort `unitId` | `scan_unit_uq` | < 30 ms (500 units) |
| Q10 | Models view sorted | `{ scanId }` sort `ensemble.prob desc` | `scan_ensprob` | < 30 ms |
| Q11 | `issues.list` | `{ scanId, + filters }` sort `sevRank desc, _id` + cursor | `scan_sev` | < 30 ms |
| Q12 | Stored code | `{ scanId }` | `scanId_1` | < 10 ms |
| Q13 | Diff / fingerprint lookup | `{ userId, fingerprint ∈ [...] }` | `user_fp` | < 50 ms |
| Q14 | Weakness aggregation | `$match { userId, createdAt ≥ 90 d }` → `$group` by category | `user_cat_created` | < 500 ms (job) |
| Q15 | Feedback for issue | `{ userId, issueId }` | `user_issue_uq` | < 5 ms |
| Q16 | Suppression set rebuild | `{ userId }` projection `fingerprint` | `user_fp_uq` (covered) | < 20 ms |
| Q17 | Insights | `{ userId }` | `user_cat_uq` | < 10 ms |

Issue-list filters on `category`, `source`, `file` are applied after the `scanId` prefix; one scan's issues are few enough (≤ a few thousand) that the residual filter is cheap. If a scan exceeds 5,000 issues, add `{ scanId: 1, category: 1, sevRank: -1 }`.

---

## 5. Write Costs and Budget

| Collection | Indexes | Notes |
|---|---|---|
| `issues` | 5 incl. `_id` | Highest write volume; batch `insertMany` / `bulkWrite(ordered:false)` |
| `scans` | 8 incl. text | Low write volume |
| `scan_units` | 3 | Batch writes per scan |

Index size target at beta: < 25% of data size. `$collStats` / Atlas metrics reviewed at each milestone.

---

## 6. Verification

| Check | How | When |
|---|---|---|
| Catalogue ↔ migrations | `pnpm --filter gateway test:int` (`test/integration/migrate.test.ts`) creates the schema via migrations in Testcontainers and compares `listIndexes()` with §2. Each migration that adds a collection adds its row to the expected catalogue in that test | CI |
| No collection scans | `test/integration/explain.spec.ts` (Q1 is already in `migrate.test.ts`; the rest arrive with their collections) seeds 10,000 issues / 1,000 scans, runs Q1–Q17 with `explain("executionStats")`, asserts `IXSCAN`, and `totalDocsExamined ≤ 2 × nReturned` (except aggregations) | CI |
| Slow queries in production | Atlas Performance Advisor / profiler (if available on tier) + Gateway metric `mongo_query_duration_seconds{op}` with alert > 200 ms p95 | Continuous |
| Unused indexes | `db.collection.aggregate([{ $indexStats: {} }])` | Milestone review |

```js
// mongosh: inspect a query plan
db.issues.find({ scanId: ObjectId("…") }).sort({ sevRank: -1, _id: 1 }).limit(50).explain("executionStats")
```
