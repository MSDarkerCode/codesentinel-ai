# AI System Design: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-01 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Status | For review: introduces the LLM layer ([ADR-0027](../architecture/ADR/0027-llm-assistance-layer.md)) |
| Related | [ARCHITECTURE](../architecture/ARCHITECTURE.md) · [LLM_SPECIFICATION](LLM_SPECIFICATION.md) · [RAG_ARCHITECTURE](RAG_ARCHITECTURE.md) · [AGENT_DESIGN](AGENT_DESIGN.md) · [GUARDRAILS](GUARDRAILS.md) |

---

## 1. Purpose and Scope

CodeSentinel AI has **two AI layers**:

| Layer | What it does | Status |
|---|---|---|
| **L1 Detection (discriminative ML)** | Scores code with CodeBERT, XGBoost and Gradient Boosting, plus static rules (Phases 1–2) | Core product (R1) |
| **L2 Assistance (generative AI)** | Explains findings, suggests *verified* fixes, summarizes scans, triages repos and answers questions, grounded by retrieval | New in Phase 3 (R2/R3, flag `assist`) |

This document describes L2 and how it connects to L1. **L2 never replaces L1's verdicts.** Detection stays deterministic and reproducible; the LLM only explains, summarizes and proposes, and its proposals are checked by L1 before a user sees them.

### 1.1 Scope change

Phase 1 placed LLM features in R3 as a single optional item (FR-OPT-01). Phase 3 turns this into a designed subsystem with its own requirements (FR-AI-01–12, NFR-AI-01–09). It proposes promoting explanations and the AI safety requirements to R2 (OQ-24), with semantic search moving to R3 to protect the timeline (SCOPE §7 change control).

---

## 2. Design Principles

| # | Principle | In practice |
|---|---|---|
| AIP-1 | **Detection is deterministic; generation is advisory** | Findings, risk scores and severities come only from L1. The LLM cannot change them. |
| AIP-2 | **Ground everything** | Each LLM answer is built from the finding, the user's code and retrieved knowledge passages, and cites them ([HALLUCINATION_CONTROL](HALLUCINATION_CONTROL.md)). |
| AIP-3 | **Verify before showing** | Fixes are re-analyzed by L1; summaries are checked against stored numbers. Failed checks mean the output is not shown. |
| AIP-4 | **Workflows before agents** | Fixed pipelines wherever the steps are known; agent loops only where the path must branch (fix, triage, chat) ([AGENT_DESIGN](AGENT_DESIGN.md)). |
| AIP-5 | **Read-only tools** | Agents can look things up and run analyzers; they cannot write to repos, send messages or execute user code. |
| AIP-6 | **Code is untrusted data** | User code, comments and strings can contain prompt injection; they are fenced and never treated as instructions ([GUARDRAILS](GUARDRAILS.md)). |
| AIP-7 | **Consent before code leaves** | No user code goes to an external AI provider without explicit consent naming that provider (FR-AI-07). |
| AIP-8 | **Cheapest model that passes evals** | Claude Haiku 5.5 by default; escalate only on measured need ([AI_COST_OPTIMIZATION](AI_COST_OPTIMIZATION.md)). |
| AIP-9 | **Always an answer** | When AI is down, over budget or declined, deterministic explanations still appear (FR-AI-11). |
| AIP-10 | **Measured, not assumed** | Every prompt and model change is gated by evaluation suites ([EVALUATION](EVALUATION.md)). |

---

## 3. AI Features

| ID | Feature | Pattern | Model (default) | Uses user code? | FR | Release |
|---|---|---|---|---|---|---|
| **AF-1** | Explain this finding | Workflow: retrieve → generate → ground-check | Claude Haiku 5.5 | Yes (the unit) | FR-AI-01 | R2 (proposed) |
| **AF-2** | Suggest a verified fix | **Agent** (Fix Agent) with verification loop | Haiku 5.5 → Sonnet 5.5 escalation | Yes | FR-AI-02 | R3 |
| **AF-3** | Scan / PR summary | Workflow: aggregate → generate → number check | Haiku 5.5 | No (findings metadata only) | FR-AI-03 | R3 |
| **AF-4** | Repo triage plan | **Agent** (Triage Agent), async job | Haiku 5.5 | Snippets of top units only | FR-AI-04 | R3 |
| **AF-5** | Ask CodeSentinel (scan chat) | **Agent** (Chat Agent) with read-only tools | Haiku 5.5 | Yes, on demand via tools | FR-AI-05 | R3 |
| **AF-6** | Weakness lessons | Offline workflow (batch), human-reviewed | Sonnet 5.5 (offline) | **No** | FR-AI-06 | R3 |

