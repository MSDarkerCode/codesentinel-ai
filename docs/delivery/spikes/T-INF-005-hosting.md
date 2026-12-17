# Spike T-INF-005: container host for the ML service

| Field | Value |
|---|---|
| Task | T-INF-005 (DA-INFRA) · feeds T-HUM-003 (owner chooses the host, accepts or amends [ADR-0021](../../architecture/ADR/0021-hosting-topology.md)) |
| Date | 2026-12-17 |
| Questions | OQ-09 (backend host), A-13 (free tiers suffice), A-14 (cold starts acceptable) |
| Constraint | [D-010](../DECISIONS.md): ₹0 per month, **no card on any provider** |
| Code and raw data | [`infra/spikes/ml-host/`](../../../infra/spikes/ml-host/) · results in `results/*.jsonl` |
| Status | Complete. Both host services were deleted after measuring. |

## 1. Summary

- **No ₹0, no-card host meets ADR-0021 as written.** ADR-0021 and INTEGRATIONS §6 ask for ≥ 4 GB RAM for ML, and OQ-09 asks for ≥ 2 GB. Hugging Face Spaces (16 GB) now needs a paid subscription for Docker Spaces; Fly.io, Cloud Run, Azure and Oracle need a card. The only no-card options found were 512 MB (Render free) and a time-limited 1 GB trial (Railway: 30 days or $5).
- **The measured ML container (skeleton + ONNX Runtime + a dummy 150 MB model) fits one worker in 512 MB, with very little to spare.** Its own memory peaked at 346–388 MiB. On Render, the container's total memory (process plus file cache) reached the 512 MiB limit while waking from sleep. Nothing was killed, but there is no headroom left for the real libraries (XGBoost, scikit-learn, tree-sitter, rules).
- **Two workers need about 715–804 MiB at peak.** They ran out of memory and were killed repeatedly in 512 MB, and ran in 1 GB (local and Railway) with about 150 MiB to spare.
- **Render free sleeps after idle; waking took 23.4 s**, measured after 20 minutes idle. At 0.15 CPU, startup inside the container alone took 11–15 s.
- **Railway did not put the service to sleep in about 18 idle minutes.** It started in 3.2 s, but its trial can't be a lasting ₹0 host.
- **The choice of options for T-HUM-003 is in §6.** The recommendation is the lighter ML profile on Render free, after one more measurement with the real libraries.

## 2. Method

**Image** (`infra/spikes/ml-host/Dockerfile`):
- the real `apps/ml` skeleton from its lockfile (FastAPI, pydantic, structlog, PyJWT)
- ONNX Runtime 1.32.0 and NumPy 2.5.5, hash-pinned and spike-only
- a seeded dummy ONNX model of 150.0 MB (one MatMul, 768 × 48,828 float32), standing in for the planned INT8 CodeBERT
- runs as a non-root user; one Uvicorn worker unless `WEB_CONCURRENCY` says otherwise; ONNX Runtime set to 1 thread
- the image is 934 MB uncompressed (local arm64 build)

**Probes:** spike-only endpoints, which return no request data, environment values or secrets:
- `/spike/ready`: 200 once the model is loaded
- `/spike/stats`: memory read from `/proc` and the container's limits (cgroup v2), the CPU limit, and timings from process start
- `/spike/infer`: one inference on a fixed input

**Measurement:** `measure.py`, with polls and deadlines rather than fixed sleeps:
- `boot`: time until ready
- `warm`: N inferences; client and server p50 and p95
- `wake`: first request after an idle period, plus whether the process had restarted

Client latency was measured from the developer machine over the public internet. It opens a new TLS connection for every request, so it overstates what Gateway → ML calls would see on a private network.

**Local runs (main evidence):**
- `run_local.sh` runs the same image under Docker `--memory`/`--cpus` limits, with no swap.
- Docker Desktop on arm64. The hosts run amd64, so the CPU timings are only indicative; the memory figures carry over closely.

**Hosts:**
- Render free and the Railway trial, both in Singapore.
- Deployed by the owner from checklists (Render: Public Git Repository; Railway: `railway up` from a clean `git archive` export).
- Each host used a throwaway service JWT key that the owner generated in their own shell.
- Measured by the agent from outside only. The agent never used the owner's host sessions.

**Limits of the method:**
- A dummy model is not the real model set. These figures are a **lower bound** for the real service, because the XGBoost, scikit-learn, tree-sitter and rules libraries are not in the image.
- Each scenario was run once. Treat the latencies as indicative, not as benchmarks.

## 3. Local results (Docker, arm64)

