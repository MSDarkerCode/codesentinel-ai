# LLM Specification: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-02 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Facts checked | 2026-12-16 against Anthropic's models, pricing, effort, structured-output and data-retention docs, and Google's Gemini pricing page (sources in §9) |
| Related | [MODEL_CONFIG](MODEL_CONFIG.md) · [MODEL_FALLBACK](MODEL_FALLBACK.md) · [AI_COST_OPTIMIZATION](AI_COST_OPTIMIZATION.md) · [ADR-0028](../architecture/ADR/0028-primary-llm-claude-haiku.md) |

---

## 1. Requirements for the LLM

| # | Requirement | Why |
|---|---|---|
| LR-1 | Strong code understanding (C, C++, Python, JavaScript) and security reasoning | Explanations and fixes must be correct |
| LR-2 | **Structured outputs** (JSON schema) and **tool use** | Machine-checkable outputs; agent loops |
| LR-3 | **Low cost per call**; prompt caching | NFR-AI-03 (cap currently USD 0, LLM features off: [D-010](../delivery/DECISIONS.md)) |
| LR-4 | Fast first token (streaming) | NFR-AI-01 |
| LR-5 | Clear data terms: no training on our data by default; no mandatory long retention | NFR-PRIV-06, FR-AI-07 |
| LR-6 | Stable, pinned model IDs with published retirement dates | Reproducible evals |
| LR-7 | Hosted API (no GPU on our side) | C-TEC-04, C-BUD-01 |

---

## 2. Candidates Evaluated

Prices are list prices per million tokens (MTok), USD, as published on 2026-12-16.

| Model | Input / Output per MTok | Cache read per MTok | Context / max output | Notes | Verdict |
|---|---|---|---|---|---|
| **Claude Haiku 5.5** (`claude-haiku-5-5`) | $0.10 / $0.50 (prompts ≤ 100k tokens); $0.50 / $2.50 above | $0.01 | 1M / 128K | Anthropic positions it for high-volume, latency-sensitive work; supports effort, structured outputs, tool use | ✅ **Primary** |
| **Claude Sonnet 5.5** (`claude-sonnet-5-5`) | $2 / $10 | $0.10 | 1M / 128K | Stronger reasoning at moderate cost | ✅ **Escalation** (hard fixes, offline lessons, eval judge) |
| Claude Opus 5.5 (`claude-opus-5-5`) | $4 / $20 | $0.20 | 1M / 128K | Highest quality in the general lineup | ⛔ Not needed; 40× Haiku input price |
| Claude Fable 5.2 / Mythos 5.2 | $8 / $40 | $0.20 | 1M / 128K | Designated "Covered Models" with required 30-day data retention | ⛔ Excluded (cost; retention conflicts with AIP-7) |
| Gemini 3.x Flash (Google) | $0.75 / $3.75 through 2026-12-31; $1.50 / $7.50 from 2027-01-01 (paid tier) | $0.075 (promo) | — | Free tier data "used to improve products"; paid tier not | ◻ Optional **non-code** fallback (OQ-25) |
| Open-weight model, self-hosted | Compute cost only | — | — | Needs GPU or large CPU instances | ⛔ Violates C-TEC-04 / C-BUD-01 |

---

## 3. Selected Models and Roles

| Role | Model ID | Used for | Rationale |
|---|---|---|---|
| **Primary** | `claude-haiku-5-5` | AF-1 explain, AF-2 fix (first attempts), AF-3 summary, AF-4 triage, AF-5 chat, guardrail classifiers | Lowest cost in the lineup; supports every capability needed; effort control for latency |
| **Escalation** | `claude-sonnet-5-5` | AF-2 fix escalation after failed verification; AF-6 lessons (offline); LLM-as-judge in evals | Higher reasoning quality when Haiku's attempts fail; judge should be stronger than the judged model |
| **Optional fallback** | A Gemini Flash model (pinned at P7) | Non-code tasks only during an Anthropic outage (OQ-25) | Cross-provider resilience without sending code to a second provider |
| **Excluded** | Fable / Mythos (Covered Models), Opus | — | Retention requirement and/or cost |

Model IDs from the 4.6 generation onward are pinned snapshots, so `claude-haiku-5-5` will not silently change. Anthropic commits to retiring Haiku 5.5 **not sooner than 2027-10-07** and Sonnet 5.5 **not sooner than 2027-09-28**. A migration review is scheduled before those dates ([MODEL_FALLBACK §7](MODEL_FALLBACK.md)).

---

## 4. Capabilities Used

| Capability | How it is used | Notes |
|---|---|---|
| **Messages API** | All generation | Called from the Gateway with `@anthropic-ai/sdk` (1.21.x) |
| **Streaming** | AF-1, AF-2 progress, AF-5 | Server-sent to the browser through the Gateway |
| **Structured outputs** | Every user-visible generation returns JSON matching a schema (`output_config.format` with `type: "json_schema"`) | Schemas avoid unsupported features (no `oneOf`, recursion or `not`); length limits live in descriptions, not keywords |
| **Strict tool use** | Agent tools declared with `strict: true` and `additionalProperties: false` | Tool arguments always match the schema |
| **Effort** (`output_config.effort`) | `low` for explanations, summaries, chat; `medium` for fixes and triage | Haiku 5.5 default is `medium`; effort affects thinking, text and tool calls |
| **Adaptive thinking** | Left on (default) for fix/triage; minimized via low effort elsewhere | Thinking tokens are billed as output and count toward `max_tokens` |
| **Prompt caching** | System prompt + static guidance cached (5-minute TTL; 1-hour for hot prompts) | Minimum cacheable prefix is 512 tokens on Haiku 5.5 / Sonnet 5.5; up to 4 breakpoints |
| **Token counting** | Pre-flight estimate for large contexts | Enforce prompt caps ([MODEL_CONFIG §4](MODEL_CONFIG.md)) |
| **Batch API** | Offline only: lessons generation, evaluation runs | 50% discount; **29-day retention** → never with user code |
| **Citations / search-result blocks** | Optional: KB passages passed as search-result content for native citations | Evaluated against our own citation-ID scheme in P6 |

