# Redis Design: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-18 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma · DA-BE (implementation) |
| Date | 2026-12-16 |
| Related | [DATABASE_SCHEMA §7](DATABASE_SCHEMA.md) (summary key table) · [MEMORY_DESIGN](../ai/MEMORY_DESIGN.md) (AI memory) · [SCALABILITY §4.5](SCALABILITY.md) · [INTEGRATIONS §5](INTEGRATIONS.md) · [ERROR_HANDLING §6](ERROR_HANDLING.md) · [ADR-0005](ADR/0005-mongodb-redis-persistence.md) |

This is the authoritative Redis specification: roles, key naming, every key with its type and TTL, memory and command budgets, and failure behaviour. [DATABASE_SCHEMA §7](DATABASE_SCHEMA.md) keeps a short summary that must match this document.

---

## 1. Role of Redis

Redis is the platform's **short-term memory**. Nothing in Redis is the only copy of anything that must survive a flush, except in-flight queue jobs (which can be re-submitted).

| Role | Used by | Data |
|---|---|---|
| R-1 **Cache** | Gateway | Analysis results, explanations, model set, dashboard aggregates, AI responses, embeddings, retrieval results |
| R-2 **Short-term user memory** | Gateway | Preferences snapshot, suppressed fingerprints, recent scans, AI chat threads |
| R-3 **Transient code** | Gateway | Normalized code for 24 h after a scan (ADR-0014), uploads for 1 h |
| R-4 **Protection** | Gateway | Rate limits, quotas, idempotency records, single-use tokens, denylist, AI budgets |
| R-5 **Async work** | Gateway API + Worker | BullMQ queues, job state, cancellation flags |
| R-6 **Real-time fan-out** | Worker → API | Pub/sub progress channels |
| R-7 **Session cache** | Web (Better Auth) | Secondary storage for sessions and auth rate limits (`ba:*`) |

---

## 2. Deployment

| Setting | Value | Why |
|---|---|---|
| Engine | Redis 8 (or a fully protocol-compatible managed service) | BullMQ needs Lua, blocking commands and pub/sub ([INTEGRATIONS §5](INTEGRATIONS.md)) |
| Instances | **One** instance at beta; split into *queue* and *cache* instances when memory or command budget passes 70% (§7) | Free tier first (A-13) |
| Eviction | `maxmemory-policy noeviction` on any instance holding BullMQ keys; `allkeys-lru` on a cache-only instance after the split | BullMQ requirement |
| TLS | Required (`rediss://`) outside local dev (NFR-SEC-01) | — |
| Auth | ACL users per service: `web` (`~ba:*`), `gateway` (`~cs:* ~bull:*`) where the provider supports ACLs; otherwise one password | Least privilege |
| Persistence | Provider default (snapshots). Not relied upon for correctness | Cache semantics |
| Local | `redis:8` container in `infra/docker-compose.yml`; Testcontainers in tests | Parity |
| Clients | `ioredis` 6 (Gateway: 3 connections: `cmd`, `pub`, `sub`; BullMQ creates its own); Better Auth Redis storage (Web) | Pub/sub needs a dedicated connection |

---

## 3. Key Naming

```
cs:{env?}:{domain}:{entity}:{id}[:{qualifier}]
```

| Part | Rule |
|---|---|
| `cs:` | Fixed prefix for everything the Gateway owns. `ba:` for Better Auth; `bull:` for BullMQ |
| `{env}` | Added only when environments share one instance (`REDIS_KEY_ENV=staging`). Catalogue below omits it |
| `{domain}` | `cache`, `mem`, `code`, `rl`, `quota`, `idem`, `auth`, `st`, `job`, `upload`, `ml`, `dash`, `ai`, `emb`, `ret` |
| IDs | Opaque IDs or hex sha256; never emails, names or raw code |
| Builders | **All keys come from typed builders** in `apps/gateway/src/data/keys.ts` (`createKeys(REDIS_KEY_ENV)`); each returns `{ name, kind, ttlSeconds }`, validates every ID segment (`[A-Za-z0-9_.-]{1,128}`, so an ID can never add a `:` segment or reach another key) and throws without echoing the value. An ESLint rule (`no-restricted-syntax`) forbids string and template literals starting with `cs:` outside `keys.ts` |
| Writes | TTLs and the `SET … EX` / `MULTI … EXPIRE` helpers live in `apps/gateway/src/data/ttl.ts` (`setWithTtl`, `writeWithTtl`); they refuse a key without a TTL (the denylist and pub/sub channels) |

