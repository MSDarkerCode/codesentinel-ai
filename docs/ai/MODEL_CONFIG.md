# Model Configuration: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-05 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Source of truth | `packages/ai-config/models.yaml` (versioned; loaded and validated at Gateway boot) |
| Related | [LLM_SPECIFICATION](LLM_SPECIFICATION.md) · [AI_COST_OPTIMIZATION](AI_COST_OPTIMIZATION.md) · [PROMPT_LIBRARY](PROMPT_LIBRARY.md) |

All values marked † are starting points to be tuned by the evaluation suites ([EVALUATION](EVALUATION.md)).

---

## 1. Sampling and Reasoning Controls

| Control | Policy |
|---|---|
| **Effort** (`output_config.effort`) | Primary knob for quality vs. latency vs. cost. Set explicitly on every request (never rely on defaults). |
| **Thinking** | Adaptive (default). For short deterministic tasks (classification, number-checked summaries) Haiku 5.5 may run with `thinking: {"type": "disabled"}` (allowed at `high` effort or below). |
| **Temperature / top_p / top_k** | **Not set.** Consistency comes from structured outputs, low effort and strict prompts. Re-check sampling-parameter support per model before ever adding them. |
| **Structured output** | Required for every user-visible generation; free text only inside schema string fields. |
| **max_tokens** | Hard limit on thinking + output. Always set per task (§3) with room for thinking. |
| **Stop sequences** | Not used (structured output ends responses). |
| **Streaming** | On for interactive tasks; off for batch/offline. |

---

## 2. Price Table (for cost accounting)

Used by the LLM client to compute `costUsd` per call. Values are USD per million tokens as listed on 2026-12-16; update on price changes.

```yaml
prices:
  claude-haiku-5-5:               # prompts ≤ 100k tokens (we cap at 32k)
    input: 0.10
    output: 0.50
    cache_write_5m: 0.125
    cache_write_1h: 0.20
    cache_read: 0.01
  claude-sonnet-5-5:
    input: 2.00
    output: 10.00
    cache_write_5m: 2.50
    cache_write_1h: 4.00
    cache_read: 0.10
  batch_discount: 0.5             # Batch API, offline only
embeddings:                       # Atlas Embedding & Reranking API (Voyage)
  voyage-4:      { per_mtok: 0.06 }
  voyage-code-4: { per_mtok: 0.12 }
  rerank-3-lite: { per_mtok: 0.02 }
  free_tokens_per_model: 200000000   # one-time allowance; does not refresh
```

---

## 3. Per-Task Configuration

| Task ID | Feature | Model | Effort | Thinking | max_tokens | Prompt cap (tokens) | Stream | Timeout (total) | Retries | Prompt |
|---|---|---|---|---|---|---|---|---|---|---|
| `explain` | AF-1 | Haiku 5.5 | low | adaptive | 1,500 | 8,000 | ✅ | 20 s | 1 | P-EXPLAIN v1 |
| `fix.attempt` | AF-2 | Haiku 5.5 | medium | adaptive | 4,000 | 16,000 | ✅ (progress) | 30 s / turn | 1 | P-FIX v1 |
| `fix.escalate` | AF-2 | Sonnet 5.5 | medium | adaptive | 6,000 | 16,000 | ✅ | 45 s / turn | 0 | P-FIX v1 |
| `summary` | AF-3 | Haiku 5.5 | low | disabled | 1,200 | 6,000 | ✅ | 15 s | 1 | P-SUMMARY v1 |
| `triage` | AF-4 | Haiku 5.5 | medium | adaptive | 4,000 / turn | 24,000 | ❌ (job) | 120 s total | 2 | P-TRIAGE v1 |
| `chat.route` | AF-5 | Haiku 5.5 | low | disabled | 200 | 3,000 | ❌ | 5 s | 1 | P-CHAT-ROUTER v1 |
| `chat.answer` | AF-5 | Haiku 5.5 | low | adaptive | 1,500 | 16,000 | ✅ | 30 s | 1 | P-CHAT v1 |
| `lesson` | AF-6 | Sonnet 5.5 (Batch) | high | adaptive | 3,000 | 8,000 | ❌ | batch | — | P-LESSON v1 |
| `guard.injection` | Guardrail | Haiku 5.5 | low | disabled | 150 | 6,000 | ❌ | 4 s | 0 | P-GUARD-INJECTION v1 |
| `judge.*` | Evaluation | Sonnet 5.5 (Batch) | medium | adaptive | 1,500 | 12,000 | ❌ | batch | — | P-JUDGE-* v1 |

Thinking counts toward `max_tokens`. If a response stops with `max_tokens`, it is treated as a failed generation (retry once with +50% `max_tokens`, then fall back).

---

## 4. Context Budgets

Context is packed in this order, and each section is truncated to its budget. Order: stable content first (cacheable prefix), volatile content last.

### 4.1 `explain` (cap 8,000 tokens)

