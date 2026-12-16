# User Memory Lifecycle: Creation, Retrieval and Deletion

| Field | Value |
|---|---|
| Document ID | DATA-04 |
| Version | 1.0 (Draft) |
| Owner | DA-BE · DA-AI (AI memory) |
| Date | 2026-12-16 |
| Related | [ADR-0005](../architecture/ADR/0005-mongodb-redis-persistence.md) · [MEMORY_DESIGN](../ai/MEMORY_DESIGN.md) (AI memory types M1–M7) · [BUSINESS_LOGIC §2–§7, §10](../backend/BUSINESS_LOGIC.md) · [DATA_RETENTION](DATA_RETENTION.md) · FR-MEM-01–05 · FR-HIST-01–06 |

"User memory" is everything the platform remembers about a user so that each visit builds on the last: **short-term memory in Redis** (fast, expiring) and **long-term memory in MongoDB** (durable until the user deletes it).

---

## 1. Memory Inventory

| ID | Memory item | Tier | Store | Created when | Read when | Lifetime |
|---|---|---|---|---|---|---|
| UM-1 | Preferences | Long | `preferences` | First read (lazy, defaults) | Every analysis; settings page | Until account deletion |
| UM-2 | Preferences snapshot | Short | `cs:mem:{uid}:prefs` | First read after a miss | Every analysis | 1 d / until change |
| UM-3 | Scan history (scans, units, issues) | Long | `scans`, `scan_units`, `issues` | Each completed signed-in scan | History, dashboard, scan pages | Until scan or account deletion |
| UM-4 | Recent scans | Short | `cs:mem:{uid}:recent` | Each scan | Sidebar, ⌘K, `/me` | 30 d, max 10 |
| UM-5 | Feedback verdicts | Long | `feedback` | User marks an issue | Issue views, insights, export | Until issue/scan/account deletion |
| UM-6 | Suppressions | Long | `suppressions` | Verdict "false positive" | Every analysis (personalization) | Until cleared or account deletion (survive scan deletion) |
| UM-7 | Suppression set | Short | `cs:mem:{uid}:supp` | First analysis after a miss | Every analysis | 1 d |
| UM-8 | Recurring weaknesses | Long (derived) | `weaknesses` | Recomputed after scans/feedback | Insights | Recomputed; deleted with account |
| UM-9 | Stored code (opt-in) | Long | `scan_sources` | Scan with `saveCode = true` | Code viewer, explanations | Until scan deletion or "Delete stored code" |
| UM-10 | Transient code | Short | `cs:code:{scanId}` | Every signed-in scan | Code viewer / explain within 24 h | 24 h |
| UM-11 | Own code embeddings | Long | `code_units` (owner = user) | After scan, if similar search is on (R3) | Similar-code search | Until scan/account deletion |
| UM-12 | Usage counters | Short | `cs:quota:*`, `cs:ai:budget:user:*` | Each analysis / AI call | Limits | 36 h / 40 d |
| UM-13 | AI memory (threads, profile, feedback, response cache, interaction log) | Short + Long | See [MEMORY_DESIGN](../ai/MEMORY_DESIGN.md) | AI features (R2+) | AI features | Per MEMORY_DESIGN (threads 24 h idle; log 180 d) |
| UM-14 | AI consent | Long | `preferences.aiConsent` | User grants/revokes | Before any provider call | Until changed / account deletion |

---

## 2. Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Created: user action (scan, feedback, setting)
    Created --> Active: stored (Mongo) / cached (Redis)
    Active --> Retrieved: request needs it
    Retrieved --> Active
    Active --> Updated: user changes it / recompute
    Updated --> Active
    Active --> Expired: TTL (short-term only)
    Expired --> Active: rebuilt from long-term on next read
    Active --> Deleted: user deletes item / scan / account
    Deleted --> [*]
```

| Stage | Rules |
|---|---|
| **Create** | Only from authenticated actions; guests create **no** memory (BR-1.8). Long-term first, short-term after (write order) |
| **Retrieve** | Short-term first; on miss read long-term and rebuild the short-term copy. One Redis pipeline per analysis reads UM-2, UM-7, UM-12 |
| **Update** | Write long-term, then invalidate or update short-term ([CACHE_STRATEGY §3](CACHE_STRATEGY.md)) |
| **Expire** | Short-term only, by TTL. Long-term never expires silently, except system logs listed in [DATA_RETENTION](DATA_RETENTION.md) |
| **Delete** | Real deletes (no soft delete). Cascades per [DATABASE_RELATIONSHIPS §5](DATABASE_RELATIONSHIPS.md) |
| **Export** | Feedback export (FR-MEM-05, admin) and scan exports (JSON/SARIF/PDF, user) |

---

## 3. Retrieval in a Request (analysis)

```
1. Pipeline GET cs:mem:{uid}:prefs, SMEMBERS cs:mem:{uid}:supp, GET cs:quota:{uid}:{day}
2. prefs miss → preferences.findOne({userId}) → HSET + EXPIRE 1 d
3. supp miss  → suppressions.find({userId}, {fingerprint:1}) → SADD + EXPIRE 1 d (empty set stored as a sentinel member "∅")
4. Use prefs (policy, minSeverity, rulePacks) and suppressions in personalize()
5. After persist: LPUSH + LTRIM recent; DEL dashboard cache; enqueue weakness aggregation (debounced)
```

Budget: memory reads add ≤ 5 ms p95 to an analysis (one round trip when warm).

---

## 4. User Controls

| Control | Where | Effect |
|---|---|---|
| Change preferences | Settings › Preferences | UM-1 updated, UM-2 invalidated |
| Save code with history | Settings › Preferences | Future scans create UM-9; existing stored code is kept until deleted |
| Delete stored code | Settings › Preferences (button) | Deletes all `scan_sources` for the user; scans remain without code |
| Clear a verdict / unsuppress | Issue drawer; "Show suppressed" filter | UM-5/UM-6 updated |
| Delete a scan | History, scan page | UM-3, UM-5 (that scan), UM-9, UM-10, UM-11 for the scan deleted; UM-6 kept |
| Revoke AI consent | Settings › Privacy & AI | No further provider calls; AI threads deleted |
| Delete account | Settings › Privacy & AI | All UM-* deleted (purge job, BR-10.2) |

---

## 5. What Is Never Remembered

- Guest code or results (beyond the anonymous analysis cache keyed by code hash).
- User code in logs, traces, analytics events, AI interaction logs or the AI profile memory ([MEMORY_DESIGN §8](../ai/MEMORY_DESIGN.md)).
- Code from scans without opt-in, after 24 h.
- Anything inferred about the user beyond aggregates of their own findings (weaknesses).

---

## 6. Tests

| Test | Command |
|---|---|
| Short-term rebuild on miss for UM-2, UM-4, UM-7 | `pnpm --filter gateway test:int -- memory-rebuild` |
| Guest creates no memory | `pnpm --filter gateway test:int -- guest-no-memory` |
| Suppression survives scan deletion, disappears with account | `pnpm --filter gateway test:int -- suppression-lifecycle` |
| Delete stored code removes all `scan_sources` | `pnpm --filter gateway test:int -- delete-stored-code` |