```ts
// apps/gateway/src/data/keys.ts (sketch)
const keys = createKeys(config.redis.keyEnv);                 // keyEnv = REDIS_KEY_ENV
keys.analysis(hash, lang, modelSet);   // { name: "cs:cache:an:…", kind: "string", ttlSeconds: 604800 }
await setWithTtl(redis, keys.transientCode(scanId), gz);       // SET key value EX 86400
await writeWithTtl(redis, keys.memSuppressed(uid), (tx) => tx.sadd(key.name, fp));   // MULTI … EXPIRE
// …one builder per row in §4
```

---

## 4. Key Catalogue

TTLs marked † are configurable (NFR-MNT-07). "Max size" is the cap enforced in code.

### 4.1 Cache (R-1)

| Key | Type | TTL | Max size | Writer | Notes |
|---|---|---|---|---|---|
| `cs:cache:an:{hash}:{lang}:{modelSet}` | string (gzip JSON) | 7 d † | 256 KB/value | API | ML result **before** personalization; policy, suppression and min-severity are applied after reading, so one entry serves every policy (FR-ANL-11) |
| `cs:cache:ex:{unitHash}:{model}:{ver}` | string (gzip JSON) | 7 d † | 64 KB | API | SHAP / IG attributions |
| `cs:ml:modelset` | string | 60 s | — | API | Active model set from `GET /v1/models`; part of the analysis key |
| `cs:dash:{uid}:{range}` | string (JSON) | 5 min | 32 KB | API | Dashboard summary; deleted on new scan for `uid` |
| `cs:ai:resp:{hash}` | string (JSON) | 7 d † | 16 KB | API | LLM response cache ([AI_COST_OPTIMIZATION CO-3](../ai/AI_COST_OPTIMIZATION.md)) |
| `cs:ai:resp:byScan:{scanId}` | set | 7 d | 200 members | API | Index for deleting a scan's AI cache entries |
| `cs:emb:{model}:{dims}:{sha256}` | string (float16 bytes, base64) | 1 d † | 4 KB | API | Query embeddings ([EMBEDDING_STRATEGY](../ai/EMBEDDING_STRATEGY.md)). Stored as float16 and kept 1 d (not 7 d) to fit the memory budget; see §7 |
| `cs:ret:{kbVersion}:{hash}` | string (JSON: IDs + scores) | 1 d | 4 KB | API | Retrieval results ([RETRIEVAL_STRATEGY](../ai/RETRIEVAL_STRATEGY.md)) |

### 4.2 Short-term user memory (R-2)

| Key | Type | TTL | Max size | Notes |
|---|---|---|---|---|
| `cs:mem:{uid}:prefs` | hash | 1 d | ~10 fields | Snapshot of `preferences`; deleted on update (write-through invalidation) |
| `cs:mem:{uid}:supp` | set | 1 d | 5,000 members | Suppressed fingerprints; rebuilt from `suppressions` on miss |
| `cs:mem:{uid}:recent` | list | 30 d | 10 items (`LTRIM`) | Recent scan summaries for the sidebar |
| `cs:ai:thread:{threadId}` | hash | 24 h idle | — | Chat thread meta ([MEMORY_DESIGN §3](../ai/MEMORY_DESIGN.md)) |
| `cs:ai:thread:{threadId}:msgs` | list | 24 h idle | 40 messages | Turns (summarized after 8) |
| `cs:ai:threads:{uid}` | zset | 24 h idle | 20 threads | Oldest removed on insert |

### 4.3 Transient data (R-3)

| Key | Type | TTL | Max size | Notes |
|---|---|---|---|---|
| `cs:code:{scanId}` | string (gzip) | 24 h | 200 KB (snippet) / 1 MB (upload subset) | Allows viewing and explaining right after a scan; never persisted unless opted in |
| `cs:upload:{uploadId}` | string (bytes) | 1 h | 10 MB | Archive waiting for the Worker; deleted when the job reads it. Must move to temp object storage if uploads exceed the memory budget (§7) |

