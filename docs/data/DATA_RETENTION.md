# Data Retention and Deletion Policy

| Field | Value |
|---|---|
| Document ID | DATA-05 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma (policy) · DA-BE (implementation) · DA-SEC (review) |
| Date | 2026-12-16 |
| Related | [DATABASE_SCHEMA §8](../architecture/DATABASE_SCHEMA.md) · [DATABASE_RELATIONSHIPS §5](DATABASE_RELATIONSHIPS.md) · [USER_MEMORY_LIFECYCLE](USER_MEMORY_LIFECYCLE.md) · [SECURITY](../architecture/SECURITY.md) · [ADR-0014](../architecture/ADR/0014-source-code-retention.md) · OQ-17 (privacy notice) |

This document is the authoritative retention policy for **every** store. The privacy notice (OQ-17, T-HUM-014) is written from it.

---

## 1. Principles

| ID | Principle |
|---|---|
| DR-1 | **Keep the minimum.** User code is not kept beyond 24 h unless the user opts in |
| DR-2 | **User-owned data lives until the user deletes it**; system data has a fixed lifetime |
| DR-3 | **Deletes are real** (no soft delete) and cascade ([DATABASE_RELATIONSHIPS §5](DATABASE_RELATIONSHIPS.md)) |
| DR-4 | **Automatic expiry** is enforced by TTL indexes (MongoDB) and TTLs (Redis), not by remembering to clean up |
| DR-5 | **Logs and analytics never contain code or personal content**, so their retention doesn't extend the life of user code |

---

## 2. Retention Schedule

| Data class | Store | Retention | Mechanism | Deleted earlier when |
|---|---|---|---|---|
| Identity (`user`, `account`) | MongoDB (Web) | Until account deletion | Purge | Account deleted |
| Sessions | MongoDB + Redis `ba:*` | 7 days idle | TTL | Sign-out, ban |
| OAuth state / verification | MongoDB | Minutes (Better Auth expiry) | TTL | Use |
| Preferences, limits, AI consent | MongoDB | Until account deletion | Purge | — |
| Scans, scan units, issues | MongoDB | Until the user deletes the scan or account | Cascade | Scan / account deleted |
| Feedback | MongoDB | With its issue | Cascade | Issue's scan deleted |
| Suppressions | MongoDB | Until cleared or account deletion | Purge | Verdict cleared |
| Weaknesses | MongoDB | Recomputed; deleted with account | Purge | — |
| **Stored code** (`scan_sources`, opt-in) | MongoDB | While scan exists | Cascade | Scan deleted; "Delete stored code"; account |
| **Transient code** | Redis `cs:code:*` | **24 h** | TTL | Scan deleted |
| Uploaded archives | Redis `cs:upload:*` | ≤ 1 h (deleted when read) | TTL + delete | Job reads it |
| Repo source fetched for a scan | Worker memory / temp dir | Duration of the job | Deleted at job end | — |
| User code embeddings | MongoDB `code_units` | With the scan | Cascade | Scan / account deleted |
| Caches | Redis | 5 min – 7 d ([REDIS_DESIGN §4](../architecture/REDIS_DESIGN.md)) | TTL | Invalidation |
| GitHub installations, repo links | MongoDB | Until uninstall or account deletion | Webhook / purge | Uninstall |
| GitHub installation tokens | Gateway memory | ≤ 1 h (GitHub expiry) | Expiry | — |
| Webhook deliveries (IDs only) | MongoDB | 30 days | TTL | — |
| AI chat threads | Redis | 24 h after last message | TTL | Consent revoked, account |
| AI interaction log (metadata only) | MongoDB `ai_interactions` | 180 days | TTL | Account |
| AI feedback | MongoDB `ai_feedback` | 180 days | TTL | Account |
| AI provider side | Anthropic API / Voyage | Per provider terms (no training on API data; provider log retention as published) | Provider | — ([LLM_SPECIFICATION](../ai/LLM_SPECIFICATION.md)) |
| Audit logs | MongoDB | 365 days | TTL | Never earlier (accountability); IDs only |
| Product events | MongoDB `events` | 180 days | TTL | Account |
| Client error reports | Logs | As logs | — | — |
| Application logs | Log backend | 7–14 days (tier-dependent) | Backend retention | — |
| Traces | Trace backend | 7 days | Backend retention | — |
| Metrics | Metrics backend | 30 days (aggregates) | Backend retention | — |
| Database backups ([BACKUP_AND_RECOVERY](../operations/BACKUP_AND_RECOVERY.md)) | Owner-run `mongodump` (encrypted) | 4 weekly copies (28 days) | Rotation script | — (deleted users disappear from backups within 28 days) |
| Feedback exports (FR-MEM-05) | Owner's machine | Delete after analysis; max 90 days | Manual, recorded | — |
| Public datasets, model files | Owner storage / release assets | Project lifetime | Manual | — |

Free-tier Atlas clusters may not include managed backups (**verify** at T-HUM-001); the owner-run weekly dump covers this until a paid tier is used.

---

## 3. Deletion Service Levels

| Request | Target |
|---|---|
| Delete scan | Immediate in MongoDB (transaction); Redis keys immediately; embeddings by async job ≤ 1 h |
| Delete stored code | Immediate |
| Delete account | Purge job completes ≤ 24 h (normally minutes); denylisted immediately; gone from backups ≤ 28 days |
| Revoke AI consent | Immediate for new calls; AI threads deleted immediately |
| GitHub uninstall | On webhook receipt |

---

## 4. Account Purge Order

Idempotent `maintenance/purge-user` job with a checkpoint per step (resumes after a crash):

1. Add to denylist; revoke sessions (Web internal route).
2. `code_units` (owner = user) → `scan_units` → `issues` → `feedback` → `suppressions` → `weaknesses` → `scan_sources` → `scans`.
3. `repo_links` → `github_installations` (GitHub App stays installed on GitHub; the user can uninstall there).
4. `ai_feedback`, `ai_interactions` (by `userHash`), `events` (hashed user ID).
5. `preferences` → `user_limits`.
6. Redis: `cs:mem:{uid}:*`, `cs:quota:{uid}:*`, `cs:ai:budget:user:{uid}:*`, `cs:ai:threads:{uid}` and listed threads, `cs:jobs:active:{uid}`.
7. Audit entry `account.deleted` (actor = user, no content).
8. Web internal route deletes `session`, `account`, `user`.
9. Remove from denylist (no longer needed once the identity is gone).

Verification test: after the job, no document or key contains the user's ID (AC-F01-6).

---

## 5. Implementation

| Mechanism | Where |
|---|---|
| TTL indexes | Created by migrations ([DATABASE_INDEXING §2](DATABASE_INDEXING.md)): `session.expiresAt`, `verification.expiresAt`, `webhook_deliveries.receivedAt` (30 d), `audit_logs.createdAt` (365 d), `events.at` (180 d), `ai_interactions.createdAt` (180 d), `ai_feedback.createdAt` (180 d) |
| Redis TTL | Key builders require a TTL (TTL-1) |
| Cascades | `modules/scans/delete.ts`, `workers/maintenance/purge-user.ts`, `purge-scan-cache.ts` |
| Sweepers | Orphan sweeper (nightly), stuck-scan sweeper (5 min) |
| Backup rotation | `infra/scripts/backup-mongo.sh` (owner, weekly) with 4-copy rotation |

---

## 6. Changing the Policy

Shortening a retention period applies immediately via a migration that updates TTL indexes (`collMod`). Lengthening one, or keeping any new kind of user content, requires an owner decision (DECISIONS entry) and an update of the privacy notice **before** release.
