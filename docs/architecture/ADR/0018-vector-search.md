# ADR-0018: Atlas Vector Search for similar-code search, FAISS fallback

| Field | Value |
|---|---|
| Status | **Proposed**: amended by [ADR-0029](0029-embeddings-voyage.md) (embedding model) and [ADR-0030](0030-knowledge-store-and-index-budget.md) (collections and index budget) |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OQ-16, FR-SRCH-01/02, A-15 |

## Context

Semantic search (R2, Could) needs nearest-neighbour lookup over CodeBERT embeddings with strict per-user isolation.

## Decision

Store float32 embeddings as BSON vectors in `unit_embeddings` (user) and `corpus_units` (reference) with **Atlas Vector Search** indexes (cosine) and **filter fields** `userId` / `language`. Queries always include `userId == me` for user data. If the chosen Atlas tier lacks capacity (A-15), use a **FAISS** index in the ML service for the reference corpus and brute-force cosine over the user's own (small) set in the Gateway.

## Alternatives Considered

- Separate vector DB: another provider.
- FAISS only: requires index persistence and syncing per user.

## Consequences

- (+) No extra infrastructure; isolation via filters.
- (−) Tier limits may apply; fallback adds code.

## Related

[DATABASE_SCHEMA §6.9–6.10](../DATABASE_SCHEMA.md)
