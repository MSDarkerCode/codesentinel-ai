# ADR-0021: Hosting: Vercel for Web; one container host for Gateway, Worker and ML

| Field | Value |
|---|---|
| Status | **Proposed** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OQ-09, C-BUD-01/02, C-OPS-02/03, A-13, A-14 |

## Context

Next.js fits Vercel well. The Gateway, Worker and ML need long-running containers, private networking and ≥ 4 GB RAM for ML, ideally near India, within a ₹0–1,000/month budget.

## Decision

Web on **Vercel** (Mumbai region where available). Gateway API, Worker and ML on **one container host** that offers private networking between services, Docker deploys, secrets and health checks. Managed **MongoDB Atlas** and **Redis** in the same region. The specific container host is chosen in P0 by a spike that deploys the ML image with the quantized model and measures: memory headroom, cold-start time, sleep behaviour, private networking, region and cost. Candidates are evaluated against these criteria; the outcome amends this ADR to *Accepted*.

## Alternatives Considered

- Everything on one VPS: cheapest at scale but more ops work (TLS, patching).
- Serverless containers for ML: cold starts with model loading are slow.
- Hugging Face Spaces for ML: convenient, but private networking to the Gateway is limited.

## Consequences

- (+) Managed, low-ops setup that fits the budget.
- (−) Cross-provider latency between Vercel and the container host (mitigated by same region).
- (−) Free tiers may sleep (C-OPS-03): warm-up UX required.

## Related

[ARCHITECTURE §7](../ARCHITECTURE.md), [INTEGRATIONS §6](../INTEGRATIONS.md), [SCALABILITY §7](../SCALABILITY.md)
