# ADR-0004: Monorepo with pnpm workspaces and Turborepo

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OQ-18, NFR-MNT-04, C-TIME-01 |

## Context

Web and Gateway share TypeScript types and API contracts; the ML service shares the OpenAPI contracts. Separate repositories would multiply CI setup and version skew for a solo developer.

## Decision

One repository: `apps/{web,gateway,ml}`, `packages/{contracts,config,ui-tokens}`, `ml-research/`, `infra/`, `docs/`. JavaScript workspaces via **pnpm**; tasks and caching via **Turborepo**; Python managed by **uv** inside `apps/ml` and `ml-research`. CI uses Turborepo's affected-graph to test only what changed.

## Alternatives Considered

- npm workspaces only: no task caching.
- Nx: more powerful but heavier to learn.
- Polyrepo: more isolation, much more overhead.

## Consequences

- (+) Single PR can change a contract and both sides.
- (+) Shared lint/tsconfig/tokens.
- (−) Mixed-language tooling in one repo (two package managers).

## Related

[SYSTEM_DESIGN §11](../SYSTEM_DESIGN.md), [TECH_STACK §2](../TECH_STACK.md)
