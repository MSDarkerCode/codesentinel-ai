# Cache Strategy: Policies and Invalidation

| Field | Value |
|---|---|
| Document ID | DATA-03 |
| Version | 1.0 (Draft) |
| Owner | DA-BE (Gateway caches) · DA-FE (client caches) · DA-AI (AI caches) |
| Date | 2026-12-16 |
| Related | [REDIS_DESIGN](../architecture/REDIS_DESIGN.md) (keys, TTLs, memory) · [STATE_MANAGEMENT §2](../frontend/STATE_MANAGEMENT.md) · [AI_COST_OPTIMIZATION](../ai/AI_COST_OPTIMIZATION.md) · [MODEL_VERSIONING §6](../ml/MODEL_VERSIONING.md) · FR-ANL-11 · SM-13 |

---

## 1. Cache Layers

| Layer | What is cached | Technology | Owner |
|---|---|---|---|
| L1 Browser HTTP | Static assets only; **API responses never** (`Cache-Control: no-store`) | Browser / CDN | DA-INFRA |
| L2 Client data | Server data for the session (scans, issues, prefs, config) | TanStack Query (memory) | DA-FE |
| L3 Web server | Static pages (landing, docs); `/config` revalidated every 60 s; **no user data** | Next.js | DA-FE |
| L4 Gateway in-process | JWKS keys, model set, feature flags, compiled schemas | LRU in memory per process | DA-BE |
| L5 Gateway shared | Analysis results, explanations, dashboard, memory snapshots, AI responses, embeddings, retrieval | Redis | DA-BE / DA-AI |
| L6 ML | None (stateless; models loaded once) | — | DA-ML |

---

## 2. Cache Policies

| Cache | Key (see REDIS_DESIGN §4) | Pattern | TTL † | Shared across users? | Invalidation |
|---|---|---|---|---|---|
| Analysis result | `cs:cache:an:{hash}:{lang}:{modelSet}` | Cache-aside | 7 d | **Yes**, only for byte-identical normalized code (the user submitted the same code) | Version in key (model set); TTL |
| ML explanation | `cs:cache:ex:{unitHash}:{model}:{ver}` | Cache-aside | 7 d | Same rule (same unit code) | Version in key; TTL |
| Model set | `cs:ml:modelset` + in-process | Refresh-ahead | 60 s | n/a | TTL |
| Dashboard summary | `cs:dash:{uid}:{range}` | Cache-aside | 5 min | No | Delete on new scan, scan delete, feedback |
| Preferences snapshot | `cs:mem:{uid}:prefs` | Read-through, write-invalidate | 1 d | No | Delete on update |
| Suppression set | `cs:mem:{uid}:supp` | Read-through, write-through | 1 d | No | `SADD`/`SREM` on feedback |
| Recent scans | `cs:mem:{uid}:recent` | Write-through | 30 d | No | Push on create; remove on delete |
| AI response | `cs:ai:resp:{hash}` | Cache-aside | 7 d (explain) / 24 h (fix) | Explain: only for identical unit code; others per user ([MEMORY_DESIGN §6](../ai/MEMORY_DESIGN.md)) | Prompt/model/KB versions in key; evicted on "not helpful"/"unsafe" rating; scan delete |
| Query embedding | `cs:emb:{model}:{dims}:{sha}` | Cache-aside | 1 d | Yes (text only, no user code) | Model in key |
| Retrieval result | `cs:ret:{kbVersion}:{hash}` | Cache-aside | 1 d | Yes (KB only) | KB version in key |
| JWKS | In-process | Refresh on unknown `kid` | 10 min | n/a | Key rotation ⇒ refetch |
| Client queries | TanStack keys ([STATE_MANAGEMENT §2.2](../frontend/STATE_MANAGEMENT.md)) | Stale-while-revalidate | `staleTime` 30 s – ∞ | No (per tab) | Mutations invalidate narrow keys |

**Personalization is never cached.** The analysis cache stores the ML result *before* policy, minimum severity and suppressions; `personalize()` runs on every read (BR-1.7). This is what makes one entry safe to reuse.

