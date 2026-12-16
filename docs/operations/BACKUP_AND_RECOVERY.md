# Backup and Recovery

| Field | Value |
|---|---|
| Document ID | OPS-07 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma (runs backups, holds keys) · DA-INFRA (scripts) |
| Date | 2026-12-16 |
| Related | [DATA_RETENTION §2](../data/DATA_RETENTION.md) (backup retention) · [FAILURE_HANDLING §3](FAILURE_HANDLING.md) (RTO/RPO) · [ROLLBACK_PLAN §5](ROLLBACK_PLAN.md) · [MODEL_REGISTRY](../ml/MODEL_REGISTRY.md) |

---

## 1. What Is Backed Up

| Asset | Method | Frequency | Retention | Location |
|---|---|---|---|---|
| MongoDB (prod) | Atlas managed backups **if the tier includes them** (verify at T-HUM-001); otherwise owner-run `mongodump` | Weekly (Sunday) + before each migration that rewrites data | 4 weekly copies (28 days) | Encrypted archive in owner's private storage bucket |
| MongoDB (staging) | Not backed up (rebuildable from seed) | — | — | — |
| Redis | **Not backed up**: caches, rate limits and queues are rebuildable; in-flight jobs may be lost and users can re-run them | — | — | — |
| Model sets | Immutable bundles in the model store + MLflow; ML images in registry | On release | All `released`/`deprecated` sets | Model store, registry |
| Code, docs, task data | Git (GitHub) | Continuous | Forever | GitHub + owner's local clone |
| Config and secrets | Secret stores; names in `.env.example` | On change | — | Owner's password manager holds recovery copies of secrets |
| Datasets | Re-downloadable; checksums in repo | — | — | Source sites ([DATASET_LICENSES](../ml/DATASET_LICENSES.md)) |

Not backed up on purpose: transient code (Redis `cs:code:*`), all other Redis contents, logs beyond provider retention.

## 2. Backup Procedure (owner)

```bash
# 1. Dump (read-only backup user)
mongodump --uri "$MONGODB_BACKUP_URI" --gzip --archive=cs-$(date -u +%F).archive.gz
# 2. Encrypt (age, owner's key)
age -r "$BACKUP_AGE_RECIPIENT" -o cs-$(date -u +%F).archive.gz.age cs-$(date -u +%F).archive.gz && shred -u cs-*.archive.gz
# 3. Upload and rotate (keeps 4 newest)
pnpm --filter gateway ops:backup-rotate --file cs-$(date -u +%F).archive.gz.age
```

Rules:
- BK-1 The backup DB user has `backup` role only, separate from service users.
- BK-2 Backups are encrypted before leaving the machine; the decryption key lives only in the owner's password manager.
- BK-3 Transient code lives only in Redis (`cs:code:*`, 24 h) and is never backed up; stored code (`scan_sources`) exists, and is backed up, only for users with save-code on.
- BK-4 Deleted accounts disappear from backups within 28 days through rotation (DATA_RETENTION §2). After a restore, re-apply deletions (§4 step 5).
- BK-5 Agents MUST NOT run backups or hold backup keys; they may write and test the scripts against staging.

## 3. Recovery Objectives

| Objective | Target |
|---|---|
| RPO | ≤ 7 days (weekly dump); Atlas backup interval if available |
| RTO | ≤ 4 h (owner available) |

## 4. Restore Procedure (MongoDB)

1. Decide scope: full restore vs single collections (`--nsInclude 'codesentinel.scans'`).
2. Put the app in maintenance: `FLAGS=maintenance=on` on Gateway (writes return 503) and restart.
3. Restore into a **new** database first and verify:
   ```bash
   age -d -i ~/.config/age/key.txt cs-<date>.archive.gz.age > restore.archive.gz
   mongorestore --uri "$MONGODB_ADMIN_URI" --gzip --archive=restore.archive.gz \
     --nsFrom 'codesentinel.*' --nsTo 'codesentinel_restore.*'
   pnpm --filter gateway ops:verify-restore --db codesentinel_restore
   ```
   (`verify-restore`: collection counts, index catalogue, migration version, sample reads.)
4. Switch: rename databases or point `MONGODB_URI` at the restored DB; run `pnpm --filter gateway migrate` to reach the current schema.
5. Re-apply deletions: run `ops:replay-deletions --since <backup date>`; it reads `audit_logs` entries with `action: "account.delete"` (user IDs only, 365-day TTL) and re-runs the purge so deleted users stay deleted. Stored-code deletions (#45) are replayed the same way once they are audited (see [AUDIT_LOGGING §2](../security/AUDIT_LOGGING.md)).
6. Exit maintenance; smoke test; note data lost between backup and incident in an incident note.

## 5. Full Environment Rebuild

From nothing (e.g. region loss): provision per [DEPLOYMENT §1](DEPLOYMENT.md) → set secrets → deploy the last good images by SHA → restore MongoDB (§4) → Redis starts empty → update DNS.

## 6. Restore Test

| When | What | Pass |
|---|---|---|
| Monthly (nightly workflow, first Sunday) | Restore latest **staging-format** dump into an ephemeral container; run `ops:verify-restore` | Counts match manifest; indexes present |
| Before each milestone release | Owner restores latest prod backup into a scratch Atlas DB and runs `ops:verify-restore` | Pass; time recorded |

## 7. Commands

| Task | Command |
|---|---|
| List backups | `pnpm --filter gateway ops:backup-rotate --list` |
| Verify a restored DB | `pnpm --filter gateway ops:verify-restore --db <name>` |
| Replay deletions | `pnpm --filter gateway ops:replay-deletions --since <YYYY-MM-DD>` |