| Profile | Memory / CPU / workers | OOM-killed | Ready (s) | Process start → ready (s) | Memory peak / at rest (MiB) | Inference p50 / p95 (ms, server) |
|---|---|---|---|---|---|---|
| free-512m-0.1cpu-1w | 512 MB / 0.1 / 1 | no | 21.1 | 21.4 (15.5 startup, 5.6 model) | 346 / 202 | 101.0 / 191.8 |
| 512m-1cpu-1w | 512 MB / 1 / 1 | no | 1.0 | 1.4 | 346 / 202 | 5.4 / 6.1 |
| 512m-1cpu-2w | 512 MB / 1 / 2 | **yes** (202 worker-death log lines) | 87.9 | 1.9 | 512 (limit) / 280 | 3.8 / 51.2 |
| 1g-1cpu-1w | 1 GB / 1 / 1 | no | 1.0 | 1.4 | 346 / 202 | 5.6 / 6.3 |
| 1g-1cpu-2w | 1 GB / 1 / 2 | no | 2.6 | 2.3 | 715 / 429 | 5.4 / 6.4 |
| 2g-1cpu-2w | 2 GB / 1 / 2 | no | 2.5 | 2.2 | 717 / 430 | 5.6 / 6.1 |
| 2g-2cpu-2w | 2 GB / 2 / 2 | no | 1.5 | 1.3 | 715 / 429 | 5.3 / 6.2 |

How to read the table:
- "Memory peak" and "at rest" are the container's total memory use (cgroup `memory.peak` and `memory.current`), so they include file cache.
- With two workers in 512 MB, the container did eventually answer, but only because the worker killed for running out of memory kept being restarted. Those latencies come from the surviving worker.
- At 0.1 CPU, each step is about 13–20× slower: startup, model load and inference.

## 4. Host results

