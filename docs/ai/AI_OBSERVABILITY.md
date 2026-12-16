# AI Observability: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-20 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [LOGGING_MONITORING](../architecture/LOGGING_MONITORING.md) · [AI_COST_OPTIMIZATION](AI_COST_OPTIMIZATION.md) · [MEMORY_DESIGN §7](MEMORY_DESIGN.md) · [EVALUATION §7](EVALUATION.md) |

---

## 1. Goals

| Goal | Signals |
|---|---|
| Know what each AI request cost and why | Tokens by type, cost, model, prompt version, cache hits |
| Find slow steps | Spans for retrieval, rerank, model calls (TTFT and total), tools, verification |
| Detect quality drift | Guardrail rejections, repairs, abstentions, fallbacks, 👍/👎, verified-fix rate |
| Stay within budget | Burn vs. cap, per-feature spend |
| Protect privacy | Prove that no prompt/completion content is logged (NFR-AI-08) |

This extends the platform's OpenTelemetry + Prometheus + JSON-log stack ([ADR-0023](../architecture/ADR/0023-observability-stack.md)).

---

## 2. Content Logging Policy

| Data | Logged? |
|---|---|
| Prompt text, completion text, tool results, code | **Never** in logs, traces or metrics |
| Prompt/template version, model, provider, effort, max_tokens | ✅ |
| Token counts (input, output, cache read, cache write) | ✅ |
| Cost (USD, computed) | ✅ |
| Retrieved chunk IDs and scores | ✅ (IDs are public KB IDs) |
| Finding IDs, scan IDs | Traces/`ai_interactions` only (not metric labels) |
| Guardrail check names and outcomes | ✅ |
| User identity | Hashed user ID only |

A unit test sends a request containing code, a secret and a chat message through the full pipeline with a capturing exporter, then asserts that none of that content appears in logs or spans.

---

## 3. Tracing

### 3.1 Span structure (example: Fix Agent run)

```
assist.request                      (feature=fix, prompt=fix@1.0.0)
├─ assist.preflight                 (consent, budget, scope)
├─ assist.guard.secrets
├─ assist.guard.injection           (llm call, model=claude-haiku-5-5)
├─ assist.agent.run                 (agent=fix, max_turns=6)
│  ├─ gen_ai.chat  turn=1           (model, tokens, ttft_ms, stop_reason=tool_use)
│  ├─ assist.tool.get_finding
│  ├─ assist.tool.get_unit_code
│  ├─ gen_ai.chat  turn=2
│  ├─ assist.tool.get_fix_examples
│  │  └─ assist.retrieval           (embed, vector, lexical, fuse, rerank)
│  ├─ gen_ai.chat  turn=3
│  ├─ assist.tool.verify_patch      → http ml /v1/verify-patch (passed=false)
│  ├─ gen_ai.chat  turn=4
│  ├─ assist.tool.verify_patch      (passed=true)
│  └─ assist.tool.submit_fix
├─ assist.accept                    (checks=…)
└─ assist.persist                   (ai_interactions, cache)
```

### 3.2 Attributes

Model-call spans follow the OpenTelemetry **GenAI semantic conventions** (`gen_ai.*`) where they exist, plus project attributes:

| Attribute | Example |
|---|---|
| `gen_ai.provider.name` / `gen_ai.request.model` / `gen_ai.response.model` | `anthropic` / `claude-haiku-5-5` |
| `gen_ai.usage.input_tokens` / `gen_ai.usage.output_tokens` | 3,512 / 688 |
| `cs.ai.cache_read_tokens` / `cs.ai.cache_write_tokens` | 1,180 / 0 |
| `cs.ai.cost_usd` | 0.00059 |
| `cs.ai.ttft_ms` | 640 |
| `cs.ai.effort` / `cs.ai.thinking` | `low` / `adaptive` |
| `cs.ai.prompt` | `explain@1.0.0` |
| `cs.ai.feature` / `cs.ai.agent` / `cs.ai.turn` | `fix` / `fix` / 3 |
| `cs.ai.stop_reason` | `tool_use` |
| `cs.ai.kb_version` / `cs.ai.retrieval.k` / `cs.ai.retrieval.fallback` | `kb-2027.01.1` / 5 / `none` |
| `cs.ai.guardrail.outcome` | `pass` / `repair:O-3` / `reject:O-5` |
| `cs.ai.outcome` | `ok` / `fallback` / `no_verified_fix` |

