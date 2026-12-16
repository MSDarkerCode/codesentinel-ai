# ADR-0025: Language support: C, C++, Python, JavaScript in R1; TypeScript first in R2

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OQ-03, FR-ANL-03, C-TEC-08 |

## Context

ML training data is mostly C/C++. Each added language needs parsing, rules, features and honest UI labelling.

## Decision

R1 supports **C, C++, Python and JavaScript** (ML strongest for C/C++; Python/JS rely more on rules and metric models, stated in the UI). **TypeScript** is the first R2 addition (tree-sitter grammar + JS rules adapted), followed by Java if time allows. Unsupported languages return `UNSUPPORTED_LANGUAGE` with the supported list.

## Alternatives Considered

- TypeScript and Java in R1 (rules only): more scope in the MVP.

## Consequences

- (+) Focused MVP with honest limits.
- (−) TS users must wait for R2.

## Related

[requirements/SCOPE §5](../../requirements/SCOPE.md)