| | Render free | Railway trial |
|---|---|---|
| Card asked for (D-010) | **no** (reported by the owner) | **no** (reported by the owner) |
| Plan terms | free; sleeps after 15 min idle (Render FAQ); 750 instance-hours a month per workspace (third-party summaries, verify on Render's pricing page) | 30 days or $5.00 (reported by the owner) |
| Region | Singapore | Southeast Asia (Singapore), 1 replica |
| Limits the container reports | 512 MiB memory, 0.15 CPU quota (8 CPUs visible) | 954 MiB memory, no CPU quota (2 CPUs) |
| Docker build from the repo | yes. The first deploy failed until the Dockerfile path was set; each later deploy took about 1 min from start to Live (reported by the owner). | yes, via `railway up`. Build and deploy time not recorded. |
| Process start → ready, after deploy | 11.2 s (7.6 s startup, 3.5 s model) | 3.2 s (2.5 s startup, 0.66 s model) |
| Memory, one worker (peak / at rest) | process peak 380 MiB; container 348 / 209 MiB | process peak 371 MiB; container 383 / 216 MiB |
| Memory, two workers | not tested (512 MiB ran out of memory locally) | container 804 / 548 MiB of 954 MiB; both workers stayed up, 0 of 100 requests failed |
| Warm inference, server p50 / p95 | 7.3 / 10.8 ms | one worker 8.7 / 16.5 ms · two workers 8.4 / 15.8 ms |
| Warm, client p50 / p95 | 346 / 511 ms | one worker 279 / 1,278 ms (a few outliers) · two workers 278 / 404 ms |
| Sleep after idle | **yes.** After 20 min idle, the process had restarted (uptime 15 s). | **none seen in about 18 idle minutes.** The planned 20-minute test was cut short because a `WEB_CONCURRENCY` change restarted the service. |
| Wake time | **23.4 s** to ready (22.5 s to first HTTP answer). Inside the container, 14.8 s (9.2 s startup, 5.4 s model). The other ~8 s is Render starting the instance. | not applicable (no sleep seen) |
| Memory during wake | **the container reached the 512 MiB limit** (process 377 MiB; the rest file cache). Nothing was killed. | — |
| Private networking | not tested | not tested |
| Secrets store | env vars in the dashboard (used) | service variables (used) |
| Health checks | `/healthz` set as the health check path | not configured |
| Memory metrics in the dashboard | not available on the free plan (reported by the owner) | not checked |

### Excluded without deploying

| Provider | Reason |
|---|---|
| Hugging Face Spaces | Docker Spaces on the free CPU tier now need a PRO, Team or Enterprise subscription (HTTP 402) |
| Fly.io | without a card, machines stop after 5 min of runtime; a card is needed to go further |
| Koyeb | sources disagree on whether a card is needed; free instance is 512 MB in Frankfurt or Washington only. Not tried; the owner chose Railway. |
| Google Cloud Run, Azure Container Apps, Oracle Cloud | billing account with a card required |

## 5. ADR-0021 criteria

| Criterion | ADR / INTEGRATIONS target | Render free | Railway trial |
|---|---|---|---|
| Memory headroom | ≥ 4 GB (ADR-0021) / ≥ 2 GB (OQ-09) | ✗ 512 MiB. One worker fits, with no headroom during wake; two workers run out of memory. | ✗ 954 MiB. Two workers fit with about 150 MiB spare. |
| Cold start | acceptable with warm-up UX (A-14) | 23.4 s wake; 11.2 s start → ready after deploy | 3.2 s start → ready |
| Sleep behaviour | no forced sleep, or an acceptable cold start | sleeps after idle (confirmed at 20 min) | none seen in about 18 min |
| Private networking | Gateway ↔ ML private | not tested | not tested |
| Region near India | Mumbai or nearest | Singapore | Singapore |
| Cost / no card | ₹0, no card (D-010) | ✓ ₹0, no card. 750 h a month per workspace is shared by every free service. | ✗ as a lasting host (30 days or $5); ✓ no card for the trial |
| Docker, secrets, health checks | required | ✓ / ✓ / ✓ | ✓ / ✓ / not configured |

Neither host meets the memory target. Render is the only lasting ₹0, no-card option found, so the T-HUM-003 decision is about how to fit within it, or about changing a constraint.

## 6. Options for T-HUM-003

| Option | What it means | Fits the measurements? | Trade-offs |
|---|---|---|---|
| **A. Lighter ML profile on Render free** | Hosted ML runs trees + rules only (XGBoost, Gradient Boosting, static rules), with CodeBERT off or replaced by a much smaller model, in one worker at 512 MiB | Likely, but not yet proven. One worker with a 150 MB model already reaches 512 MiB during wake. Dropping that model frees at most ~150 MiB plus page cache, which the real tree, tree-sitter and rule libraries then use. Needs one more measurement with the real libraries. | Changes the product's three-model claim for the hosted version (needs an ADR and a PRD note). The 23 s wake needs the SCALABILITY §7 warm-up UX. Render's 750 h a month is shared with the Gateway (and Worker), so services must sleep when idle. |
| **B. ML runs locally only (demo deployments)** | Web and Gateway hosted; ML (the full model set) runs on the owner's machine via Docker Compose for demos; the hosted Gateway uses its in-process fallback rules (T-GW-004) | ✓ The full stack runs locally in the 1–2 GB profiles | No always-available hosted ML, which weakens beta testing (T-REL-003) and the public demo. The Gateway's fallback rules become the hosted analyzer. |
| **C. Revisit D-010** | Allow a card for one provider to get ≥ 2 GB (for example a small paid or always-on tier, or HF PRO for 16 GB Spaces) | ✓ Two workers fit in 1 GB; 2 GB leaves room for the real libraries | Breaks the ₹0, no-card decision. Monthly cost and card risk; needs the owner to amend D-010 and C-BUD-01. |

**Recommendation: A, with one gate.** It is the only option that keeps D-010 and still gives an always-reachable hosted analyzer. The gate:
- Before accepting ADR-0021, re-run this spike with the real ML dependencies (XGBoost, scikit-learn, tree-sitter, rules) and no CodeBERT, in the local `free-512m-0.1cpu-1w` profile.
- Accept only if the container's total memory peak stays under about 450 MiB during start and wake.
- If it doesn't, fall back to B for R1 and reconsider C before the beta.

This is a recommendation; the decision is the owner's (T-HUM-003).

## 7. Follow-ups

- **Doc conflict to resolve in T-HUM-003.** ML memory targets disagree: ADR-0021 and INTEGRATIONS §6 say ≥ 4 GB, OQ-09 says ≥ 2 GB, DOCKER_ARCHITECTURE starts ML at 3 GB, and ML_ARCHITECTURE §93 says < 2 GB. The chosen option should set one figure.
- **Not tested here:** private networking (Gateway ↔ ML) on either host; Railway's build and deploy time; a clean ≥ 20-minute Railway idle test; Railway health checks.
- **Render's 750 h a month per workspace** (third-party summaries; verify) covers every free service together, so a Gateway, a Worker and ML running all the time would exceed it.
- **Reproduce:** run `docker build -f infra/spikes/ml-host/Dockerfile -t cs-ml-spike:local .`, then `infra/spikes/ml-host/run_local.sh`. Use `python3 infra/spikes/ml-host/measure.py {boot|warm|wake} --url … --label …` against a deployed service.

## Sources (provider terms, checked 2026-12-17)

- [Manage your Space, Hugging Face](https://huggingface.co/docs/huggingface_hub/en/guides/manage-spaces)
- [Spaces Overview, Hugging Face](https://huggingface.co/docs/hub/spaces-overview)
- [Render FAQ](https://render.com/docs/faq)
- [Render: do apps sleep](https://render.com/articles/do-render-apps-sleep-or-have-cold-starts)
- [Render: your first deploy](https://render.com/docs/your-first-deploy)
- [Koyeb instances](https://www.koyeb.com/docs/reference/instances)
- [Fly.io free plan](https://docs.fly.io/about/free-plan)