| Section | Budget | Cached? | Content |
|---|---|---|---|
| System prompt (P-SYS-BASE + P-EXPLAIN system) | ~1,100 | ✅ 5 min | Role, rules, output schema description |
| Few-shot examples | ~600 | ✅ (same breakpoint) | 2 short examples |
| KB passages | ≤ 2,500 | ❌ | Top 5 reranked chunks with IDs |
| Finding JSON | ≤ 400 | ❌ | Rule, CWE, severity, lines, model scores |
| Unit code (fenced, numbered) | ≤ 2,500 | ❌ | Unit only; longer units cropped around the finding ±40 lines |
| User context | ≤ 150 | ❌ | Skill level hint, preferred language |
| Instruction | ~100 | ❌ | The question |

### 4.2 `fix.*` (cap 16,000 tokens per turn)

| Section | Budget |
|---|---|
| System + tool definitions | ~2,000 (cached) |
| Finding + unit code | ≤ 3,500 |
| Retrieved fix examples | ≤ 2,500 |
| Agent history (tool calls/results) | ≤ 6,000 (older turns summarized) |
| Reserve | 2,000 |

### 4.3 `chat.answer` (cap 16,000 tokens)

| Section | Budget |
|---|---|
| System + tools | ~1,800 (cached) |
| Scan summary card | ≤ 600 |
| Thread history (last 8 turns) | ≤ 5,000 (older turns compacted into a ≤ 400-token summary) |
| Tool results this turn | ≤ 6,000 |
| User message | ≤ 1,000 (input limit 4,000 characters) |

---

## 5. Prompt Caching Configuration

| Prompt | Breakpoints | TTL | Expected hit rate † |
|---|---|---|---|
| P-EXPLAIN | 1 (end of system + examples) | 5 min (1 h when traffic > 10 req/h) | 60–80% during active sessions |
| P-FIX | 2 (tools+system; retrieved examples) | 5 min | High within one agent run |
| P-CHAT | 2 (system+tools; scan card) | 5 min | High within a thread |
| P-TRIAGE | 1 | 5 min | High within a job |

Rules: cached prefixes must be **byte-identical** (no timestamps, user names or request IDs in system prompts); prefixes below 512 tokens are not cached by the API, so small prompts get no benefit; effort is held constant within a conversation so caches are not invalidated.

---

## 6. Embedding and Reranking Configuration

| Setting | Knowledge base | Code units (similar-code search) |
|---|---|---|
| Model (proposed; bake-off OQ-27) | `voyage-4` (documents) / `voyage-4-lite` or local `voyage-4-nano` (queries) | `voyage-code-4` |
| Dimensions | 1024 | 512 (Matryoshka) |
| `input_type` | `document` at ingest, `query` at search | `document` for stored units, `query` for the probe unit |
| Output dtype | float (stored as BSON float32 vector) | float |
| Normalization | Provided normalized (dot product = cosine) | Same |
| Batch size | 64 inputs per call | 64 |
| Truncation | Chunks ≤ 800 tokens (CHUNKING_STRATEGY) | Units ≤ 2,000 tokens |
| Reranker | `rerank-3-lite`, top 20 → 5 | Not used |
| Timeouts | Embed 5 s; rerank 5 s | Embed 5 s |

---

## 7. Agent Limits

| Limit | Fix Agent | Triage Agent | Chat Agent |
|---|---|---|---|
| Max model turns | 6 (Haiku) + 2 (Sonnet escalation) | 8 | 4 per user message |
| Max tool calls per run | 12 | 25 | 6 per message |
| Max wall time | 45 s | 120 s | 30 s per message |
| Max cost per run † | USD 0.05 | USD 0.03 | USD 0.01 per message |
| Max verification attempts | 3 | — | — |
| Parallel tool calls | Allowed for read-only lookups | Allowed | Allowed |

Exceeding any limit stops the run gracefully with the best verified result so far, or "no verified fix found".

---

## 8. Example `models.yaml`

```yaml
version: 2027.01.0
defaults:
  provider: anthropic
  stream: true
  set_temperature: false
tasks:
  explain:
    model: claude-haiku-5-5
    effort: low
    thinking: adaptive
    max_tokens: 1500
    prompt_cap: 8000
    timeout_ms: 20000
    retries: 1
    prompt: explain@1.0.0
    cache: { breakpoints: [system_end], ttl: 5m }
    fallback: [deterministic_explain]
  fix.attempt:
    model: claude-haiku-5-5
    effort: medium
    max_tokens: 4000
    prompt_cap: 16000
    prompt: fix@1.0.0
    escalate_to: fix.escalate
  fix.escalate:
    model: claude-sonnet-5-5
    effort: medium
    max_tokens: 6000
    prompt: fix@1.0.0
  summary:
    model: claude-haiku-5-5
    effort: low
    thinking: disabled
    max_tokens: 1200
    prompt: summary@1.0.0
    fallback: [template_summary]
budgets:
  per_user_daily_usd: 0.10
  global_monthly_usd: 8.00
  alert_at: [0.5, 0.8, 0.95]
```
