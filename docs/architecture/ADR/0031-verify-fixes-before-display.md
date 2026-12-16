# ADR-0031: AI fixes are shown only after verification by CodeSentinel's analyzers

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | FR-AI-02, NFR-AI-05, AIP-3 |

## Context

LLM-generated patches can look plausible and still be wrong, introduce new weaknesses, or game the detector. Users, especially students, may trust them.

## Decision

A fix is displayed only if `verify_patch` (deterministic, in the ML service) confirms: it parses; same unit and signature; target finding resolved; no new high/critical findings; no banned constructs (exec/eval/network/file/process APIs, new imports outside an allow-list); bounded diff size. Verification returns a server-issued, HMAC-signed `verification_id` bound to the patch hash, which the agent's final answer must reference. The UI states what was and was not verified. No deterministic code fixes are generated; if no patch passes, users get guidance only.

## Alternatives Considered

- Show unverified patches with a warning: users skip warnings.
- Run user tests: requires code execution (forbidden by C-TEC-09).

## Consequences

- (+) No unverified code is ever shown.
- (+) Detector-gaming found in evals turns into new checks.
- (−) Some correct fixes may be rejected (e.g. needing changes outside the unit).

## Related

[TOOL_DEFINITIONS §4.5](../../ai/TOOL_DEFINITIONS.md), [HALLUCINATION_CONTROL §6](../../ai/HALLUCINATION_CONTROL.md)