### 4.4 Protection (R-4)

| Key | Type | TTL | Notes |
|---|---|---|---|
| `cs:rl:{subject}:{route}` | zset (timestamps) | window + 1 s | Sliding-window limiter (§5.1); `subject` = `u:{uid}` or `ip:{sha256(ip)}` |
| `cs:quota:{uid}:{yyyymmdd}` | string counter | 36 h | Daily analysis quota (UTC day) |
| `cs:idem:{uid}:{key}` | string (JSON: status, request hash, response ref) | 24 h | §5.2 |
| `cs:st:{jti}` | string | 60 s (stream) / 5 min (upload) | Single-use token marker; consumed with `GETDEL` |
| `cs:auth:deny` | set | none (managed) | Disabled user IDs; source of truth is `user.disabled` in MongoDB; rebuilt at startup and on admin change. The only Gateway key without a TTL, bounded by user count |
| `cs:ai:budget:user:{uid}:{yyyymmdd}` | string counter (micro-USD) | 40 d | AI per-user daily spend |
| `cs:ai:budget:global:{yyyymm}` | string counter (micro-USD) | 40 d | AI monthly spend (hard cap) |

### 4.5 Async work and fan-out (R-5, R-6)

| Key | Type | TTL | Notes |
|---|---|---|---|
| `bull:{queue}:*` | BullMQ structures | Completed jobs: keep last 100 / 1 d; failed: 7 d (DLQ) | Queues `analysis`, `pr-review`, `maintenance`; `removeOnComplete` / `removeOnFail` set so queues don't grow without bound |
| `cs:job:{id}:state` | hash | 1 d | Last status/phase/done/total/scanId for SSE catch-up |
| `cs:job:{id}:ev` | pub/sub channel | — | Event messages ([API_CONTRACTS §5](API_CONTRACTS.md)) |
| `cs:job:{id}:seq` | string counter | 1 d | Event sequence numbers |
| `cs:job:{id}:cancel` | string | 1 h | Set by API; Worker checks between batches |
| `cs:jobs:active:{uid}` | set | 1 d | Fairness cap (1 active repo scan + 2 queued per user, [SCALABILITY §4.3](SCALABILITY.md)) |

### 4.6 Web (R-7)

| Key | Type | TTL | Notes |
|---|---|---|---|
| `ba:*` | strings | Session TTL (7 d idle) / auth rate-limit windows | Managed by Better Auth secondary storage; sessions also stored in MongoDB |

---

## 5. Access Patterns

### 5.1 Sliding-window rate limit (atomic Lua)

```lua
-- KEYS[1] = cs:rl:{subject}:{route}; ARGV = now_ms, window_ms, limit, member
redis.call('ZREMRANGEBYSCORE', KEYS[1], 0, ARGV[1] - ARGV[2])
local n = redis.call('ZCARD', KEYS[1])
if n >= tonumber(ARGV[3]) then
  local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
  return {0, n, oldest[2]}            -- blocked; caller computes Retry-After
end
redis.call('ZADD', KEYS[1], ARGV[1], ARGV[4])
redis.call('PEXPIRE', KEYS[1], ARGV[2] + 1000)
return {1, n + 1, 0}
```

### 5.2 Idempotency

1. `SET cs:idem:{uid}:{key} {"status":"processing","hash":…} NX EX 86400`.
2. If `NX` fails: same hash and `processing` → `409 IDEMPOTENCY_IN_PROGRESS`; same hash and `done` → replay stored response reference; different hash → `422 IDEMPOTENCY_KEY_REUSED`.
3. On success: overwrite with `{"status":"done","ref":"scn_…"}` keeping the TTL (`SET … KEEPTTL`).
4. On failure: `DEL` so the client can retry.

### 5.3 Analysis cache read path

```
key = keys.analysis(sha256(normalize(code)), lang, modelSet)
hit = GET key → gunzip → personalize(prefs, suppressions, policy) → respond (cached: true)
miss → ML → SET key gzip(result) EX 7d (unless write shedding is on, §7.3) → personalize → respond
```

### 5.4 Pipelining and command economy

