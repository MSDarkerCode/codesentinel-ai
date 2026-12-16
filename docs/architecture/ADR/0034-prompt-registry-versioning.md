# ADR-0034: Prompts are versioned files with eval-gated releases

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | PE-12, NFR-MNT-05 |

## Context

Prompt changes alter behaviour as much as code changes, but are easy to change casually.

## Decision

Store prompts in `packages/prompts/<id>/<semver>/` (system, user template, schema, examples, changelog). `models.yaml` pins the active version per task; every AI interaction records the prompt version. Changes require the feature's eval suite to pass with no gated regression > 2 points. Rollback = re-pin.

## Alternatives Considered

- Prompts inline in code: hard to review and evaluate.
- External prompt-management SaaS: extra provider.

## Consequences

- (+) Reviewable diffs, reproducible results, instant rollback.
- (−) Discipline required for small tweaks.

## Related

[PROMPT_ENGINEERING §3](../../ai/PROMPT_ENGINEERING.md), [PROMPT_LIBRARY](../../ai/PROMPT_LIBRARY.md)
