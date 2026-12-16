# Database Relationships and References

| Field | Value |
|---|---|
| Document ID | DATA-01 |
| Version | 1.0 (Draft) |
| Owner | DA-BE |
| Date | 2026-12-16 |
| Related | [DATABASE_SCHEMA](../architecture/DATABASE_SCHEMA.md) (collection definitions, the single source for fields) · [DATABASE_INDEXING](DATABASE_INDEXING.md) · [DATA_RETENTION](DATA_RETENTION.md) · [USER_MEMORY_LIFECYCLE](USER_MEMORY_LIFECYCLE.md) · [VECTOR_DATABASE](../ai/VECTOR_DATABASE.md) |

**Data documents:** [DATABASE_RELATIONSHIPS](DATABASE_RELATIONSHIPS.md) (this) · [DATABASE_INDEXING](DATABASE_INDEXING.md) · [CACHE_STRATEGY](CACHE_STRATEGY.md) · [USER_MEMORY_LIFECYCLE](USER_MEMORY_LIFECYCLE.md) · [DATA_RETENTION](DATA_RETENTION.md) · [DATA_MIGRATION](DATA_MIGRATION.md). Collection definitions: [DATABASE_SCHEMA §5–§6](../architecture/DATABASE_SCHEMA.md). Redis keys: [REDIS_DESIGN](../architecture/REDIS_DESIGN.md).

---

## 1. Current Entity–Relationship Diagram

```mermaid
erDiagram
    USER ||--o{ SESSION : has
    USER ||--o{ ACCOUNT : "linked via"
    USER ||--o| PREFERENCES : has
    USER ||--o| USER_LIMITS : has
    USER ||--o{ SCAN : runs
    SCAN ||--o{ SCAN_UNIT : "scores per unit"
    SCAN ||--o{ ISSUE : contains
    SCAN ||--o| SCAN_SOURCE : "stores code (opt-in)"
    SCAN |o--o{ SCAN : "parentScanId (re-scan)"
    SCAN_UNIT ||--o{ ISSUE : "unitId (same scan)"
    ISSUE ||--o| FEEDBACK : "current verdict"
    USER ||--o{ SUPPRESSION : maintains
    SUPPRESSION }o--o{ ISSUE : "matches by fingerprint"
    USER ||--o{ WEAKNESS : "aggregated into"
    USER ||--o{ CODE_UNIT : "owns (owner = userId)"
    SCAN ||--o{ CODE_UNIT : "embedded from"
    USER ||--o{ GITHUB_INSTALLATION : connects
    GITHUB_INSTALLATION ||--o{ REPO_LINK : grants
    REPO_LINK ||--o{ SCAN : "scanned by"
    USER ||--o{ AI_INTERACTION : "userHash"
    AI_INTERACTION ||--o{ AI_FEEDBACK : rated
    KNOWLEDGE_CHUNK }o--o{ AI_INTERACTION : "retrieved (IDs only)"
    USER ||--o{ AUDIT_LOG : "actor / target"
    USER ||--o{ EVENT : produces
```

`CODE_UNIT` with `owner = "corpus"` (reference corpus) and `KNOWLEDGE_CHUNK` belong to no user.

---

## 2. Relationship Catalogue

All references are **application-level** (MongoDB has no foreign keys). "Enforced by" names the code that keeps the reference valid.

