# ADR-0012: Fast in-process rules for snippets; Semgrep/Bandit for async scans

| Field | Value |
|---|---|
| Status | **Accepted** (2026-12-17, D-013) |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OQ-12, FR-ML-02, NFR-PERF-01, A-12, C-BUS-05 |

## Context

Rule findings must be fast on the snippet path (p95 ≤ 3 s end to end). Spawning an external analyzer per request adds process start-up time. Third-party rule sets carry their own licences that may restrict hosted use.

## Decision

Two tiers: **(1) Fast rules**: CodeSentinel's own rules written as tree-sitter queries plus small AST checks, run in-process in the ML service for every request (initial set: the top ~20 patterns per language, each with CWE, severity, message, remediation). **(2) Deep rules**: Semgrep engine and Bandit run only on the **async path** (`engine: "full"` in batch requests) with timeouts and no network. Third-party **rule sets** are used only after the licence check (A-12); otherwise only own rules are used. **Licence outcome (D-013, 2026-12-17):** third-party rule sets (Semgrep registry and Pro rules, other vendors' packs) are **not allowed**; the deep tier uses our own rules, Bandit (Apache-2.0) and the Semgrep engine (LGPL-2.1, separate executable, own rules directory, `--metrics=off`, never a registry config). Rule packs are versioned by date and included in the model set.

## Alternatives Considered

- Semgrep on every snippet: simpler, but start-up cost threatens latency.
- Only own rules: limited breadth.
- Linters per language (cppcheck, ESLint): many runtimes in one image.

## Consequences

- (+) Fast snippet path; broad coverage for repo scans.
- (+) Licence risk contained.
- (−) Two rule engines to maintain; findings are deduplicated by range and category.

## Related

[SYSTEM_DESIGN §7.3](../SYSTEM_DESIGN.md), [DEPENDENCIES §7](../DEPENDENCIES.md)
