# AI Cost Optimization: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-18 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Prices as of | 2026-12-16 ([MODEL_CONFIG §2](MODEL_CONFIG.md)) |
| Related | [MODEL_CONFIG](MODEL_CONFIG.md) · [AI_OBSERVABILITY](AI_OBSERVABILITY.md) · [requirements/CONSTRAINTS](../requirements/CONSTRAINTS.md) C-BUD-01 · NFR-AI-03 |

---

## 1. Budget

| Item | Value |
|---|---|
| Project ceiling (all services) | **₹0 / month**: free tiers only, no card saved on any provider (OQ-01, [D-010](../delivery/DECISIONS.md)) |
| **AI spend cap** | **USD 0 / month** ([D-010](../delivery/DECISIONS.md)): LLM features stay off (`assist=off`); the deterministic fallbacks are the product |
| Per-user daily cap | USD 0 while the global cap is 0 (FR-AI-10) |
| Anthropic Console spend limit | Not applicable: no Anthropic account or key (T-HUM-013 skipped, D-010) |
| Embeddings / reranking | Expected **USD 0** within the one-time free allowances (200M tokens per model; they do not refresh) (A-27) |

---

## 2. Cost Model per Request

Token figures are planning estimates (newer tokenizer); costs use list prices for Claude Haiku 5.5 (≤ 100k-token prompts: $0.10 input, $0.50 output, $0.01 cache read per MTok) and Claude Sonnet 5.5 ($2 / $10 / $0.10).

| Task | Uncached input | Cached input | Output (incl. thinking) | Model | Cost per call |
|---|---|---|---|---|---|
| Explain (AF-1) | 2,300 | 1,200 | 700 | Haiku | 2,300×0.10 + 1,200×0.01 + 700×0.50 = **$0.00059** |
| Fix attempt turn (AF-2) | 4,000 | 2,000 | 1,200 | Haiku | **$0.00102** per turn |
| Fix escalation turn | 4,000 | 2,000 | 1,500 | Sonnet | 4,000×2 + 2,000×0.10 + 1,500×10 = **$0.0232** per turn |
| Summary (AF-3) | 3,000 | 0 | 500 | Haiku | **$0.00055** |
| Triage turn (AF-4) | 8,000 | 0 | 1,000 | Haiku | **$0.0013** per turn |
| Chat answer (AF-5) | 2,000 | 3,000 | 400 | Haiku | **$0.00043** |
| Injection classifier | 1,500 | 600 | 60 | Haiku | **$0.00018** |

(All "×" figures are per million tokens; e.g. 2,300 × $0.10 / 1,000,000.)

### 2.1 Per-feature expected cost

| Feature | Assumption | Expected cost per use |
|---|---|---|
| Explain | 1 call + classifier on code; 50% cache hit on full responses † | ≈ **$0.0004** |
| Fix | 1.8 Haiku turns avg + 20% escalate × 2 Sonnet turns + 2 classifier calls | 1.8×0.00102 + 0.2×2×0.0232 + 0.00036 ≈ **$0.011** |
| Summary | 1 call; cached per scan | ≈ **$0.0006** |
| Triage | 5 turns | ≈ **$0.0065** |
| Chat message | 1 route + 1 answer | ≈ **$0.0005** |

### 2.2 Monthly projection (beta: 20 active users)

| Feature | Uses / user / month † | Uses | Cost |
|---|---|---|---|
| Explain | 40 | 800 | $0.32 |
| Fix | 10 | 200 | $2.20 |
| Summary | 20 | 400 | $0.24 |
| Triage | 3 | 60 | $0.39 |
| Chat | 50 messages | 1,000 | $0.50 |
| Evals (CI + weekly full run, Batch API) | — | — | ≈ $1.50 |
| Lessons (one-off, Batch, Sonnet) | ~15 categories | — | ≈ $0.20 |
| **Total** | | | **≈ $5.35 / month** (planning estimate for a future re-enable; the current cap is USD 0, D-010) |

The fix escalation rate is the biggest lever: each additional 10 points of escalation adds about $0.93 per 200 fixes.

---

## 3. Optimization Techniques