| # | From (field) | To | Cardinality | Required | On parent delete | Enforced by |
|---|---|---|---|---|---|---|
| R1 | `session.userId`, `account.userId` | `user._id` | N:1 | Yes | Deleted (Web purge) | Better Auth |
| R2 | `preferences.userId` | `user` | 1:0..1 (lazy) | Yes | Deleted | Unique index + purge job |
| R3 | `user_limits.userId` | `user` | 1:0..1 | Yes | Deleted | Unique index + purge job |
| R4 | `scans.userId` | `user` | N:1 | Yes | Deleted | Purge job |
| R5 | `scans.parentScanId` | `scans._id` | N:0..1 | No | **Set dangling** (child keeps the ID; diff returns `NOT_FOUND`) | BR-4.1 |
| R6 | `scans.repo.repoLinkId` | `repo_links._id` | N:0..1 | Repo/PR scans | Kept (scan keeps `owner/name` copy) | Denormalized copy |
| R7 | `scan_units.scanId` | `scans._id` | N:1 | Yes | **Cascade delete** | BR-10.1 transaction |
| R8 | `issues.scanId` | `scans._id` | N:1 | Yes | **Cascade delete** | BR-10.1 transaction |
| R9 | `issues.unit.id` | `scan_units.unitId` (same `scanId`) | N:1 | Yes | Cascade with scan | Written in the same persist step |
| R10 | `scan_sources.scanId` | `scans._id` | 1:0..1 | Yes | **Cascade delete** | BR-10.1 |
| R11 | `feedback.issueId` | `issues._id` | 1:0..1 (current verdict) | Yes | **Cascade delete** | BR-5.5 |
| R12 | `suppressions.(userId, fingerprint)` | `issues.fingerprint` (any scan of that user) | M:N by value | — | **Kept** when scans are deleted (user decision persists, BR-5.5); deleted with the account | BR-5.3 |
| R13 | `weaknesses.userId` | `user`; derived from `issues` | N:1 | Yes | Recomputed after issue changes; deleted with account | Maintenance job |
| R14 | `code_units.owner` | `user` (or `"corpus"`) | N:1 | Yes | Deleted with account | Purge job |
| R15 | `code_units.scanId` | `scans._id` | N:0..1 | User units | **Cascade delete** (async `purge-scan-cache` job) | BR-10.1 |
| R16 | `github_installations.userId` | `user` | N:1 | Yes | Deleted with account; on GitHub `installation.deleted` the installation and its repo links are deleted | Webhook handler |
| R17 | `repo_links.installationId` | `github_installations` | N:1 | Yes | **Cascade delete** | Webhook handler / purge |
| R18 | `ai_interactions.userHash` | `user` (one-way hash) | N:1 | Yes | Deleted with account (hash computed from userId at purge time) | Purge job |
| R19 | `ai_interactions.scanId / issueId` | `scans` / `issues` | N:0..1 | No | **Set dangling** (metadata only; no content) | — |
| R20 | `ai_feedback.interactionId` | `ai_interactions` | N:1 | Yes | Deleted with interaction (TTL) / account | Purge job |
| R21 | `audit_logs.actorId / targetId` | `user` | N:1 | Yes | **Kept** (365 d TTL); IDs only | Audit policy |
| R22 | `events.userId` (hashed) | `user` | N:1 | No | Deleted with account | Purge job |

---

## 3. Reference Patterns

| Pattern | Where | Why |
|---|---|---|
| **Reference by ID** | All parent/child links | Small documents, independent writes, no joins on hot paths |
| **Denormalized `userId` on every child** | `scan_units`, `issues`, `feedback`, `code_units`, … | Ownership checks and lists without reading the parent (AZ-2) |
| **Denormalized display copies** | `scans.repo.owner/name`, `scans.title`, `issues.unit.name` | History stays readable after a repo link is removed |
| **Embedded bounded summaries** | `scans.issueCounts`, `scans.modelSummary`, `scans.files[]` (≤ 500) | One read for lists and dashboards |
| **Separate collection for unbounded children** | `scan_units`, `issues` | No unbounded arrays inside a document (DATABASE_SCHEMA §4) |
| **Match by value** | `suppressions.fingerprint` ↔ `issues.fingerprint` | Suppression applies to future scans of the same code pattern |
| **Hash instead of ID** | `ai_interactions.userHash`, `events.userId` (hashed) | Analytics/AI logs can't be joined back to a person without the key |

`$lookup` is allowed only in admin reports and maintenance jobs, never in user-facing request paths.

---

## 4. Integrity Rules

