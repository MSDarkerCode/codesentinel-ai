# RAG Architecture: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-06 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [CHUNKING_STRATEGY](CHUNKING_STRATEGY.md) · [EMBEDDING_STRATEGY](EMBEDDING_STRATEGY.md) · [VECTOR_DATABASE](VECTOR_DATABASE.md) · [RETRIEVAL_STRATEGY](RETRIEVAL_STRATEGY.md) · [HALLUCINATION_CONTROL](HALLUCINATION_CONTROL.md) |

---

## 1. Why RAG Here

The LLM must explain weaknesses **accurately and consistently with CodeSentinel's own rules**, and suggest fixes that follow **known safe patterns**. Model knowledge alone can be outdated, vague or wrong on details such as specific CWE mitigations. Retrieval gives:

| Benefit | How |
|---|---|
| Accuracy | Explanations quote curated CWE and secure-coding guidance |
| Consistency | Our rule docs define what each finding means; the LLM explains *our* finding, not a generic one |
| Better fixes | Retrieved vulnerable → fixed example pairs show the safe pattern in the same language |
| Verifiability | Every passage has a stable ID; answers cite IDs that the UI links to ([HALLUCINATION_CONTROL](HALLUCINATION_CONTROL.md)) |
| Low cost | Small, relevant context instead of long prompts |

---

## 2. RAG Use by Feature

