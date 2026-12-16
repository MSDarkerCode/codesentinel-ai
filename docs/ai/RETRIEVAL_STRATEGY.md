# Retrieval Strategy: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-10 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [RAG_ARCHITECTURE](RAG_ARCHITECTURE.md) · [VECTOR_DATABASE §6](VECTOR_DATABASE.md) · [EMBEDDING_STRATEGY](EMBEDDING_STRATEGY.md) · [EVALUATION](EVALUATION.md) |

---

## 1. Overview

```
finding / question
   │
   ├─▶ Query builder ──▶ dense query text ──▶ embed (voyage, query) ──▶ $vectorSearch (top 20)  ─┐
   │                  └▶ lexical query (CWE, rule IDs, identifiers, keywords) ──▶ $search (top 20) ─┤
   │                                                                                             ▼
   │                                                                       Reciprocal Rank Fusion (k=60)
   │                                                                                             ▼
   │                                                                       Mandatory includes (rule doc)
   │                                                                                             ▼
   │                                                                       Rerank (rerank-3-lite) top 20 → scores
   │                                                                                             ▼
   │                                                                       Threshold + MMR diversity → top k
   │                                                                                             ▼
   └──────────────────────────────────────────────────────────────────────▶ Pack to token budget → prompt
```

---

## 2. Query Construction

Retrieval quality depends mostly on the query. CodeSentinel has **structured** information about each finding, so queries are built deterministically rather than by asking an LLM to rewrite them.

### 2.1 From a finding (AF-1, AF-2)

| Part | Example | Used in |
|---|---|---|
| Rule ID | `c.unsafe-strcpy` | Lexical (boost 4); **mandatory include** of the rule doc |
| CWE IDs | `CWE-120` | Lexical (boost 3); filter for fix examples |
| Category | `memory-safety` | Dense text |
| Language | `c` | Filter (`languages ∈ {c, any}`) |
| Risky identifiers in the unit | `strcpy`, `buf`, `src` (API names only from an allow-list of known APIs) | Lexical `code` field (boost 2) |
| Natural-language intent | "how to fix unbounded string copy into fixed-size buffer in C" | Dense text |

Dense query template:

```text
{task_intent} for {cwe_name} ({cwe_id}) in {language}: {rule_title}. Code uses {api_list}.
```

`task_intent` = "explanation and impact of" (explain) or "safe fix pattern for" (fix).

### 2.2 From a chat question (AF-5)

1. Router classifies the intent (P-CHAT-ROUTER).
2. If the question references findings ("why is line 14 flagged?"), the agent first calls `get_finding`, and the query is built as in §2.1.
3. Otherwise the question is used as the dense query, plus lexical terms extracted from it by regex (CWE IDs, rule IDs, API names).
4. Queries are truncated to 512 tokens; untrusted text is never placed into filters (filters come only from validated values).

### 2.3 Fix examples (AF-2)

Filters: `kind = "fix_example"`, `languages ∈ {lang}`, `cwe ∩ finding.cwe ≠ ∅`. The dense query uses the **vulnerable unit's normalized code** (embedding the code itself) so structurally similar examples rank first.

---

## 3. Candidate Generation

| Branch | Index | Limit | numCandidates | Filters |
|---|---|---|---|---|
| Dense | `kb_vec` | 20 | 150 | `kbVersion`, `languages`, optionally `kind` |
| Lexical | `kb_text` | 20 | — | `kbVersion` (compound filter) |

Both branches run **in parallel**; a branch that errors or times out (≥ 800 ms) is dropped and the other continues ([RAG_ARCHITECTURE §9](RAG_ARCHITECTURE.md)).

---

## 4. Fusion

**Reciprocal Rank Fusion (RRF)** combines rankings without calibrating scores:

```ts
function rrf(lists: Array<Array<{ id: string }>>, k = 60): Map<string, number> {
  const scores = new Map<string, number>();
  for (const list of lists)
    list.forEach((doc, i) => scores.set(doc.id, (scores.get(doc.id) ?? 0) + 1 / (k + i + 1)));
  return scores;                                   // sort desc → fused list
}
```

**Mandatory includes**: when the finding has a rule ID, the rule's *Overview* chunk is added to the candidate set (if not already present) so the explanation always reflects CodeSentinel's own definition.

---

## 5. Reranking

| Setting | Value |
|---|---|
| Model | `rerank-3-lite` (hosted) |
| Input | Dense query text + top 20 fused candidates (header + text, truncated to 600 tokens each) |
| Output | Relevance score per candidate |
| Timeout | 1 s; on failure keep RRF order |
| Cost | ≈ 20 × 600 = 12k tokens per query → $0.00024 at list price, inside the free allowance |

Ablation at P6 decides whether reranking earns its latency; if nDCG@10 gains < 2 points, it is disabled for AF-1.

---

## 6. Selection

1. **Relevance floor**: drop candidates with rerank score < τ (τ tuned on EV-RAG for precision ≥ 0.8 on cited chunks; start τ = 0.30 †).
2. **Diversity (MMR)**: λ = 0.7 over chunk embeddings to avoid five near-identical passages; at most 2 chunks from the same source document.
3. **Kinds mix** (explain): ≤ 1 rule doc + ≤ 3 CWE/guidance + ≤ 1 example. Fix: 3 guidance + 3 examples.
4. **k**: 5 for explain/chat, 6 for fix, 2 per cluster for triage.
5. **Abstain**: if nothing passes τ, no passages are provided and the prompt is told so (the answer must avoid external claims).

---

## 7. Packing

- Order: rule doc → highest score → … (highest relevance nearest the top of the context block).
- Each passage is rendered with its ID, source and title ([RAG_ARCHITECTURE §6](RAG_ARCHITECTURE.md)).
- Budget enforcement uses token counts stored on chunks; the last passage is truncated at a sentence boundary if needed.

---

## 8. Similar-Code Retrieval (FR-SRCH)

| Step | Setting |
|---|---|
| Probe | Selected unit → normalized code (§5.1 of EMBEDDING_STRATEGY) → `voyage-code-4` query embedding (512 dims) |
| Search | `cu_vec`, `numCandidates` 200, `limit` 10, filters: same language, `owner ∈ {corpus, me}`, exclude same `scanId` + same `unitHash` |
| Post-filter | Drop results with score < 0.5 †; group exact `unitHash` duplicates |
| Output | Similarity, source (corpus / mine), label and CWE for corpus items, link for own items |

---

## 9. Caching

| Cache | Key | TTL |
|---|---|---|
| Query embedding | `cs:emb:{model}:{dims}:{hash(query)}` | 7 d |
| Retrieval result (IDs + scores) | `cs:ret:{kbVersion}:{hash(query + filters)}` | 1 d |
| Full explanation | Response cache ([AI_COST_OPTIMIZATION](AI_COST_OPTIMIZATION.md) CO-3) | 7 d |

Because queries from findings are deterministic, repeated explanations of the same rule/CWE/language mostly hit the retrieval cache.

---

## 10. Targets and Evaluation

| Metric | Target | Suite |
|---|---|---|
| Recall@5 | ≥ 0.80 | EV-RAG (NFR-AI-07) |
| nDCG@10 | ≥ 0.70 | EV-RAG |
| Rule-doc inclusion when a rule exists | 100% | Unit test |
| Empty-result rate (explain) | ≤ 5% | Online metric |
| Retrieval latency p95 | ≤ 600 ms | Traces |
| Similar-code Recall@10 | Tracked (bake-off) | EV-SIM |

Ablation matrix at P6: {dense, lexical, hybrid} × {rerank on/off} × {k = 3, 5, 8} × {headers on/off}. The selected configuration and its scores are recorded in this section when measured.