- Read `prefs`, `supp` and `quota` in **one pipeline** per analysis.
- Never poll Redis in loops; SSE uses pub/sub, Workers use BullMQ blocking pops.
- `SCAN` (never `KEYS`) for maintenance, with `COUNT 500`, only in maintenance jobs.

---

## 6. TTL Policy

Implemented in `data/ttl.ts` and `data/keys.ts` (T-DB-002); the unit test `keys.test.ts` lists every builder with its documented name and TTL, so a new key cannot be added without a row here and a row there.

| Rule | Detail |
|---|---|
| TTL-1 | **Every `cs:*` key has a TTL**, except `cs:auth:deny` (bounded). Enforced by builders that require a TTL argument, plus a nightly `maintenance` audit that samples keys with `TTL = -1` and alerts |
| TTL-2 | TTL is set in the **same command** as the write (`SET … EX`, or `MULTI` with `EXPIRE`) |
| TTL-3 | Sliding TTLs (threads, sessions) refresh on activity only |
| TTL-4 | Deletion beats expiry for privacy: scan delete removes `cs:code:{scanId}`, `cs:ai:resp:byScan:{scanId}` members, dashboard keys; account purge removes `cs:mem:{uid}:*`, `cs:quota:{uid}:*`, `cs:ai:*:{uid}*` ([DATABASE_SCHEMA §8](DATABASE_SCHEMA.md)) |
| TTL-5 | Cache keys include the **version** of whatever produced them (`modelSet`, `kbVersion`, model version), so deploys invalidate automatically without mass deletes |

---

## 7. Memory and Command Budget

### 7.1 Memory estimate (beta: ~20 users)

| Component | Assumption | Estimate |
|---|---|---|
| Analysis cache | 2,000 entries × ~8 KB gzip | 16 MB |
| Explanation cache | 600 × ~8 KB | 5 MB |
| Transient code | 100 live × ~20 KB | 2 MB |
| Queues + job state | BullMQ with trimming | < 5 MB |
| User memory (prefs, supp, recent) | 20 users | < 1 MB |
| AI response cache | 1,000 × ~3 KB | 3 MB |
| Query-embedding cache | 1,500 × ~2.7 KB (1,024-d float16, base64) | 4 MB |
| Retrieval cache, threads, budgets | — | < 2 MB |
| Uploads in flight | 1 × ≤ 10 MB (peak) | ≤ 10 MB |
| **Total steady state** | | **≈ 38 MB**, peak ≈ 48 MB |

Free plans of managed Redis services are often in the 25–30 MB range (**verify** at T-HUM-001, A-13). Therefore:

### 7.2 Fitting a small plan

| Lever | Saves | Cost |
|---|---|---|
| Analysis cache TTL 7 d → 2 d | ~10 MB | Lower hit rate (SM-13 target ≥ 25% still likely, A-20) |
| Uploads to temp disk/object storage instead of Redis | up to 10 MB peak | One more moving part |
| Disable AI caches until F-18 launches | ~9 MB | None before R2 |
| Paid plan (~100 MB+) within C-BUD-01 | — | Money (owner decision T-HUM-002) |

Decision rule: start on the free plan with the levers applied; move to a paid plan or the queue/cache split when §7.4 alerts fire twice in a week.

### 7.3 Cache-write shedding (because `noeviction` cannot evict)

The Gateway reads `used_memory` / `maxmemory` every 30 s (`INFO memory`, cached in process). When usage passes **80%**, it stops writing **R-1 cache keys** (reads continue); at **90%** it also stops writing explanation and AI caches and raises *RedisMemoryHigh*. Protection, queue and transient-code writes are never shed. This keeps BullMQ from hitting `OOM command not allowed` errors.

### 7.4 Command budget

| Flow | Commands per occurrence | Beta volume/day | Commands/day |
|---|---|---|---|
| Snippet analysis (pipelined reads + cache + quota + rate limit + idem) | ~12 | 600 | 7,200 |
| Page views via BFF (rate limit + prefs) | ~4 | 3,000 | 12,000 |
| Repo/upload scan (BullMQ + progress per batch) | ~150 | 20 | 3,000 |
| BullMQ idle polling / heartbeats | — | — | ~15,000 |
| Better Auth sessions | ~2 | 3,000 | 6,000 |
| **Total** | | | **≈ 45,000/day** |

