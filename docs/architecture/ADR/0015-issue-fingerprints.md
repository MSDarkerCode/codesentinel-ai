# ADR-0015: Issue fingerprint algorithm (v1)

| Field | Value |
|---|---|
| Status | **Proposed** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OQ-14, FR-HIST-05, FR-MEM-02, FR-MEM-03 |

## Context

Suppression, re-scan diffs and weakness counts need to recognise "the same issue" across scans even when lines move or whitespace changes.

## Decision

`fingerprint = "fp1_" + base32(sha256(category ‖ source_key ‖ unit_shape ‖ anchor))[:26]` where: `source_key` = rule ID for rule findings or `"model"` for model findings; `unit_shape` = the enclosing unit's token sequence with **identifiers and literals abstracted** (`ID`, `NUM`, `STR`), whitespace and comments removed; `anchor` = for rule findings, the abstracted tokens of the matched node; for model findings, empty. Line numbers and file paths are **excluded**, so moves and renames keep the fingerprint. The `fp1_` prefix versions the algorithm; a change of algorithm gets `fp2_` and diffs across versions are flagged.

## Alternatives Considered

- Hash of file + line: breaks on any edit above.
- Hash of raw code: breaks on renames/whitespace.
- Semantic diffing with AST alignment: more accurate but complex.

## Consequences

- (+) Stable across moves, whitespace and renames.
- (−) Two identical patterns in structurally identical functions share a fingerprint (acceptable; counted once for weaknesses).
- (−) Large refactors of a function change the fingerprint (reported as fixed + new).

## Related

[SYSTEM_DESIGN §7.2](../SYSTEM_DESIGN.md), [DATABASE_SCHEMA §6.4](../DATABASE_SCHEMA.md)