Supporting requirements: consent (FR-AI-07), labelling (FR-AI-08), feedback (FR-AI-09), budgets and kill switch (FR-AI-10), deterministic fallback (FR-AI-11), admin AI view (FR-AI-12).

---

## 4. Architecture

### 4.1 Components

| ID | Component | Location | Responsibility |
|---|---|---|---|
| AIC-1 | **Detection ensemble** | ML service | Existing L1: rules + 3 models + calibration + ensemble |
| AIC-2 | **Assist orchestrator** | Gateway (`modules/assist/`) | Runs workflows and agent loops; builds prompts; enforces consent, budgets, limits; streams to the UI ([ADR-0033](../architecture/ADR/0033-ai-orchestration-in-gateway.md)) |
| AIC-3 | **LLM client** | Gateway (`modules/assist/llm/`) | Provider adapters (Anthropic primary), routing, retries, circuit breakers, prompt caching, structured outputs, cost accounting |
| AIC-4 | **Retrieval service** | Gateway (`modules/assist/retrieval/`) + MongoDB Atlas | Hybrid vector + lexical search, rank fusion, reranking, context packing ([RETRIEVAL_STRATEGY](RETRIEVAL_STRATEGY.md)) |
| AIC-5 | **Embedding service** | Voyage via Atlas Embedding API; local fallback in ML service | Query/document embeddings ([EMBEDDING_STRATEGY](EMBEDDING_STRATEGY.md)) |
| AIC-6 | **Knowledge base (KB)** | MongoDB `knowledge_chunks` | CWE entries, secure-coding guidance, rule docs, vulnerable/fixed example pairs ([RAG_ARCHITECTURE](RAG_ARCHITECTURE.md)) |
| AIC-7 | **Tool layer** | Gateway (tool handlers) → ML service endpoints | Allow-listed read-only tools ([TOOL_DEFINITIONS](TOOL_DEFINITIONS.md)) |
| AIC-8 | **Guardrails** | Gateway (pre/post filters) + ML (patch checks) | Input scrubbing, injection defence, output validation ([GUARDRAILS](GUARDRAILS.md)) |
| AIC-9 | **Memory** | Redis + MongoDB | Conversation threads, LLM response cache, AI interaction log, user context ([MEMORY_DESIGN](MEMORY_DESIGN.md)) |
| AIC-10 | **Prompt registry** | `packages/prompts` (versioned files) | Prompt templates, schemas, versions ([PROMPT_ENGINEERING](PROMPT_ENGINEERING.md)) |
| AIC-11 | **Evaluation harness** | `ml-research/evals` + CI | Offline suites, LLM-as-judge, regression gates ([EVALUATION](EVALUATION.md)) |
| AIC-12 | **AI observability** | OTel spans + `ai_interactions` | Tokens, cost, latency, quality signals ([AI_OBSERVABILITY](AI_OBSERVABILITY.md)) |

### 4.2 Diagram

```mermaid
flowchart LR
    UI[Web UI<br/>Explain · Fix · Summary · Chat]
    subgraph GW[Gateway]
        ORCH[Assist orchestrator<br/>workflows + agent loops]
        GRD[Guardrails<br/>pre / post]
        LLMC[LLM client<br/>routing · caching · budgets]
        RET[Retrieval<br/>hybrid + rerank]
        TOOLS[Tool handlers]
        MEM[Memory<br/>threads · cache · context]
    end
    subgraph MLS[ML service]
        DET[Detection ensemble L1]
        VER[Patch verification]
        NANO[Local embedder<br/>voyage-4-nano fallback]
    end
    subgraph EXT[External providers]
        ANT[Anthropic API<br/>Claude Haiku 5.5 / Sonnet 5.5]
        VOY[Atlas Embedding & Reranking API<br/>Voyage models]
    end
    subgraph DB[MongoDB Atlas]
        KB[(knowledge_chunks<br/>vector + lexical)]
        CU[(code_units<br/>vector)]
        AIL[(ai_interactions · ai_feedback)]
    end
    R[(Redis<br/>threads · llm cache · budgets)]

    UI -- SSE stream --> ORCH
    ORCH --> GRD --> LLMC --> ANT
    ORCH --> RET --> VOY
    RET --> KB
    RET --> CU
    RET -. fallback .-> NANO
    ORCH --> TOOLS --> DET
    TOOLS --> VER
    ORCH --> MEM --> R
    ORCH --> AIL
```

### 4.3 Where things run

| Concern | Runs in | Why |
|---|---|---|
| LLM calls, prompt assembly, budgets, consent | Gateway (Node, `@anthropic-ai/sdk`) | Has user identity, preferences, scan data, Redis budgets and SSE streaming ([ADR-0033](../architecture/ADR/0033-ai-orchestration-in-gateway.md)) |
| Long agent runs (triage) | Gateway **worker** (`assist` queue) | Survive restarts; don't hold HTTP connections |
| Code analysis for verification | ML service (`/v1/analyze`, `/v1/verify-patch`) | Same analyzers as detection (AIP-3) |
| Local embedding fallback | ML service (`/v1/embed/text`) | Python/ONNX ecosystem; CPU |
| Vector + lexical search | MongoDB Atlas (aggregation from Gateway) | Already the system of record ([VECTOR_DATABASE](VECTOR_DATABASE.md)) |

