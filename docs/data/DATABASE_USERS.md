# MongoDB Users and Roles

| Field | Value |
|---|---|
| Document ID | DATA-07 |
| Version | 1.0 (Draft) |
| Owner | DA-BE · DA-INFRA (provisioning) · HU-OWNER (creates the users, T-HUM-009) |
| Date | 2026-12-18 |
| Related | [DATABASE_SCHEMA §2](../architecture/DATABASE_SCHEMA.md) · [DATA_MIGRATION](DATA_MIGRATION.md) · [ADR-0005](../architecture/ADR/0005-mongodb-redis-persistence.md) · [SECURITY SP-02](../architecture/SECURITY.md) · T-DB-001, T-HUM-009 |

This document defines the **roles** only. It contains no accounts, passwords or connection strings: the owner creates the users in T-HUM-009 and keeps their secrets in the host secret stores ([ENVIRONMENT_CONFIGURATION §3](../operations/ENVIRONMENT_CONFIGURATION.md)).

---

## 1. Users

| User | Used by | Variable | Rights |
|---|---|---|---|
| `cs_web` | Web (Better Auth) | `MONGODB_URI` (Web) | Read and write the identity collections |
| `cs_gateway` | Gateway API and Worker | `MONGODB_URI` | Read and write the domain collections; read `user`. **No** schema changes |
| `cs_migrate` | Deploy job (`pnpm --filter gateway migrate`) | `MONGODB_MIGRATE_URI` | Schema changes and data migrations; never used by a running service |
| `cs_ingest` | Offline corpus import | — | Write `corpus_units` only |

Every URI names a server only. The database is `MONGODB_DB`, so one URI form works for every environment and a wrong path cannot select another database.

---

## 2. Role definitions (mongosh)

For a self-managed MongoDB. Atlas uses the same privileges as **custom roles** (UI, CLI or API); see §3 for the free tier. Run as an administrator, once per database (`codesentinel_{env}`).

```js
const dbName = "codesentinel_staging";   // per environment
const coll = (collection) => ({ db: dbName, collection });
const rw = ["find", "insert", "update", "remove"];

const IDENTITY = ["session", "account", "verification", "jwks"];            // Better Auth
const DOMAIN = [
  "preferences", "user_limits", "scans", "scan_units", "issues", "scan_sources", "feedback",
  "suppressions", "weaknesses", "code_units", "github_installations", "repo_links",
  "webhook_deliveries", "audit_logs", "events",
  "knowledge_chunks", "ai_interactions", "ai_feedback",
];

db.getSiblingDB("admin").createRole({
  role: "cs_web_role",
  roles: [],
  privileges: [
    ...["user", ...IDENTITY].map((c) => ({ resource: coll(c), actions: rw })),
  ],
});

db.getSiblingDB("admin").createRole({
  role: "cs_gateway_role",
  roles: [],
  privileges: [
    ...DOMAIN.map((c) => ({ resource: coll(c), actions: rw })),
    { resource: coll("user"), actions: ["find"] },   // admin lists only
  ],
});

db.getSiblingDB("admin").createRole({
  role: "cs_migrate_role",
  roles: [],
  privileges: [
    // All collections of this one database. Data migrations read and write domain data.
    { resource: coll(""), actions: [...rw, "createCollection", "createIndex", "dropIndex",
        "collMod", "listCollections", "listIndexes",
        "createSearchIndexes", "updateSearchIndex", "dropSearchIndex", "listSearchIndexes"] },
  ],
});
```

Rules:

- `cs_migrate_role` has **no** `dropCollection` or `dropDatabase`: a destructive change needs the owner and a same-day backup (MG-5). `migrate:down` drops collections, so it is for local and test only, where MongoDB runs without authentication.
- **A migration that adds a collection must add it to the role list above in the same PR**, and the owner updates the live role at deploy. A missing entry shows up as an `Unauthorized` error on first use in staging.
- The Gateway never needs `createIndex` or `createCollection`: `autoIndex` and `autoCreate` are off, and migrations create everything (IX-6).
- Local Docker Compose runs MongoDB without users; these roles apply from staging on.

---

## 3. Atlas free tier (to verify in T-HUM-009)

Custom roles with collection-level privileges must be confirmed to work on the Atlas free tier (M0). If they do not, fall back to **built-in roles scoped to the one database**:

| User | Fallback role |
|---|---|
| `cs_web` | `readWrite` on `codesentinel_{env}` |
| `cs_gateway` | `readWrite` on `codesentinel_{env}` |
| `cs_migrate` | `dbAdmin` and `readWrite` on `codesentinel_{env}` |

The fallback weakens SP-02 (a leaked Web credential could read domain data). T-HUM-009 records which option was used in [DECISIONS](../delivery/DECISIONS.md).

---

## 4. Rotation

Create the new user, update the secret store, redeploy, delete the old user ([ENVIRONMENT_CONFIGURATION §5](../operations/ENVIRONMENT_CONFIGURATION.md)). `cs_migrate` credentials live only in the deploy job's secrets.
