# ADR-0029: Voyage embeddings via the Atlas Embedding API; local voyage-4-nano fallback

| Field | Value |
|---|---|
| Status | **Proposed** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OQ-16, OQ-27, A-27, A-28, FR-SRCH-01 |

## Context

ADR-0018 planned to reuse CodeBERT vectors for similar-code search, but CodeBERT here is a fine-tuned classifier, not a retrieval model. RAG also needs text↔code retrieval. Anthropic offers no embedding model and points to Voyage AI, which MongoDB serves through the Atlas Embedding and Reranking API. On 2026-12-16 the API listed voyage-4 at $0.06/MTok, voyage-code-4 at $0.12/MTok and rerank-3-lite at $0.02/MTok, each with a one-time 200M-token free allowance; voyage-4-nano is open-weight (Apache 2.0) and shares the voyage-4 embedding space.

## Decision

Knowledge base: index with `voyage-4` (1024 dims), query with `voyage-4-lite`, and fall back to local `voyage-4-nano` in the ML service (shared space, no re-index). Code units: `voyage-code-4` at 512 dims. Rerank with `rerank-3-lite`. A bake-off on EV-RAG/EV-SIM may switch the KB to voyage-code-4 (OQ-27). **Amends ADR-0018**: CodeBERT vectors are no longer used for retrieval.

## Alternatives Considered

- CodeBERT pooled vectors: not retrieval-trained.
- Self-hosted open code embedders only: CPU latency and licence checks; kept as alternatives.
- Other hosted embedding vendors: another provider and contract.

## Consequences

- (+) Retrieval-grade embeddings at ~$0 for beta volumes.
- (+) Offline fallback for KB queries thanks to the shared embedding space.
- (−) Code sent for embedding requires consent; comments/literals stripped first.
- (−) Free allowance is one-time; usage must be tracked.

## Related

[EMBEDDING_STRATEGY](../../ai/EMBEDDING_STRATEGY.md), [ADR-0018](0018-vector-search.md)
