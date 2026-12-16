# ADR-0022: Frontend state: Server Components + TanStack Query + Zustand + URL

| Field | Value |
|---|---|
| Status | **Accepted** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | FR-DASH-02, FR-DASH-04, NFR-PERF-04/05 |

## Context

The dashboard links three views; filters must be shareable by URL; feedback must feel instant; the analyze page is highly interactive.

## Decision

Initial data via **React Server Components**; client server-state via **TanStack Query** (keys per SYSTEM_DESIGN §3.4, optimistic mutations with rollback); shared UI state (selection, hover, panels) in a small **Zustand** store; shareable filters in **URL search params**, synced into the store. No global Redux-style store.

## Alternatives Considered

- Redux Toolkit: more boilerplate.
- Context only: re-render problems on the analyze page.
- SWR: fine, but TanStack Query's mutation and devtools support fit better.

## Consequences

- (+) Clear split between server data and UI state; shareable views.
- (−) Three mechanisms to learn; documented conventions mitigate.

## Related

[SYSTEM_DESIGN §3.4](../SYSTEM_DESIGN.md)
