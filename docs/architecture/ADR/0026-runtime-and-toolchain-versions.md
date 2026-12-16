# ADR-0026: Runtime and toolchain versions: Node 26 LTS, Python 3.13, TypeScript 6.0

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | TECH_STACK §1, DEPENDENCIES §2 |

## Context

Versions were checked on 2026-12-16. Node.js 26 is the current LTS line. TypeScript 7.0 (native compiler) is the latest release, but `typescript-eslint` 8.x declares `typescript >=4.8.4 <6.1.0`. PyTorch 2.15 supports Python 3.11–3.15; other ML libraries have the broadest wheel support on 3.13.

## Decision

Baselines: **Node.js 26 LTS** (CI also on 24 LTS as fallback), **Python 3.13**, **TypeScript 6.0.3**, plus the package baselines in TECH_STACK. Revisit TypeScript 7 at each release gate when `typescript-eslint` supports it; revisit Python 3.14 when every ML dependency ships wheels.

## Alternatives Considered

- TypeScript 7.0 now: faster builds, but lint tooling would break.
- Node 24: wider host support, but already in maintenance.
- Python 3.14: newest, but some ML wheels may lag.

## Consequences

- (+) Supported, compatible toolchain.
- (−) Must track upgrades deliberately (Renovate + ADR amendments).

## Related

[TECH_STACK](../TECH_STACK.md), [DEPENDENCIES](../DEPENDENCIES.md)
