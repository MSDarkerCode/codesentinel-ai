# Database Migration Strategy

| Field | Value |
|---|---|
| Document ID | DATA-06 |
| Version | 1.0 (Draft) |
| Owner | DA-BE (MongoDB/Redis) · DA-AI (search/vector indexes) · DA-INFRA (deploy order) |
| Date | 2026-12-16 |
| Code | `apps/gateway/migrations/`, `apps/gateway/src/data/migrate.ts`, `apps/web/migrations/` |
| Related | [DATABASE_SCHEMA §10](../architecture/DATABASE_SCHEMA.md) · [DATABASE_INDEXING](DATABASE_INDEXING.md) · [VECTOR_DATABASE §6](../ai/VECTOR_DATABASE.md) · [MERGE_STRATEGY](../delivery/MERGE_STRATEGY.md) · T-DB-001, T-DB-003 |

---

## 1. Principles

| ID | Rule |
|---|---|
| MG-1 | **Every schema or index change is a migration file** in the same PR as the code that needs it |
| MG-2 | **Expand → migrate → contract**: add new fields/indexes first (compatible with old code), deploy code that uses them, remove old things in a later release |
| MG-3 | **Old and new code must run against the same database** during a rolling deploy (one release apart) |
| MG-4 | **Idempotent and resumable**: re-running a migration does nothing harmful; long backfills checkpoint |
| MG-5 | **No destructive change without a backup** taken the same day and owner approval |
| MG-6 | Migrations never contain user data or secrets |
| MG-7 | Migrations run as the separate `cs_migrate` user (`MONGODB_MIGRATE_URI`, deploy job only). Local and test runs may fall back to `MONGODB_URI`; a deployed environment never does ([DATABASE_USERS](DATABASE_USERS.md)) |

---

## 2. Migration Runner

| Item | Specification |
|---|---|
| Files | `migrations/NNNN_short_name.ts` (4-digit sequence, never reused) exporting `{ up(ctx), down?(ctx), kind: "schema" \| "index" \| "data" \| "search" }` |
| Record | `migrations` collection: `{ name, appliedAt, durationMs, checksum, gitSha }`, unique on `name` |
| Lock | `migrations_lock` single document with `lockedUntil` (findOneAndUpdate); a second runner waits or exits |
| Checksum | Changing an applied file fails the run (write a new migration instead) |
| Order | Strictly by number; merge conflicts on numbers are resolved by renumbering the later PR ([MERGE_STRATEGY §6](../delivery/MERGE_STRATEGY.md)) |
| Context | `ctx.db` (native driver), `ctx.log`. `ctx.batch(cursor, fn, { size: 1000, checkpointKey })` for backfills is added with the first data migration (0007), not before |
| Execution | Files are run from source (Node type stripping) so the checksum is the same in every environment: the image ships `migrations/*.ts`, and a migration file may only use `import type` from `src/` |
| Lock wait | A second runner waits up to 30 s, then exits non-zero; a lock abandoned for 10 min is taken over |

```ts
// migrations/0007_issues_min_policy.ts (example)
export const kind = "data";
export async function up({ db, batch }: MigrationCtx) {
  await batch(db.collection("issues").find({ source: "ensemble", minPolicy: { $exists: false } }),
    async (docs) => db.collection("issues").bulkWrite(docs.map(d => ({
      updateOne: { filter: { _id: d._id }, update: { $set: { minPolicy: "balanced", schemaVersion: 2 } } } }))),
    { size: 1000, checkpointKey: "0007" });
}
```

---

## 3. Change Types and Procedure

| Change | Safe pattern |
|---|---|
| Add optional field | Add to Mongoose schema with default; no migration needed unless backfilled |
| Add required field | Expand: add optional + backfill migration (`kind: data`) → next release: make required |
| Rename field | Add new field, dual-write, backfill, switch reads, stop writing old, drop old (3 releases) |
| Change type/meaning | New field name; never reinterpret an existing field |
| Add index | `kind: index` migration using `createIndex` (rolling build on Atlas); deploy before code depends on it |
| Drop index | After `$indexStats` shows no use for 30 days; `kind: index` migration |
| TTL change | `collMod` with new `expireAfterSeconds` ([DATA_RETENTION §6](DATA_RETENTION.md)) |
| JSON Schema validator change | `collMod` with `validationLevel: "moderate"` first; `strict` only after backfill |
| New collection | Created by its first index migration; validator added in the same migration |
| Lazy upgrade of large documents | `schemaVersion` on `scans` / `issues`: readers upgrade old versions in memory; a background backfill catches the rest |

