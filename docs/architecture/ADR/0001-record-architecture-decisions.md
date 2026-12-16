# ADR-0001: Record architecture decisions as ADRs

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | C-TIME-01, NFR-MNT-05 |

## Context

A solo developer makes many decisions over 10 weeks, and interviewers will ask *why* the system is built the way it is. Decisions scattered across chats and notes get lost.

## Decision

Record significant decisions as short Architecture Decision Records in `docs/architecture/ADR/`, numbered `NNNN-kebab-title.md`, using the template in `TEMPLATE.md`. Status values: **Proposed → Accepted → Superseded/Deprecated**. Accepted ADRs are not edited; a new ADR supersedes them. Open questions from Phase 1 (`OQ-nn`) are resolved by ADRs that reference them.

## Alternatives Considered

- Keep decisions in one long design document: hard to see what changed and why.
- Use issues/PR descriptions only: decisions get buried.

## Consequences

- (+) Clear history and interview talking points.
- (+) Phase 1 open questions have a visible resolution path.
- (−) Small overhead per decision (~15 minutes).

## Related

[requirements/OPEN_QUESTIONS.md](../../requirements/OPEN_QUESTIONS.md), [ADR/README.md](README.md)
