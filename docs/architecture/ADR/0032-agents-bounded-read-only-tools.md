# ADR-0032: Agents are bounded single-agent loops with read-only, scoped tools

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | AIP-4, AIP-5, AT-3 |

## Context

Agentic patterns add flexibility but also cost, unpredictability and new attack surfaces (tool misuse through prompt injection).

## Decision

Use agent loops only for fix, triage and chat; everything else is a fixed workflow. Each agent is a single LLM in a loop supervised by deterministic code (no multi-agent conversations). Tools are read-only, allow-listed per agent, strictly typed (`strict: true`), re-validated server-side and scoped by a server-held RunScope (user, scan, finding). Runs have hard caps on turns, tool calls, time and cost, and end through a terminal `submit_*` tool whose output passes acceptance checks.

## Alternatives Considered

- Multi-agent frameworks: harder to test and reason about at this scale.
- Write-capable tools (open PRs, edit files): out of scope and risky (OOS-02).

## Consequences

- (+) Predictable cost and behaviour; testable tool handlers.
- (−) Less autonomy (by design).

## Related

[AGENT_DESIGN](../../ai/AGENT_DESIGN.md), [TOOL_DEFINITIONS](../../ai/TOOL_DEFINITIONS.md)