Some free plans cap daily commands (**verify**). If close to the cap: lengthen BullMQ `drainDelay`, reduce `stalledInterval` checks, and cache JWKS and model set in process (already done).

### 7.5 Alerts ([LOGGING_MONITORING](LOGGING_MONITORING.md))

| Alert | Condition |
|---|---|
| RedisMemoryHigh | `used_memory / maxmemory > 0.8` for 10 min |
| RedisEvictionsOnQueueInstance | `evicted_keys > 0` on an instance with `bull:*` (misconfiguration) |
| RedisKeysWithoutTtl | Nightly audit finds `cs:*` keys with `TTL -1` (other than the denylist) |
| RedisLatencyHigh | p95 command latency > 20 ms for 10 min |
| RedisCommandBudget | Daily commands > 70% of plan limit |

---

## 8. Consistency Rules

| Data | Source of truth | Redis role | Invalidation |
|---|---|---|---|
| Preferences | MongoDB `preferences` | Snapshot | Delete on update |
| Suppressions | MongoDB `suppressions` | Set | `SADD`/`SREM` on change + rebuild on miss |
| Denylist | MongoDB `user.disabled` | Set | Admin action updates both; startup rebuild |
| Recent scans | MongoDB `scans` | List | Push on scan create, remove on delete |
| Dashboard | MongoDB aggregates | 5-min cache | Delete on new scan |
| Job state | BullMQ + `scans.status` | Hash | Worker writes on each phase |

Write order for persisted data: **MongoDB first, then Redis**. If the Redis write fails, the next read rebuilds from MongoDB.

---

## 9. Failure Behaviour

| Failure | Behaviour | User impact |
|---|---|---|
| Redis unreachable | Cache bypassed (compute every time); rate limits **fail closed for guests**, **fail open (logged)** for signed-in users; quotas counted in process memory per replica; uploads and repo scans return `DEPENDENCY_UNAVAILABLE`; SSE unavailable (clients poll, then show error); sessions fall back to MongoDB | Slower; async features off |
| Redis restarted with data loss | Caches cold; in-flight jobs lost → scans stuck `running` are marked `failed` with `JOB_INTERNAL` by a startup reconciler (scans `running` > 30 min with no job) | Some jobs need retry |
| Memory full (`OOM`) | Shedding should prevent; if it happens, writes fail → treated as Redis unreachable for writes; alert | As above |
| Slow Redis | 2 s command timeout; cache treated as miss | Slower |

Error mapping: ioredis connection errors → `DEPENDENCY_UNAVAILABLE` only for operations that *require* Redis ([ERROR_HANDLING §4.1](ERROR_HANDLING.md)).

---

## 10. Security and Privacy

- No secrets, tokens (except hashed `jti` markers) or personal data (emails, names) in keys or values.
- IP addresses are hashed (`sha256(ip + daily salt)`) in rate-limit subjects.
- User code exists only in `cs:code:*` and `cs:upload:*`, both short TTL; never in logs.
- Production Redis is reachable only from the Gateway and Web hosts (provider IP allow-list where available).

---

## 11. Observability

Metrics exported by the Gateway: `redis_command_duration_seconds{cmd}`, `cache_hits_total{cache}`, `cache_misses_total{cache}`, `cache_write_shed_total{level}`, `redis_memory_used_ratio`, `bullmq_queue_depth{queue,state}`, `rate_limited_total{route}`. Every Redis command is a child span only when it takes longer than 10 ms (to limit trace volume).

---

## 12. Testing

| Test | How |
|---|---|
| Key builders and TTL enforcement | Unit tests; lint rule test |
| Lua rate limiter | Integration test (Testcontainers `redis:8`) with fake clock; boundary cases at limit and window edges |
| Idempotency states | Integration tests for the four outcomes in §5.2 |
| Shedding | Integration test with a small `maxmemory` |
| Failure modes | Resilience test: stop Redis during load (T-QA-004); verify §9 behaviour |
| Provider compatibility | Run the BullMQ test suite subset against the chosen provider once (T-INF-005) |