| ID | Rule |
|---|---|
| RI-1 | A child is written **after** or **in the same transaction as** its parent, except snippet scans, which write `scan_units` + `issues` first and the scan last with `status: completed`; lists show only completed scans (BR-2.1) |
| RI-2 | Multi-collection deletes use a MongoDB transaction (Atlas clusters are replica sets) or an idempotent job with checkpoints |
| RI-3 | Every child carries the parent's `userId`; writes assert `child.userId === parent.userId` |
| RI-4 | IDs from clients are never trusted as references without an ownership lookup (AZ-3) |
| RI-5 | Unique indexes protect 1:1 and idempotent relations: `preferences.userId`, `user_limits.userId`, `scan_sources.scanId`, `feedback(userId, issueId)`, `issues(scanId, fingerprint, range.startLine)`, `scan_units(scanId, unitId)`, `code_units(owner, unitHash)` |

### 4.1 Orphan sweeper (maintenance, nightly)

| Orphan | Detection | Action |
|---|---|---|
| `issues` / `scan_units` without a scan, older than 1 h | Anti-join on `scanId` in batches of 1,000 | Delete |
| `scan_sources` without a scan | Same | Delete |
| `feedback` without an issue | Same | Delete |
| `code_units` (user-owned) without a scan | Same | Delete |
| Redis `cs:code:{scanId}` without a scan | Not needed (24 h TTL) | — |

Counts are logged as `orphans_removed_total{collection}`; a non-zero count on two consecutive nights raises a warning (indicates a bug in a delete path).

---

## 5. Cascade Matrix

| Event | Deletes | Keeps | Spec |
|---|---|---|---|
| **Delete scan** | `scan_units`, `issues`, `feedback` (of those issues), `scan_sources`, user `code_units` with that `scanId`, Redis `cs:code:{scanId}`, AI cache entries for the scan, dashboard cache | `suppressions`, child scans (their `parentScanId` dangles), `ai_interactions` metadata | BR-10.1 |
| **Delete account** | Everything in R1–R22 for the user, in the order of [DATA_RETENTION §4](DATA_RETENTION.md) | `audit_logs` (IDs only, until TTL) | BR-10.2 |
| **GitHub installation removed** | `github_installations`, its `repo_links` | Scans from those repos (history) | BR-11 |
| **Repo link removed** | `repo_links` entry | Scans (denormalized repo name) | — |
| **Clear feedback** | `feedback` | Suppression removed if verdict was false positive (BR-5) | BR-5 |
| **Model set changes** | Nothing in MongoDB | All stored results keep their `modelSet` | [MODEL_VERSIONING §5](../ml/MODEL_VERSIONING.md) |

---

## 6. Cross-Store Relationships (MongoDB ↔ Redis)

| Redis key | Mirrors / depends on | Source of truth | Rebuild |
|---|---|---|---|
| `cs:mem:{uid}:prefs` | `preferences` | MongoDB | On miss |
| `cs:mem:{uid}:supp` | `suppressions` | MongoDB | On miss |
| `cs:mem:{uid}:recent` | `scans` | MongoDB | On miss |
| `cs:auth:deny` | `user_limits.disabled` + Better Auth `banned` | MongoDB | At startup and on admin change |
| `cs:code:{scanId}` | (no Mongo copy unless opt-in `scan_sources`) | Redis (transient) | Not rebuildable by design |
| `cs:job:{id}:state` | `scans.status` + BullMQ | BullMQ/Mongo | From the scan on reconnect |

Write order: MongoDB first, then Redis ([REDIS_DESIGN §8](../architecture/REDIS_DESIGN.md)).

---

## 7. Cross-Service Identity

`user._id` is created by Better Auth in the Web service and is the `sub` claim in Gateway JWTs. The Gateway stores it as the string `userId` and never writes to identity collections (SB-1). The ML service never sees user IDs.

---

## 8. Tests

| Test | Command |
|---|---|
| Delete-scan cascade leaves no children (all R7–R11, R15) | `pnpm --filter gateway test:int -- cascade-scan` |
| Account purge leaves no document or key with the user ID (AC-F01-6) | `pnpm --filter gateway test:int -- purge-user` |
| Orphan sweeper finds and removes seeded orphans | `pnpm --filter gateway test:int -- orphan-sweeper` |
| `userId` consistency between parent and child (RI-3) | Unit tests on repository write helpers |