| Feature | Retrieval corpus | Query built from | k (after rerank) |
|---|---|---|---|
| AF-1 Explain | Knowledge base (CWE, rule docs, guidance) | Finding (rule, CWE, category, language) + code features | 5 |
| AF-2 Fix | KB guidance + **fix examples** | Finding + unit code | 3 guidance + 3 examples |
| AF-4 Triage | KB guidance | Cluster category/CWE | 2 per cluster |
| AF-5 Chat | KB (tool `search_knowledge`) | User question (rewritten) + scan languages | 5 |
| AF-6 Lessons | KB guidance + examples | Category | 8 |
| Similar-code search (FR-SRCH) | `code_units` (corpus + user's own units) | Probe unit code | 10 |

---

## 3. Knowledge Base Sources

| ID | Source | Content | Licence / terms | Status |
|---|---|---|---|---|
| KS-1 | **CodeSentinel rule docs** (own) | One doc per rule: what it detects, why, safe patterns, false-positive notes | Own work | ✅ Write during P3–P6 |
| KS-2 | **MITRE CWE** entries for CWEs our rules map to | Description, consequences, mitigations, demonstrative examples | Free use under CWE terms of use with attribution **(verify, OQ-26)** | Pending licence check |
| KS-3 | **OWASP Cheat Sheet Series** (relevant sheets: input validation, injection prevention, memory-safe patterns where applicable) | Defensive guidance | CC BY-SA 4.0 **(verify obligations for excerpts, OQ-26)** | Pending |
| KS-4 | **Fix example pairs** | Vulnerable/fixed function pairs from public vulnerability datasets' fixing commits, plus own synthetic pairs | Dataset/upstream licences vary **(verify per source)**; synthetic pairs are own work | Synthetic first; dataset pairs only if permitted |
| KS-5 | **Language safe-API notes** (own) | Short notes such as "bounded string functions in C", "parameterized queries in Python DB-API" | Own work | ✅ |
| KS-6 | **Product help** (own) | How CodeSentinel works (models, risk score, policies) | Own work | ✅ for AF-5 `product_help` |

Excluded: content with licences that forbid this use; random web pages; anything not reviewed. Every chunk stores `source`, `license`, `attribution` and `url` so the UI can attribute it.

### 3.1 Size estimate

| Source | Documents | Chunks (est.) |
|---|---|---|
| KS-1 rule docs | ~80 rules | ~240 |
| KS-2 CWE | ~60 CWEs | ~400 |
| KS-3 OWASP | ~10 sheets | ~250 |
| KS-4 fix pairs | ~600 pairs | ~600 |
| KS-5 + KS-6 | ~40 notes | ~120 |
| **Total** | | **~1,600 chunks** (~1.3M tokens, a few MB of text + vectors) |

---

## 4. Ingestion Pipeline (offline)

```mermaid
flowchart LR
    S[Sources<br/>KS-1..KS-6] --> F[Fetch / load<br/>pinned versions]
    F --> L[Licence gate<br/>allow-list]
    L --> N[Normalize<br/>Markdown, strip nav/HTML]
    N --> C[Chunk<br/>CHUNKING_STRATEGY]
    C --> E[Enrich<br/>metadata, CWE tags, language, contextual header]
    E --> D[Dedupe<br/>hash + near-dup]
    D --> SAN[Sanitize<br/>remove AI-directed instructions]
    SAN --> V[Embed<br/>voyage-4, input_type=document]
    V --> W[Upsert<br/>knowledge_chunks]
    W --> X[Snapshot id<br/>kb_version]
```

| Step | Detail |
|---|---|
| Versioning | Each run produces `kb_version` (date-based, e.g. `kb-2027.01.1`). Chunks carry `kbVersion`; queries filter on the active version, so a new ingest can be built and switched atomically |
| Licence gate | Source registry (`ml-research/kb/sources.yaml`) lists allowed sources with licence and attribution; unknown sources fail the run |
| Sanitize | Removes text that addresses AI systems (defence against poisoned sources) and HTML/script remnants |
| Validation | Every chunk ≤ 800 tokens; required metadata present; CWE IDs valid; no empty text |
| Review | Diff report (added/changed/removed chunks) reviewed before activation |
| Schedule | Manual, on rule-pack releases or source updates (≈ monthly) |
| Tooling | Python script in `ml-research/kb/` (voyageai 0.6.x, pymongo 4.20.x) |

---

## 5. Query-Time Pipeline

```mermaid
flowchart LR
    Q[Build query<br/>from finding / question] --> EMB[Embed query<br/>voyage, input_type=query]
    Q --> LEX[Lexical query<br/>Atlas Search]
    EMB --> VS[$vectorSearch<br/>knowledge_chunks]
    VS --> RRF[Reciprocal Rank Fusion]
    LEX --> RRF
    RRF --> RR[Rerank<br/>rerank-3-lite]
    RR --> TH[Threshold + diversity]
    TH --> PK[Pack context<br/>token budget, IDs]
    PK --> LLM[LLM prompt]
    LLM --> CIT[Citation & grounding checks]
```

Details in [RETRIEVAL_STRATEGY](RETRIEVAL_STRATEGY.md). Key properties:

- **Hybrid**: dense vectors catch paraphrases ("buffer overrun" vs "out-of-bounds write"); lexical search catches exact identifiers (`strcpy`, `CWE-120`, rule IDs).
- **Filtered**: language and CWE filters narrow the candidate set before ranking.
- **Reranked**: a cross-encoder-style reranker orders the fused top 20.
- **Thresholded**: below a relevance floor, the system abstains from citing rather than citing weak passages.
- **Budgeted**: passages are packed to the per-task token budget ([MODEL_CONFIG §4](MODEL_CONFIG.md)).

---

## 6. Context Assembly

```xml
<kb_passages>
  <passage id="kb:cwe-120#mitigations" source="MITRE CWE" title="CWE-120 · Potential Mitigations" score="0.91">
  …text…
  </passage>
  <passage id="kb:rule:c.unsafe-strcpy" source="CodeSentinel" title="Rule c.unsafe-strcpy" score="0.88">
  …text…
  </passage>
</kb_passages>
```

| Rule | Reason |
|---|---|
| Stable, human-readable IDs (`kb:<doc>#<section>`) | Citations survive re-ingestion when the source is unchanged |
| Highest-scoring passage first, rule doc always included when the finding has a rule | The model sees our definition first |
| Contextual header in each chunk ("CWE-120 › Potential Mitigations") | Passages make sense out of context |
| No passage over 800 tokens; total within budget | Cost and focus |
| Score attribute included | The model can weigh weak evidence |

---

## 7. Freshness and Consistency

| Concern | Handling |
|---|---|
| Rule changes | Rule docs (KS-1) are generated from the rule-pack source; a rule-pack release triggers KB re-ingest |
| Response cache | Cache keys include `kbVersion`, so explanations refresh when the KB changes |
| Embedding model change | New `embModel` field and a new vector index; dual-read during migration ([EMBEDDING_STRATEGY §7](EMBEDDING_STRATEGY.md)) |
| Source updates | Diff report; chunks whose text changed get new content hashes; IDs stay stable when the section is the same |

---

## 8. Evaluation

| Metric | Suite | Target |
|---|---|---|
| Recall@5 (relevant chunk in top 5) | EV-RAG | ≥ 0.80 (NFR-AI-07) |
| nDCG@10 | EV-RAG | ≥ 0.70 |
| MRR | EV-RAG | Tracked |
| Citation precision (cited passage supports the sentence) | EV-EXPLAIN (judge) | ≥ 0.90 (NFR-AI-04) |
| Answer faithfulness | EV-EXPLAIN (judge) | ≥ 0.90 |
| Retrieval latency p95 (embed + search + rerank) | Traces | ≤ 600 ms † |

Ablations run at P6: vector-only vs. lexical-only vs. hybrid; with/without reranker; k = 3/5/8. The winning configuration is recorded in [RETRIEVAL_STRATEGY](RETRIEVAL_STRATEGY.md).

---

## 9. Failure Modes

| Failure | Behaviour |
|---|---|
| Embedding API down | KB queries embed with local `voyage-4-nano` (shared embedding space with the voyage-4 family); if that fails too, lexical-only |
| Vector search error | Lexical-only |
| Reranker down | Use RRF order |
| No passage above threshold | Generate without citations; prompt is told "no reference passages available"; UI marks "general explanation" |
| KB poisoned or wrong | Curated sources, sanitize step, review diff, versioned rollback by switching `kbVersion` |