### 3.1 Deploy order

```
1. Backup (if destructive or data migration)          owner / CI
2. Run migrations (expand)                             deploy job: pnpm --filter gateway migrate
3. Deploy ML (if model set / contract changed)         CI
4. Deploy Gateway API + Worker                         CI (rolling)
5. Deploy Web                                          CI
6. Contract step (drop old fields/indexes)             a later release
```

The deploy job fails and stops before step 3 if a migration fails.

---

## 4. Redis "Migrations"

Redis holds no durable data, so changes are made by **versioning keys**: a format change bumps a version segment in the key (e.g. `cs:cache:an:v2:…`), old keys expire by TTL. BullMQ job payload changes follow consumer-first rules ([API_CONTRACTS §4.4](../architecture/API_CONTRACTS.md)).

---

## 5. Better Auth Collections

The Better Auth MongoDB adapter manages `user`, `session`, `account`, `verification`, `jwks`. Upgrades follow Better Auth's release notes; any required field changes are applied as migrations in `apps/web/migrations/` (same runner, separate `migrations_web` record collection) owned by DA-BE. Indexes on identity collections are created by our migrations if the adapter does not create them.

---

## 6. Search and Vector Index Changes

| Change | Procedure |
|---|---|
| New KB version | Ingest under the new `kbVersion` (same `kb_vec` / `kb_text`); switch the active version in config; delete old chunks after 7 days |
| Embedding model or dimensions change | Needs a second vector index during re-embedding; the free tier has 3 search indexes total, so either use a paid tier temporarily or **drop `cu_vec`** (similar-code search off) during the window ([VECTOR_DATABASE §3](../ai/VECTOR_DATABASE.md)) |
| Index definition change | `createSearchIndex` / `updateSearchIndex` in a `kind: search` migration; wait for `READY` before switching reads |

---

## 7. Initial Migrations

| # | Name | Kind | Creates |
|---|---|---|---|
| 0001 | `base_collections` | schema/index | `preferences`, `user_limits` + validators + indexes |
| 0002 | `scans_issues` | schema/index | `scans`, `issues`, `scan_units`, `scan_sources` + indexes |
| 0003 | `feedback_memory` | schema/index | `feedback`, `suppressions`, `weaknesses` |
| 0004 | `system_collections` | index | `audit_logs`, `events`, `webhook_deliveries` with TTLs |
| 0005 | `github` | index | `github_installations`, `repo_links` |
| 0006 | `ai_collections` | index/search | `knowledge_chunks`, `code_units`, `ai_interactions`, `ai_feedback` + `kb_vec`, `kb_text`, `cu_vec` |

---

## 8. Testing and Rollback

| Check | How |
|---|---|
| Fresh database reaches the current schema | CI: Testcontainers `mongo:8`, run the migrations, compare indexes with [DATABASE_INDEXING §2](DATABASE_INDEXING.md) (`apps/gateway/test/integration/migrate.test.ts`, IT-GW-14) |
| Migration on realistic data | Run against a seeded copy (10k issues) in CI; time recorded |
| Idempotency | Run every migration twice in CI |
| Old code on new schema | E2E smoke of the previous release against the migrated database (expand-only releases) |
| Rollback | Prefer **roll-forward** (a new fixing migration). `down()` exists for index and schema changes; data migrations roll back from the same-day backup |

---

## 9. Commands

| Task | Command |
|---|---|
| Apply pending migrations | `pnpm migrate` (runs the Gateway's, then the Web's); in the deploy image `node dist/data/migrate-cli.js up` |
| Status | `pnpm --filter gateway migrate:status` |
| Create a migration file | `pnpm --filter gateway migrate:new issues_min_policy` |
| Roll back the last one (local and test only; refused when `APP_ENV` is `staging` or `prod`) | `pnpm --filter gateway migrate:down` |
| Web (Better Auth) migrations | `pnpm --filter web migrate` and `pnpm --filter web migrate:status`: the same runner (`apps/gateway/src/data/migrate-cli.ts`) with `--dir migrations --records migrations_web`; files in `apps/web/migrations/`, records in `migrations_web`, one shared `migrations_lock`. `migrate:new` is for the Gateway only; a Web file is written by hand with `import type { Db } from "mongodb"` |
| Backup before destructive change | `infra/scripts/backup-mongo.sh` (owner) |