| # | Technique | Applied to | Expected saving |
|---|---|---|---|
| CO-1 | **Model routing**: Haiku 5.5 first; Sonnet 5.5 only after failed verification | Fix | ~20× cheaper per turn than Sonnet-first |
| CO-2 | **Prompt caching** of system prompts, tool definitions and examples (byte-stable prefixes ≥ 512 tokens) | All | Cached input at 10% of base price on Haiku (5% on Sonnet 5.5) |
| CO-3 | **Response cache** keyed by `sha256(prompt_version + model + finding fingerprint + unit hash + KB snapshot)`; TTL 7 days | Explain, summary | Repeat explanations are free |
| CO-4 | **Low effort** for explanation, summary, chat; thinking disabled for classifiers and summary | Most tasks | Fewer thinking tokens (billed as output) |
| CO-5 | **Tight `max_tokens` and prompt caps** (prompt ≤ 32k tokens, far under Haiku's 100k price threshold) | All | Prevents runaway costs and the 5× long-prompt price |
| CO-6 | **Context trimming**: unit-only code, cropped around the finding; top-5 reranked passages; history compaction | Explain, fix, chat | 30–60% fewer input tokens |
| CO-7 | **Deterministic pre-work**: clustering, counting and ranking in code; LLM only writes the narrative | Summary, triage | Small prompts and outputs |
| CO-8 | **Batch API (50% off)** for offline, non-user work | Lessons, evals | Half price |
| CO-9 | **Lazy generation**: explanations only on click, never pre-generated for every finding | Explain | Pay only for what users open |
| CO-10 | **Shared caches across users** for code-free outputs (lessons, rule-level explanations without user code) | Lessons | Generated once |
| CO-11 | **Early exit in agents**: stop as soon as verification passes; cap turns/tool calls | Fix, triage | Bounded worst case |
| CO-12 | **Embeddings within free allowance**: modest dimensions (512 for code units), embed once per content hash | Retrieval | ≈ $0 |
| CO-13 | **Skip guard classifier** for code with no comments or strings (no injection surface) | Explain, fix | Fewer extra calls |

---

## 4. Budget Enforcement

```ts
// before every LLM call
const est = estimateCostUsd(task, promptTokens, cfg.maxTokens);           // worst case
await budgets.reserve({ userId, est, dayKey, monthKey });                  // atomic Redis Lua; throws AI_BUDGET_EXCEEDED
try {
  const res = await provider.generate(req, opts);
  await budgets.settle({ userId, reserved: est, actual: res.costUsd });    // release the difference
} catch (e) {
  await budgets.release({ userId, reserved: est });
  throw e;
}
```

| Control | Behaviour |
|---|---|
| Reservation | Worst-case cost reserved before the call, so concurrent requests can't overshoot |
| Per-user daily | Exceeded → `AI_BUDGET_EXCEEDED`; deterministic fallbacks still work |
| Global monthly | At 50% / 80% / 95% → alerts; at 100% → AI features switch to deterministic mode automatically until the month rolls over or an admin raises the cap |
| Kill switch | Admin toggle `assist=off` (FR-AI-10) |
| Guest users | No AI features (no consent model for guests) |

Redis keys: `cs:ai:budget:user:{uid}:{yyyymmdd}`, `cs:ai:budget:global:{yyyymm}` (micro-dollar integers, TTL 40 days).

---

## 5. Monitoring

Metrics and dashboards in [AI_OBSERVABILITY](AI_OBSERVABILITY.md):

- `ai_cost_usd_total{task,model}` and daily/monthly burn vs. cap
- Cost per successful task (e.g. cost per verified fix)
- Cache hit rates (prompt cache and response cache)
- Tokens per call by section (system, retrieval, code, history, output)
- Escalation rate (Haiku → Sonnet)

Weekly review: if cost per verified fix rises > 30% week over week, investigate the escalation rate and prompt sizes.

---

## 6. Cost Risks

| Risk | Mitigation |
|---|---|
| Free embedding allowance runs out (one-time) | Track usage; at 80% switch KB queries to local `voyage-4-nano`; re-evaluate paid usage (cents per million tokens) |
| Price changes (e.g. promotional prices ending) | Quarterly price review; price table in config, not code |
| Long-prompt pricing on Haiku (> 100k tokens) | Prompt cap 32k enforced before the call |
| Agent loops spinning | Turn, tool-call, time and cost caps ([MODEL_CONFIG §7](MODEL_CONFIG.md)) |
| Abuse (scripted calls) | Auth required, per-user rate limits and daily caps; guests excluded |