This keeps the platform at **three services** (C-TEC-02): no new deployable is introduced.

---

## 5. End-to-End Flow (AF-1 Explain)

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant G as Gateway (assist)
    participant R as Redis
    participant V as Voyage (Atlas API)
    participant M as MongoDB Atlas
    participant A as Anthropic API

    U->>G: POST /assist/explain {issueId} (SSE)
    G->>G: auth · flag · consent? · budget · rate limit
    G->>R: llm cache lookup (prompt hash)
    alt cache hit
        R-->>G: cached explanation
    else miss
        G->>G: load finding + unit code; scrub secrets; fence code
        G->>V: embed query (voyage, input_type=query)
        G->>M: $vectorSearch + $search on knowledge_chunks
        G->>V: rerank top 20 → 5
        G->>A: messages (system cached · context · structured output) stream
        A-->>G: streamed JSON
        G->>G: schema + citation + grounding checks
        G->>R: cache (7 d)
    end
    G-->>U: SSE: tokens → final {explanation, citations}
    G->>M: ai_interactions (metadata only)
```

If consent is missing, budget is exhausted, the provider fails or the ground-check fails, the orchestrator returns the **deterministic explanation** (FR-AI-11) built from rule metadata and the top KB passage ([MODEL_FALLBACK](MODEL_FALLBACK.md)).

---

## 6. Data Boundaries

| Data | Sent to Anthropic? | Sent to Voyage (MongoDB)? | Stored by us? |
|---|---|---|---|
| Finding metadata (rule, CWE, severity, lines) | Yes | As part of query text | Yes (already) |
| Unit code (≤ 2,000 tokens, secrets masked) | **Only with consent** | **Only with consent** (code-unit embeddings for similar-code search) | Transient (24 h) unless opted in ([ADR-0014](../architecture/ADR/0014-source-code-retention.md)) |
| Whole files / repos | No (units only) | No | — |
| User identity (name, email) | **Never** | **Never** | Yes (identity) |
| Preferences, weakness categories | Yes, as coarse labels | No | Yes |
| Prompts / completions | — | — | Metadata only in `ai_interactions`; content never logged (NFR-AI-08) |

Anthropic API terms at the time of writing: retained API data is not used for model training without express permission, and conversation content is not retained by default except for certain models that require 30-day retention. **Those models (Fable/Mythos "Covered Models") are excluded from this design** ([LLM_SPECIFICATION §3](LLM_SPECIFICATION.md)). The Batch API keeps data for 29 days, so it is used **only for non-user data** (lessons, evaluations).

---

## 7. Non-Functional Targets

| Target | Value | Source |
|---|---|---|
| Explain: time to first token | ≤ 2 s p95 | NFR-AI-01 |
| Explain: complete | ≤ 6 s p95 | NFR-AI-01 |
| Fix agent end-to-end | ≤ 45 s p95 | NFR-AI-02 |
| Monthly AI spend (beta) | USD 0: LLM features off ([D-010](../delivery/DECISIONS.md)) | NFR-AI-03 |
| Faithfulness / citation precision | ≥ 0.90 / ≥ 0.90 | NFR-AI-04 |
| Displayed fixes verified | 100% | NFR-AI-05 |
| Injection resistance | ≥ 95% | NFR-AI-06 |
| Retrieval recall@5 | ≥ 0.80 | NFR-AI-07 |
| Consent/logging violations | 0 | NFR-AI-08 |
| Fallback coverage | 100% | NFR-AI-09 |

---

## 8. API Surface (Gateway, additions)

| Method | Path | Feature | Notes |
|---|---|---|---|
| POST | `/api/v1/assist/explain` | AF-1 | SSE stream; body `{issueId}` |
| POST | `/api/v1/assist/fix` | AF-2 | SSE stream of agent progress; returns verified patch or "no verified fix" |
| POST | `/api/v1/assist/summary` | AF-3 | `{scanId}`; cached per scan |
| POST | `/api/v1/assist/triage` | AF-4 | Creates an `assist` job; progress via existing SSE |
| POST | `/api/v1/assist/threads` · `POST /threads/{id}/messages` | AF-5 | Chat; SSE per message |
| GET | `/api/v1/assist/lessons/{category}` | AF-6 | Static, reviewed content |
| PUT | `/api/v1/assist/consent` | FR-AI-07 | `{providers: ["anthropic","voyage"], granted: true}` |
| PUT | `/api/v1/assist/interactions/{id}/feedback` | FR-AI-09 | `{rating, reason?}` |
| GET | `/api/v1/admin/ai/usage` | FR-AI-12 | Admin |

Error codes added to the catalogue: `AI_CONSENT_REQUIRED` (403), `AI_BUDGET_EXCEEDED` (429), `AI_UNAVAILABLE` (503, returned only when no deterministic fallback exists), `AI_OUTPUT_REJECTED` (422, guardrail failure: the UI shows the fallback).

---

## 9. Phasing

| Step | Phase | Deliverable | Gate |
|---|---|---|---|
| 1 | P6 | KB ingestion + retrieval + AF-1 behind flag | EV-RAG recall@5 ≥ 0.80; EV-EXPLAIN faithfulness ≥ 0.90 |
| 2 | P7 | Consent UI, budgets, deterministic fallback, AI observability | NFR-AI-08 tests pass |
| 3 | R3 | AF-2 Fix Agent with verification | EV-FIX verification pass rate ≥ 60% (A-25) |
| 4 | R3 | AF-3 summary, AF-6 lessons | Number-consistency checks 100% |
| 5 | R3 | AF-4 triage, AF-5 chat | EV-INJ ≥ 95%; tool-misuse tests |

---

## 10. Risks

| ID | Risk | Mitigation |
|---|---|---|
| AIR-1 | Hallucinated explanations mislead learners | Grounding + citations + abstention + evals ([HALLUCINATION_CONTROL](HALLUCINATION_CONTROL.md)) |
| AIR-2 | Wrong fixes introduce new bugs | L1 verification; scope checks; "suggestion" labelling; never auto-applied |
| AIR-3 | Prompt injection via code comments | Fencing, instruction hierarchy, tool allow-list, output checks ([GUARDRAILS](GUARDRAILS.md)) |
| AIR-4 | Cost overrun | Budgets, routing, caching, kill switch ([AI_COST_OPTIMIZATION](AI_COST_OPTIMIZATION.md)) |
| AIR-5 | Provider outage | Retries, breaker, deterministic fallback ([MODEL_FALLBACK](MODEL_FALLBACK.md)) |
| AIR-6 | Privacy concerns block adoption | Consent per provider, code-free features (AF-3, AF-6), clear data table (§6) |
| AIR-7 | Model or price changes | Pinned model IDs; versioned config; eval-gated upgrades; quarterly price review |

---

## 11. Phase 3 Document Map

| Document | Purpose |
|---|---|
| **AI_SYSTEM_DESIGN.md** | Overall AI architecture (this file) |
| [LLM_SPECIFICATION.md](LLM_SPECIFICATION.md) | Model selection and configuration |
| [PROMPT_ENGINEERING.md](PROMPT_ENGINEERING.md) | Prompt design and management |
| [PROMPT_LIBRARY.md](PROMPT_LIBRARY.md) | Reusable system and user prompts |
| [MODEL_CONFIG.md](MODEL_CONFIG.md) | Effort, tokens, context limits per task |
| [RAG_ARCHITECTURE.md](RAG_ARCHITECTURE.md) | Retrieval-augmented generation |
| [EMBEDDING_STRATEGY.md](EMBEDDING_STRATEGY.md) | Embedding models and dimensions |
| [VECTOR_DATABASE.md](VECTOR_DATABASE.md) | Vector database configuration |
| [CHUNKING_STRATEGY.md](CHUNKING_STRATEGY.md) | Document splitting strategy |
| [RETRIEVAL_STRATEGY.md](RETRIEVAL_STRATEGY.md) | Search and retrieval methodology |
| [AGENT_DESIGN.md](AGENT_DESIGN.md) | Agent roles and responsibilities |
| [TOOL_DEFINITIONS.md](TOOL_DEFINITIONS.md) | Available tools and their schemas |
| [AGENT_WORKFLOWS.md](AGENT_WORKFLOWS.md) | Agent execution workflows |
| [MEMORY_DESIGN.md](MEMORY_DESIGN.md) | Short-term and long-term memory |
| [GUARDRAILS.md](GUARDRAILS.md) | AI safety and output restrictions |
| [EVALUATION.md](EVALUATION.md) | AI output evaluation methodology |
| [HALLUCINATION_CONTROL.md](HALLUCINATION_CONTROL.md) | Grounding and verification strategy |
| [AI_COST_OPTIMIZATION.md](AI_COST_OPTIMIZATION.md) | Token and inference cost management |
| [MODEL_FALLBACK.md](MODEL_FALLBACK.md) | Fallback models and failure handling |
| [AI_OBSERVABILITY.md](AI_OBSERVABILITY.md) | Tracing, latency and token monitoring |
