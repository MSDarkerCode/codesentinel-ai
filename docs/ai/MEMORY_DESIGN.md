# Memory Design: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-14 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [DATABASE_SCHEMA](../architecture/DATABASE_SCHEMA.md) · [AGENT_DESIGN](AGENT_DESIGN.md) · [GUARDRAILS](GUARDRAILS.md) · [ADR-0005](../architecture/ADR/0005-mongodb-redis-persistence.md) · [ADR-0014](../architecture/ADR/0014-source-code-retention.md) |

---

## 1. Memory Types

CodeSentinel already has user memory (Phase 2: history, preferences, feedback, weaknesses). Phase 3 adds memory for the AI layer and decides what of the existing memory the LLM may see.

| Type | What | Store | Lifetime | Seen by the LLM? |
|---|---|---|---|---|
| **M1 Working memory** | Messages, tool calls and results inside one agent run | Process memory (Redis for triage jobs) | One run (triage: ≤ 1 h) | ✅ (it *is* the context) |
| **M2 Conversation memory** | Chat thread turns + rolling summary | Redis `cs:ai:thread:{id}` | 24 h idle | ✅ (last 8 turns + summary) |
| **M3 User profile memory** | Preferences (depth, language), top weakness categories, accepted-fix count | MongoDB `preferences`, `weaknesses` (existing) | Until deleted | ✅ as a **coarse, PII-free** `<user_profile>` |
| **M4 Feedback memory** | Finding verdicts (FR-MEM) and AI output ratings (FR-AI-09) | MongoDB `feedback`, `ai_feedback` | Until deleted | Indirectly (suppressed findings are not explained) |
| **M5 Semantic memory** | Knowledge base | MongoDB `knowledge_chunks` | Versioned | ✅ via retrieval |
| **M6 Response cache** | Prior LLM outputs keyed by inputs | Redis `cs:ai:resp:{hash}` | 7 d | ❌ (served directly) |
| **M7 Episodic log** | AI interaction metadata (no content) | MongoDB `ai_interactions` | 180 d | ❌ |

---

## 2. Principles

| # | Principle |
|---|---|
| MD-1 | **Least memory in prompts.** Only what improves the answer for this task goes into context. |
| MD-2 | **No identity in prompts.** Names, emails, IPs and user IDs never enter a prompt; a random per-run ID is used for correlation. |
| MD-3 | **Code memory follows code retention.** AI memory never keeps code longer than the scan's code policy allows ([ADR-0014](../architecture/ADR/0014-source-code-retention.md)). |
| MD-4 | **Deletion cascades.** Deleting a scan or account deletes threads, caches, interactions and feedback tied to it. |
| MD-5 | **Memory is data, not instructions.** Stored text (e.g. previous chat turns) is re-inserted inside tagged blocks and treated as untrusted where it came from users. |
| MD-6 | **Users can see and clear it.** Settings show AI memory (threads, ratings) with "Clear" actions. |

---

## 3. M2 Conversation Memory (chat threads)

### 3.1 Data model (Redis)

```text
cs:ai:thread:{threadId}           HASH  { userId, scanId, createdAt, lastActiveAt, turns, summary, promptVersion }
cs:ai:thread:{threadId}:msgs      LIST  JSON {role, content, citations[], toolCalls[] (names + ids only), at}
cs:ai:threads:{userId}            ZSET  threadId → lastActiveAt (max 20 threads; oldest evicted)
TTL: 24 h after last activity (refreshed on each message)
```

- Threads are bound to **one scan**; a new scan means a new thread.
- Tool results are **not** stored in the thread (only tool names and IDs), so code returned by tools is not kept in memory beyond the run.

### 3.2 Context assembly per message

```
[system: P-CHAT (cached)] [scan summary card (cached per thread)]
[<conversation_summary> ≤ 400 tokens]          ← compacted older turns
[last 8 turns as user/assistant messages]      ← user text inside <user_question> tags
[current <user_question>]
```

### 3.3 Compaction

When `turns > 8`: the oldest turns beyond 8 are summarized into `summary` by a Haiku 5.5 call (low effort, ≤ 400 tokens, prompt asks to keep finding IDs, decisions and open questions, and to drop pleasantries). The summary is plain text inside `<conversation_summary>` and is treated as untrusted (it derives from user messages).

### 3.4 Limits

| Limit | Value |
|---|---|
| Messages per thread | 40 (then "start a new thread") |
| User message length | 4,000 characters |
| Threads per user | 20 active |
| Thread lifetime | 24 h idle |

