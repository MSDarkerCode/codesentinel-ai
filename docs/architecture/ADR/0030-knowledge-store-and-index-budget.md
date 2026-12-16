# ADR-0030: Knowledge store design within the 3-index limit of the Atlas free cluster

| Field | Value |
|---|---|
| Status | **Proposed** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | C-BUD-02, A-15, NFR-AI-07 |

## Context

Atlas documentation (checked 2026-12-16) limits Free clusters to 3 search/vector indexes in total. Phase 2 planned separate `unit_embeddings` and `corpus_units` collections (2 vector indexes), and RAG needs both a vector and a lexical index on the knowledge base.

## Decision

Use exactly three indexes: `kb_vec` (vector) and `kb_text` (Atlas Search, lexical) on `knowledge_chunks`, and `cu_vec` (vector) on a merged `code_units` collection that holds both the reference corpus (`owner: "corpus"`) and users' units (`owner: <userId>`), with mandatory owner filtering. Hybrid fusion (RRF) happens in application code. Embedding-model migrations either use a temporary paid tier or disable similar-code search during the switch.

## Alternatives Considered

- One collection per corpus: exceeds the index limit.
- Vector-only KB search: misses exact identifiers (CWE IDs, API names).
- External vector DB: new provider.

## Consequences

- (+) Hybrid retrieval on the free tier.
- (−) Shared `code_units` collection requires strict owner filters (tested).
- (−) No spare index for migrations without downtime of one feature.

## Related

[VECTOR_DATABASE](../../ai/VECTOR_DATABASE.md), [DATABASE_SCHEMA §6.9–6.10](../DATABASE_SCHEMA.md)
