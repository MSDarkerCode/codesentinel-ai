# ADR-0014: Do not store code by default; opt-in persistence plus 24-hour transient copy

| Field | Value |
|---|---|
| Status | **Proposed** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OQ-10, NFR-PRIV-01, FR-HIST-01, SP-04 |

## Context

Users' code is the most sensitive data the system handles. However, viewing a past scan with inline markers and computing explanations both need the code.

## Decision

Default: **no long-term code storage**. After an analysis the normalized code is kept in Redis for **24 hours** (`cs:code:{scanId}`) so the user can view and explain the scan right away. If the user enables **Save code with history** (default off), code is stored in `scan_sources` (snippets fully; uploads/repos only files with issues, ≤ 1 MB per scan). Without code, past scans show metadata and an issue table with a "Paste the code again to view inline" prompt; explanations return `EXPLAIN_UNAVAILABLE`.

## Alternatives Considered

- Always store code: simplest UX, worst privacy and storage cost.
- Never store, not even transiently: poor immediate UX.
- Encrypt and store by default: still stores code without consent.

## Consequences

- (+) Privacy by default; small database.
- (+) Good UX for the common case (look at results within a day).
- (−) Older scans have reduced functionality unless the user opts in.

## Related

[DATABASE_SCHEMA §6.5](../DATABASE_SCHEMA.md), [DATA_FLOW §1, §4](../DATA_FLOW.md)