---

## 4. M3 User Profile Memory

The LLM sees a minimal, derived profile:

```xml
<user_profile depth="beginner" preferred_language="c"
              recurring_categories="memory-safety,unchecked-return" accepted_fixes="3"/>
```

| Field | Source | Purpose |
|---|---|---|
| `depth` | Preference (`explanationDepth`: beginner / intermediate / expert); default from usage (first 10 explanations shown at "intermediate") | Reading level |
| `preferred_language` | Preference / scan language | Examples in the right language |
| `recurring_categories` | `weaknesses` top 3 (30 d) | Explanations can mention "this is a pattern you've seen before" (FR-MEM-03 tie-in) |
| `accepted_fixes` | Count from `ai_interactions` | Slightly terser fix explanations for experienced users |

New preference fields added to `preferences` (DATABASE_SCHEMA §6.1): `explanationDepth`, `aiConsent: { anthropic: {granted, at}, voyage: {granted, at}, google?: {...} }`, `assistEnabled: boolean`.

---

## 5. M4 Feedback Memory

### 5.1 `ai_feedback` (MongoDB)

```ts
{ _id, userId, interactionId: ObjectId, feature: "explain" | "fix" | "summary" | "triage" | "chat",
  rating: "helpful" | "not_helpful", reason?: "wrong" | "unclear" | "too_long" | "not_relevant" | "unsafe" | "other",
  note?: string /* ≤ 500 chars, no code */, promptVersion: string, model: string, createdAt: Date }
```

Use:
- Online quality metrics (SM-29) and regression alerts ([AI_OBSERVABILITY §6](AI_OBSERVABILITY.md)).
- Responses rated `not_helpful` or `unsafe` are **evicted from the response cache** for that key.
- Aggregated (never raw content) to choose new evaluation cases.

---

## 6. M6 Response Cache

| Feature | Key | Shared across users? | TTL |
|---|---|---|---|
| Explain | `sha256(promptVersion, model, findingFingerprint, unitHash, kbVersion, depth)` | **Yes**, only if the same unit code produced it (unitHash), so no one sees another user's code, only an explanation of identical code they submitted themselves | 7 d |
| Summary | `scanId + promptVersion` | No | Life of scan |
| Fix | Not cached across users; per user `(issueId, unitHash, promptVersion)` | No | 24 h |
| Chat | Not cached | — | — |
| Lessons | Stored content (not a cache) | Yes (no user code) | Versioned |

Cache entries are deleted when the scan is deleted (per-scan index `cs:ai:resp:byScan:{scanId}` → keys).

---

## 7. M7 Episodic Log: `ai_interactions`

```ts
{ _id, userHash: string, scanId?: ObjectId, issueId?: ObjectId, feature: string,
  promptVersion: string, model: string, escalatedTo?: string, provider: "anthropic" | "google",
  kbVersion?: string, retrieval?: { k: number, topIds: string[], fallback?: "lexical" | "none" },
  tokens: { input: number, output: number, cacheRead: number, cacheWrite: number },
  costUsd: number, latencyMs: number, ttftMs?: number, turns?: number, toolCalls?: number,
  outcome: "ok" | "fallback" | "rejected" | "no_verified_fix" | "limit" | "error" | "cancelled",
  guardrailEvents: string[], verification?: { attempts: number, passed: boolean },
  createdAt: Date }
```

- **No prompt or completion content** (NFR-AI-08). Final user-visible outputs live with their feature data (e.g. `scans.aiSummary`) under the scan's retention.
- TTL 180 days; deleted with the account.

---

## 8. What the AI Never Remembers

- Raw code beyond the scan's code-retention policy.
- Tool results containing code (kept only for the run).
- Secrets (masked before any prompt; masked values are not stored).
- Anything from other users.
- Content of chat threads after 24 h idle.

---

## 9. Deletion Cascades

| Trigger | Deletes |
|---|---|
| Delete scan | Threads for the scan, response-cache keys for the scan, `ai_interactions` and `ai_feedback` for the scan, stored AI summaries/plans, user `code_units` for the scan |
| Delete account | All of the above for the user + consent records |
| Revoke consent for a provider | Stops future calls immediately; open threads end; caches remain (they contain only outputs, not code) unless the user also clears AI memory |
| "Clear AI memory" (settings) | Threads, response-cache entries scoped to the user, `ai_feedback`; interaction logs anonymized (userHash removed) |