Not used: Files API, code execution tool, web search/fetch, Managed Agents, MCP connector (not needed; some are not ZDR-eligible and would retain data).

---

## 5. Tokenization and Context

| Item | Value / rule |
|---|---|
| Context window | 1M tokens (all selected models) |
| **Haiku price threshold** | Prompts **over 100,000 tokens** pay 5× input and 5× output prices → hard cap prompts at **32,000 tokens** (far below) |
| Tokenizer | Claude 4.7+ models use a tokenizer that yields about 30% more tokens than earlier models for the same text; budgets in this doc assume the newer tokenizer |
| Planning ratio | ~3.2 characters per token for code, ~4 for English prose (measure with token counting during P6) |
| Max output | 128K available; feature caps far lower ([MODEL_CONFIG](MODEL_CONFIG.md)) |

---

## 6. Data Handling

| Topic | Position |
|---|---|
| Training | Anthropic states retained data is never used for model training without express permission |
| Retention | Conversation content is not retained by default on the Messages API, except Covered Models (30-day), which we do not use; flagged content may be retained longer under Anthropic's trust & safety policy |
| Batch API | 29-day retention → used only with non-user data |
| Zero Data Retention | Available by arrangement with Anthropic sales; not required for a non-commercial beta but noted for future |
| Our side | Prompts/completions are **not logged**; only metadata (tokens, cost, latency, versions, verdicts) ([AI_OBSERVABILITY](AI_OBSERVABILITY.md)) |
| Consent | Code-bearing requests require consent naming Anthropic (FR-AI-07, [ADR-0035](../architecture/ADR/0035-ai-consent-and-provider-policy.md)) |
| Secrets | Detected secrets in code are masked before sending ([GUARDRAILS §4](GUARDRAILS.md)) |

---

## 7. Integration Details

| Item | Value |
|---|---|
| SDK | `@anthropic-ai/sdk` 1.21.x (Gateway); `anthropic` 2.21.x (Python, eval harness only) |
| Auth | `ANTHROPIC_API_KEY` in host secrets; separate keys for prod / staging / eval workspaces |
| API version header | Set by the SDK; pinned with the SDK version |
| Billing | Prepaid credits (no free tier; minimum purchase USD 5); Console spend limits set below the monthly cap |
| Rate limits | Tier-based; client-side token bucket keeps requests under the tier limits ([MODEL_FALLBACK §4](MODEL_FALLBACK.md)) |
| Timeouts | Connect 5 s; first token 10 s; total per feature ([MODEL_CONFIG](MODEL_CONFIG.md)) |
| Region | Global routing (default pricing); US-only inference costs 1.1× and is not needed |

### 7.1 Provider adapter interface

```ts
export interface LlmProvider {
  id: "anthropic" | "google";
  generate(req: LlmRequest, opts: { signal: AbortSignal; stream?: (ev: LlmStreamEvent) => void }): Promise<LlmResponse>;
  countTokens?(req: LlmRequest): Promise<number>;
}

export interface LlmRequest {
  task: TaskId;                      // "explain" | "fix" | "summary" | "triage" | "chat" | "lesson" | "judge" | "classify"
  model: string;                     // resolved from MODEL_CONFIG
  system: SystemBlock[];             // with cache_control markers
  messages: Message[];
  tools?: ToolDef[];                 // strict schemas
  outputSchema?: JsonSchema;         // structured output
  effort?: "low" | "medium" | "high";
  maxTokens: number;
  metadata: { requestId: string; userHash?: string; promptVersion: string };
}

export interface LlmResponse {
  content: unknown;                  // parsed JSON when outputSchema set
  toolCalls?: ToolCall[];
  stopReason: string;
  usage: { inputTokens: number; outputTokens: number; cacheReadTokens: number; cacheWriteTokens: number };
  costUsd: number;                   // computed from the price table in MODEL_CONFIG
  model: string; provider: string; latencyMs: number; ttftMs?: number;
}
```

---

## 8. Model Change Policy

1. Any model, effort or prompt change runs the full evaluation suite ([EVALUATION §6](EVALUATION.md)).
2. Promote only if quality ≥ current on every gated metric **and** cost per task ≤ current + 20%, or quality improves on a gated metric by ≥ 3 points.
3. Record the change in `models.yaml` (version bump) and in an ADR amendment if the role changes.
4. Re-check prices and data terms quarterly and on every provider announcement.

---

## 9. Sources (checked 2026-12-16)

- Anthropic models overview: https://platform.claude.com/docs/en/models/overview
- Anthropic pricing: https://platform.claude.com/docs/en/about-claude/pricing
- Effort: https://platform.claude.com/docs/en/build-with-claude/effort
- Structured outputs: https://platform.claude.com/docs/en/build-with-claude/structured-outputs
- Prompt caching: https://platform.claude.com/docs/en/build-with-claude/prompt-caching
- API and data retention: https://platform.claude.com/docs/en/manage-claude/api-and-data-retention
- Gemini API pricing: https://ai.google.dev/gemini-api/docs/pricing