Semantic-convention attribute names are checked against the pinned `@opentelemetry/semantic-conventions` version (1.45.x) at implementation time, because the GenAI conventions are still evolving.

---

## 4. Metrics

| Metric | Type | Labels |
|---|---|---|
| `ai_requests_total` | counter | feature, outcome |
| `ai_request_duration_seconds` | histogram | feature |
| `ai_ttft_seconds` | histogram | feature, model |
| `ai_llm_calls_total` | counter | task, model, provider, status (ok/429/5xx/timeout) |
| `ai_tokens_total` | counter | task, model, type (input/output/cache_read/cache_write) |
| `ai_cost_usd_total` | counter | feature, model |
| `ai_budget_remaining_usd` | gauge | scope (global) |
| `ai_cache_hits_total` | counter | cache (response/prompt), feature |
| `ai_fallbacks_total` | counter | feature, reason (F1–F11) |
| `ai_guardrail_events_total` | counter | check (O-1…O-12, injection, secret, policy), action |
| `ai_agent_turns` | histogram | agent |
| `ai_agent_tool_calls_total` | counter | agent, tool, outcome |
| `ai_fix_verifications_total` | counter | result (passed/failed), attempt, model |
| `ai_fix_outcomes_total` | counter | outcome (verified/no_verified_fix/limit/error) |
| `ai_retrieval_duration_seconds` | histogram | stage (embed/vector/lexical/rerank) |
| `ai_retrieval_empty_total` | counter | feature |
| `ai_feedback_total` | counter | feature, rating |
| `ai_breaker_state` | gauge | dependency (anthropic/voyage-embed/voyage-rerank) |

No high-cardinality labels (no user, scan or finding IDs).

---

## 5. Dashboards

| Dashboard | Panels |
|---|---|
| **AI overview** | Requests by feature, outcomes, p50/p95 latency and TTFT, fallback rate, breaker states |
| **AI cost** | Spend today / month vs. cap, cost by feature and model, cost per verified fix, cache hit rates, token mix (cached vs. uncached), escalation rate |
| **Fix agent** | Verified rate, attempts distribution, escalation rate, no-fix reasons, turn and tool-call histograms |
| **Retrieval** | Stage latencies, empty-result rate, fallback (nano / lexical-only) rate, reranker usage |
| **Quality & safety** | 👍/👎 by feature and prompt version, repairs and rejections by check, injection positives, policy refusals, reports |
| **Admin view (in-app)** | Subset for FR-AI-12: usage, cost, latency, fallback rate, guardrail events |

---

## 6. Alerts

| Alert | Condition | Action |
|---|---|---|
| `AIBudget50/80/95` | Monthly spend crosses 50% / 80% / 95% of cap | Notify; at 100% auto-switch to deterministic mode |
| `AIProviderDown` | `ai_breaker_state{anthropic}` open > 5 min | Check provider status; fallbacks active |
| `AIErrorRate` | LLM call failures > 10% over 15 min | Investigate rate limits / provider issues |
| `AILatency` | Explain p95 TTFT > 2 s for 30 min (NFR-AI-01) | Check effort, prompt size, provider latency |
| `AIQualityDrop` | 👍 rate down ≥ 5 points week-over-week (min 50 ratings) | Compare prompt/model versions; consider rollback |
| `AIGuardrailSpike` | Rejections ×3 vs. 7-day baseline | Inspect check type; possible model/prompt drift or attack |
| `AIFixVerifyDrop` | Verified rate < 50% over 50 runs | Review escalations, KB examples |
| `AIUnsafeReport` | Any report with reason `unsafe` | Admin review within 72 h |
| `AIEmbedAllowance` | Voyage free allowance used > 80% | Switch queries to local nano / plan paid usage |

---

## 7. `ai_interactions` Analytics

The episodic log ([MEMORY_DESIGN §7](MEMORY_DESIGN.md)) supports weekly reports:

- Cost and tokens per feature, per prompt version, per model.
- Outcome mix and fallback reasons.
- Verification attempts distribution and escalation impact on cost.
- Correlation of 👍/👎 with retrieval fallback, effort level and prompt version.

Aggregations run as scheduled maintenance jobs; results feed the cost and quality dashboards.

---

## 8. Provider-Side Telemetry

- Anthropic Console usage and cost reports are reconciled monthly with `ai_cost_usd_total` (difference > 5% → investigate price table or token accounting).
- Atlas Embedding API usage (Voyage tokens) is reconciled against `ai_tokens_total{type="embed"}` and the free-allowance tracker.
