# Embedding Strategy: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-07 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Facts checked | 2026-12-16: Anthropic embeddings guide, MongoDB Voyage pricing page, voyage-4-nano model card (§9) |
| Related | [VECTOR_DATABASE](VECTOR_DATABASE.md) · [CHUNKING_STRATEGY](CHUNKING_STRATEGY.md) · [RETRIEVAL_STRATEGY](RETRIEVAL_STRATEGY.md) · [ADR-0029](../architecture/ADR/0029-embeddings-voyage.md) |

---

## 1. Embedding Needs

| Need | Corpus | Query | Requirement |
|---|---|---|---|
| E-1 KB retrieval (RAG) | KB chunks: prose + code snippets | Finding description + code features, or a user question | Text↔text and text↔code relevance |
| E-2 Similar-code search (FR-SRCH) | Code units (reference corpus + the user's own units) | A code unit | Code↔code similarity across identifiers and formatting |
| E-3 Clustering for triage (AF-4) | Findings' units within one scan | — | Group near-duplicate patterns (optional; fingerprints cover most cases) |

---

## 2. What Changed from Phase 2

[ADR-0018](../architecture/ADR/0018-vector-search.md) planned to reuse **CodeBERT** `[CLS]`/mean-pooled vectors for similar-code search. CodeBERT here is fine-tuned as a *classifier*. Its pooled vectors are not trained for retrieval and are known to be weak for semantic search. Phase 3 therefore uses **dedicated retrieval embedding models** for E-1 and E-2. CodeBERT keeps its detection role only ([ADR-0029](../architecture/ADR/0029-embeddings-voyage.md) amends ADR-0018).

---

## 3. Candidates

Anthropic does not offer an embedding model; its documentation points to Voyage AI (part of MongoDB), whose models are served through the **Atlas Embedding and Reranking API**. This fits our stack: MongoDB Atlas is already the database.

| Model | Type | Dims (Matryoshka) | Context | Price / MTok | Free allowance | Notes |
|---|---|---|---|---|---|---|
| **voyage-code-4** | Hosted | 1024 default; 256 / 512 / 2048 | 32k | $0.12 | 200M tokens (one-time) | Optimized for code retrieval |
| **voyage-4** | Hosted | 1024 default; 256 / 512 / 2048 | 32k | $0.06 | 200M | General-purpose; **shares an embedding space** with voyage-4-large, -lite and -nano |
| **voyage-4-lite** | Hosted | same | 32k | $0.02 | 200M | Cheaper queries in the same space |
| **voyage-4-nano** | **Open weights (Apache 2.0)**, self-hosted | 2048 / 1024 / 512 / 256 | 32k | compute only | — | ~340M parameters; same space as voyage-4 family; not served by the hosted API |
| rerank-3-lite | Hosted reranker | — | 32k | $0.02 | 200M | Used after fusion |
| Self-hosted open code embedders (e.g. jina-code-embeddings, CodeRankEmbed) | Self-hosted | varies | varies | compute | — | Kept as alternatives; licences and CPU latency to check before use |
| CodeBERT pooled vectors | Self-hosted | 768 | 512 | — | — | ⛔ Not retrieval-trained |

---

## 4. Decision (proposed)

| Use | Indexing model | Query model | Dims | Why |
|---|---|---|---|---|
| **E-1 KB retrieval** | `voyage-4` | `voyage-4-lite` (hosted); **`voyage-4-nano` locally as fallback** | 1024 | Shared embedding space → we can index once and query with a cheaper or local model. This gives an offline fallback without re-indexing (A-28) |
| **E-2 Similar code** | `voyage-code-4` | `voyage-code-4` | 512 | Code-specialized; 512 dims halves storage on the free cluster with modest quality loss (validated in the bake-off) |
| **E-3 Clustering** | reuse E-2 vectors | — | 512 | No extra cost |

The **bake-off (§6)** may change E-1 to `voyage-code-4` if it wins clearly on EV-RAG, at the cost of losing the shared-space fallback (OQ-27).

---

## 5. Configuration

| Setting | Value |
|---|---|
| `input_type` | `document` for stored content; `query` for search inputs (never omitted) |
| `output_dimension` | 1024 (KB), 512 (code units) |
| `output_dtype` | `float`; stored as BSON float32 vectors; Atlas index-side scalar quantization ([VECTOR_DATABASE](VECTOR_DATABASE.md)) |
| Normalization | Voyage vectors are unit-length → `dotProduct` similarity (same ranking as cosine) |
| Batching | 64 inputs per request at ingest; single input at query time |
| Truncation | Inputs kept below model context by chunking (≤ 800 tokens for KB; ≤ 2,000 for code) |
| Embedding cache | Redis `cs:emb:{model}:{dims}:{sha256(input_type+text)}` (7 days) for query vectors; stored vectors keyed by `contentHash` so unchanged content is never re-embedded |
| Metadata on every vector | `embModel`, `embDims`, `embVersion` (date) |
| Clients | Gateway: `voyageai` TypeScript client 0.6.x pointed at the Atlas endpoint; ingest: `voyageai` Python 0.6.x; local fallback: ML service `/v1/embed/text` running voyage-4-nano (ONNX or sentence-transformers 6.x on CPU) |
| Secrets | `VOYAGE_API_KEY` (Atlas model API key) in host secrets |

### 5.1 What is embedded for code units

```text
[{language} · {kind} · {name}]
{signature line}
{normalized code: comments removed, whitespace collapsed, string literals shortened to 32 chars}
```

Removing comments limits prompt-injection and noise in similarity; shortening literals avoids embedding secrets and data.

---

## 6. Bake-off Plan (P6, OQ-27)

| Suite | Size | Metric |
|---|---|---|
| EV-RAG (finding → relevant KB chunks) | 150 queries with labelled relevant chunk IDs | Recall@5, nDCG@10, MRR |
| EV-SIM (code unit → semantically similar units) | 100 probes; positives = same CWE fix family / clones with renamed identifiers; negatives = same file, different behaviour | Recall@10, MAP |

| Configuration | E-1 score | E-2 score | Cost | Notes |
|---|---|---|---|---|
| voyage-4 (doc) + voyage-4-lite (query) @1024 | — | — | | Proposed E-1 |
| voyage-4 + voyage-4-nano (query, local) @1024 | — | — | | Fallback quality |
| voyage-code-4 @1024 | — | — | | Possible E-1 winner |
| voyage-code-4 @512 | — | — | | Proposed E-2 |
| voyage-code-4 @256 | — | — | | Storage floor |

*(Scores filled in at P6 from real runs; no numbers are assumed here.)*

Decision rule: pick the cheapest configuration within 2 points of the best on the primary metric. If the shared-space fallback costs more than 5 points on E-1, prefer quality and use lexical-only retrieval as the fallback instead.

---

## 7. Model Migration

1. Add new fields (`embedding_v2`, `embModel_v2`) and build the new vector index **alongside** the old one (counts against the index budget; plan around it: [VECTOR_DATABASE §3](VECTOR_DATABASE.md)).
2. Backfill in batches (worker job, resumable).
3. Shadow-query both indexes; compare EV-RAG / EV-SIM.
4. Switch the read path by config; keep the old index for 7 days.
5. Drop the old fields and index.

For voyage-4 family members, step 1 is not needed for **query-side** model changes (shared space).

---

## 8. Privacy and Cost

| Aspect | Position |
|---|---|
| KB content | Public/own content → no privacy concern |
| User code units (E-2) | Embedded only for users who enabled similar-code search **and** consented to Voyage/MongoDB processing (FR-AI-07); comments and long literals removed first; vectors deleted with scan/account |
| Query text from findings | Contains rule/CWE metadata and short code features; code excerpt only with consent |
| Cost | Ingest ≈ 1.3M tokens (KB) + ~6M tokens (corpus code units) → far below the 200M free allowance per model; expected spend **$0** for beta (A-27) |

---

## 9. Sources (checked 2026-12-16)

- Anthropic: Embeddings guide (Voyage AI models, dimensions, `input_type`): https://platform.claude.com/docs/en/build-with-claude/embeddings
- MongoDB: Voyage AI billing (prices, free tokens): https://www.mongodb.com/docs/voyageai/management/billing/
- voyage-4-nano model card (open weights, Apache 2.0, shared embedding space): https://huggingface.co/voyageai/voyage-4-nano
