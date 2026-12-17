# ADR-0021: Hosting: Vercel for Web; Render free (Singapore) for Gateway and a lite ML profile

| Field | Value |
|---|---|
| Status | **Accepted, pending the memory gate** (accepted 2026-12-17 by the owner, T-HUM-003; becomes plain *Accepted* when the memory gate passes) |
| Date | 2026-12-16 (amended 2026-12-17) |
| Deciders | Manav Sharma |
| Drivers | OQ-09, C-BUD-01/02, C-OPS-02/03, A-13, A-14, D-010 (₹0, no card), D-012 |
| Evidence | [T-INF-005 spike report](../../delivery/spikes/T-INF-005-hosting.md) |

## Context

Next.js fits Vercel well. The Gateway, Worker and ML need long-running containers. The original target was a private network, ≥ 4 GB RAM for ML and a ₹0–1,000/month budget. D-010 later set a hard ₹0, no-card limit.

The spike (T-INF-005) found that no ₹0, no-card host offers that much memory: Render free gives 0.1 CPU and 512 MiB, and Railway's trial is time-limited. Render free cannot receive private-network traffic. The full ensemble with CodeBERT therefore cannot run on the hosted free tier.

## Decision

1. **Web** on **Vercel** (Mumbai where available).
2. **Hosted services** on **Render free, Singapore**: Gateway and ML as free web services, on the Docker deploy path. Managed **MongoDB Atlas** and **Redis** stay in the same or nearest region, subject to D-010.
3. **Two ML profiles**, one set of code:

   | Profile | Where | Models | Workers | Memory target |
   |---|---|---|---|---|
   | **Lite** | Render free (hosted) | XGBoost + Gradient Boosting + static rules; **CodeBERT off** | 1 (`WEB_CONCURRENCY=1`) | Container peak ≤ 450 MiB in 512 MiB |
   | **Full** | Local Docker Compose (demos and benchmarks) | CodeBERT + XGBoost + Gradient Boosting + rules | 2 | ≤ 2 GB |

   CodeBERT is excluded on the host for two reasons: memory, and latency. At 0.15 CPU it cannot meet the latency budget.
4. **Exposure.** Render free cannot receive private-network traffic, so hosted ML is a **public endpoint protected by the service JWT** (short-lived, `aud` and `iss` checks on every request). Only `/healthz` and `/readyz` are unauthenticated. The Gateway remains the only API that clients and the Web call; the ML URL is never given to browsers.
5. **Memory gate.** Before this ADR becomes plain *Accepted*, re-run the spike with the real ML libraries and no CodeBERT in the `render-like-512m-0.15cpu-1w` and `free-512m-0.1cpu-1w` profiles. It passes only if the container total peak stays ≤ 450 MiB during start and after the warm run, and `memory.events` `oom_kill` is 0. **If the gate fails, fall back to option B for R1:** ML runs only locally (Docker Compose) for demos, and the hosted Gateway uses its in-process fallback rules (T-GW-004).
6. **Budget.** D-010 is unchanged: ₹0, no card on any provider.

## Alternatives Considered

- **Option B, ML local only:** the fallback if the memory gate fails.
- **Option C, allow a card for one provider** (≥ 1–2 GB, private networking): rejected because it breaks D-010.
- Everything on one VPS: cheapest at scale but more ops work (TLS, patching), and needs a card.
- Serverless containers for ML: cold starts with model loading are slow, and Cloud Run needs a card.
- Hugging Face Spaces for ML: Docker Spaces need a paid subscription, and private networking to the Gateway is limited.
- Railway: 1 GB and private networking, but the trial is time-limited (30 days or $5), so it is not a lasting ₹0 host.

## Consequences

- (+) ₹0, no card, and an always-reachable hosted analyzer (once it wakes).
- (−) The hosted analyzer has two models, not three. The PRD and ML docs must say "lite on the host, full locally".
- (−) **Public ML endpoint.** Its security rests on the service JWT alone; DOCKER_ARCHITECTURE and SECURITY are amended accordingly. Rate limits and request-size limits at the ML edge matter more now.
- (−) **Sleep.** Render free spins a service down after 15 minutes without inbound traffic; the measured wake-up was 23.4 s. Gateway and ML can both be asleep, so the warm-up UX (SCALABILITY §7) must cover a chained wake-up.
- (−) **Shared hours.** Render grants 750 free instance hours per workspace per month, shared by all free services; spun-down services use none. Services must therefore sleep when idle, and **no constant uptime pings** are allowed. This rules out a keep-warm monitor, so uptime probes must not run against Render services on a schedule.
- (−) **Worker.** Render free supports web services, static sites, Postgres and Key Value only; background workers are a paid type. How the Worker runs on the host is open and is proposed as a task (see the T-HUM-003 handoff). The decision is not made here.
- (−) Free web services can be restarted at any time and have no persistent disk. The queue and any job state must not depend on process memory.
- (−) Cross-provider latency between Vercel (Mumbai) and Singapore.
- (−) Whether a Dockerfile deploy is allowed on a free web service was not found stated in the Render docs. Check in the Render dashboard before relying on it (part of the memory-gate task).
- Specs that quoted a single ML memory figure (≥ 4 GB, ≥ 2 GB, 3 GB, < 2 GB) now use the two profiles above.

## Related

[ARCHITECTURE §7](../ARCHITECTURE.md), [INTEGRATIONS §6](../INTEGRATIONS.md), [SCALABILITY §7](../SCALABILITY.md), [DOCKER_ARCHITECTURE](../../operations/DOCKER_ARCHITECTURE.md), [SECURITY §6](../SECURITY.md), D-010, D-012, T-INF-005, T-HUM-003