---

## 3. Invalidation Matrix

| Event | Server-side (Redis) | Client-side (TanStack) |
|---|---|---|
| New scan completes | `DEL cs:dash:{uid}:*`; push `recent` | Invalidate `["scans"]`, `["dashboard"]`, `["trends"]` |
| Scan deleted | `DEL cs:code:{scanId}`, `cs:dash:{uid}:*`, AI entries via `cs:ai:resp:byScan:{scanId}`; `LREM recent` | Remove from lists; invalidate lists |
| Feedback set/cleared | Suppression set update; `DEL cs:dash:{uid}:*` | Optimistic issue update; invalidate `["weaknesses"]` |
| Preferences changed | `DEL cs:mem:{uid}:prefs` | Invalidate `["prefs"]`, `["me"]` |
| Policy re-evaluated | — (analysis cache is policy-free) | Replace `["scan", id]` |
| Model set deployed | None needed (new keys) | `/config` and model metadata refresh on next fetch |
| KB version switched | None needed (new keys) | — |
| AI answer rated not helpful/unsafe | `DEL cs:ai:resp:{hash}` | — |
| Account deleted | All `cs:*:{uid}*` keys (purge job) | Sign-out clears all |
| User disabled | `SADD cs:auth:deny` | Next request fails ⇒ sign-out |

Rule: **version keys instead of mass deletes.** Anything derived from a versioned artefact (model set, KB, prompt, embedding model) carries that version in its key, so deploys never need `SCAN`+`DEL` sweeps.

---

## 4. Consistency and Stampede Control

| Concern | Approach |
|---|---|
| Staleness | Only immutable or versioned data is cached for days; user-mutable data (prefs, dashboard) uses short TTL + explicit invalidation |
| Write order | MongoDB first, then Redis; on Redis failure the next read rebuilds |
| Stampede on analysis | **In-process single-flight**: concurrent identical cache misses in one Gateway process share one ML call (`Map<key, Promise>`); across processes a short lock `SET cs:lock:an:{hash} 1 NX PX 15000` makes later requests wait ≤ 2 s for the first result before calling ML themselves |
| Stampede on dashboard | Single-flight per `(uid, range)` |
| Negative caching | Not used for analysis (errors are never cached); `UNSUPPORTED_LANGUAGE` results are not cached |
| Degraded results | **Never cached** (rule-only fallback) so the full result is computed once ML returns |
| Guests | May **read** the analysis cache; their results are written to it too (only the ML result, no persistence) |

---

## 5. Memory Pressure

Redis runs `noeviction` (BullMQ). Cache writes are shed at 80% / 90% memory ([REDIS_DESIGN §7.3](../architecture/REDIS_DESIGN.md)); reads continue. Budget levers (shorter TTLs, AI caches off before R2) are in REDIS_DESIGN §7.2.

---

## 6. Targets and Metrics

| Metric | Target | Source |
|---|---|---|
| Analysis cache hit rate | ≥ 25% (SM-13, A-20) | `cache_hits_total{cache="analysis"}` / (hits + misses) |
| Cached analysis latency | ≤ 150 ms p95 at the Gateway (NFR-PERF-02) | HTTP metrics with `cached=true` |
| AI response cache hit rate | Tracked; target in [AI_COST_OPTIMIZATION](../ai/AI_COST_OPTIMIZATION.md) | `cache_hits_total{cache="ai_resp"}` |
| Cache write shed events | 0 in normal operation | `cache_write_shed_total` |

---

## 7. Tests

| Test | Command |
|---|---|
| Whitespace-only change hits the cache; model-set change misses (AC-F02-2) | `pnpm --filter gateway test:int -- analysis-cache` |
| Personalization applied on cached reads (policy, suppression) | same |
| Degraded results not cached | same |
| Single-flight: 10 concurrent identical requests ⇒ 1 ML call | `pnpm --filter gateway test:int -- single-flight` |
| Invalidation matrix rows (dashboard, prefs, scan delete) | `pnpm --filter gateway test:int -- invalidation` |
