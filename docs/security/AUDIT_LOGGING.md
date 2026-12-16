# Audit Logging

| Field | Value |
|---|---|
| Document ID | SEC-07 |
| Version | 1.0 (Draft) |
| Owner | DA-BE (implementation) · DA-SEC (event list) |
| Date | 2026-12-16 |
| Related | [DATABASE_SCHEMA §6.13](../architecture/DATABASE_SCHEMA.md) (`audit_logs`) · [AUTHORIZATION_RULES](../backend/AUTHORIZATION_RULES.md) · [LOGGING_MONITORING §3](../architecture/LOGGING_MONITORING.md) (operational logs) · T6, T31 |

Audit logs answer **who did what to whom, when, and why** for security-relevant actions. They are separate from operational logs: stored in MongoDB `audit_logs`, append-only from the application, retained 365 days.

---

## 1. What Is Audited

| Action | Actor | Target | `meta` (never code or secrets) | Release |
|---|---|---|---|---|
| `user.disable` / `user.enable` | admin | user | `reason` (required for disable) | R1 |
| `quota.update` | admin | user | `from`, `to` | R1 |
| `job.retry` / `job.discard` | admin | job | `queue`, `reason` | R1 |
| `feedback.export` | admin | dataset | `filters`, `rowCount` | R2 |
| `account.delete` | user / system | user | `requestedAt`, `completedAt` | R1 |
| `storedcode.delete` | user | user | `scanCount` | R1 (#45) |
| `github.install` / `github.uninstall` | user / system | installation | `accountLogin`, `repoCount` | R2 |
| `ai.consent.grant` / `ai.consent.revoke` | user | user | `scope` | R2 |
| `admin.role.change` | owner (script) | user | `from`, `to` | R1 |
| `modelset.deploy` / `modelset.rollback` | system (CI) | dataset | `modelSet`, `previous` | R1 |
| `flag.change` | system (deploy) | dataset | `flag`, `from`, `to` | R1 |

Not audited here (operational logs cover them): sign-ins, analyses, rate-limit events. Sign-in failures and blocks are security **events** in operational logs, alerting via `AuthFailureSpike`.

`DATABASE_SCHEMA §6.13` action enum is extended with `storedcode.delete`, `github.install`, `github.uninstall`, `ai.consent.grant`, `ai.consent.revoke`, `admin.role.change`, `modelset.deploy`, `modelset.rollback`, `flag.change` (schema-change PR by DA-BE).

## 2. Rules

| Rule | Detail |
|---|---|
| AL-1 | Written in the **same transaction** as the change it records (Mongo transaction); if the audit write fails, the action fails |
| AL-2 | Application code may only `insertOne` into `audit_logs`; the Gateway DB user has no `update`/`delete` on it (separate role); TTL index is the only deletion path |
| AL-3 | `actorId` and `targetId` are internal IDs; no emails, names, code, tokens or IP addresses in `meta` |
| AL-4 | `requestId` links to traces and logs for the same request |
| AL-5 | Account purge keeps `account.delete` entries (user ID only) so deletions can be replayed after a backup restore ([BACKUP_AND_RECOVERY §4](../operations/BACKUP_AND_RECOVERY.md)) |
| AL-6 | Admins can read audit entries (`GET /admin/audit`, R2); nobody can edit them through the app |
| AL-7 | System actions from CI/scripts use `actorRole: "system"` and `actorId` = workflow run ID |

## 3. Implementation

```ts
// modules/admin/service.ts (sketch)
await withTransaction(async (session) => {
  await users.setDisabled(userId, true, { session });
  await audit.write({ actorId: ctx.user.id, actorRole: "admin", action: "user.disable",
    targetType: "user", targetId: userId, meta: { reason }, requestId: ctx.requestId }, { session });
});
```

`audit.write` validates `action` against the enum and strips unknown `meta` keys (Zod schema per action).

## 4. Review

| When | What |
|---|---|
| Weekly (owner) | Admin overview shows audit entries of the last 7 days |
| Incident | Query by `targetId` / time range; join with logs via `requestId` |
| Release | Check that new admin/security actions have audit entries (SECURITY_TEST_PLAN checklist) |

Query: `mongosh "$MONGODB_URI" --eval 'db.audit_logs.find({targetType:"user", targetId:"<id>"}).sort({createdAt:-1}).limit(50)'`

## 5. Tests

| Test | Expectation |
|---|---|
| Each audited action writes exactly one entry with correct fields | API-16 |
| Audit write failure rolls back the action | Integration test with fault injection |
| Gateway DB user cannot update/delete `audit_logs` | Integration test against Mongo role |
| No PII/code in `meta` | Schema tests + marker test |
