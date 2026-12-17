# Spike T-INF-005: container host for the ML service

| Field | Value |
|---|---|
| Task | T-INF-005 (DA-INFRA) · feeds T-HUM-003 (owner chooses the host, accepts or amends [ADR-0021](../../architecture/ADR/0021-hosting-topology.md)) |
| Date | 2026-12-17 |
| Questions | OQ-09 (backend host), A-13 (free tiers suffice), A-14 (cold starts acceptable) |
| Constraint | [D-010](../DECISIONS.md): ₹0 per month, **no card on any provider** |
| Code and raw data | [`infra/spikes/ml-host/`](../../../infra/spikes/ml-host/) · results in `results/*.jsonl` |
| Host services | Deleted by the owner on 2026-12-17 after measuring (owner-reported) |

Each value carries its source: **measured** (in `results/*.jsonl`), **owner-reported**, **provider docs** (linked in Sources), or **not measured**. MiB = 2²⁰ bytes.

## 1. Summary

- **No ₹0, no-card host meets ADR-0021 as written.**
  - ADR-0021 and INTEGRATIONS §6 ask for ≥ 4 GB RAM for ML, and OQ-09 asks for ≥ 2 GB.
  - Excluded by provider docs: Hugging Face Docker Spaces need a paid subscription; Cloud Run and Oracle need a card.
  - The no-card options found were 512 MiB (Render free) and a time-limited 1 GB trial (Railway: 30 days or $5).
- **One worker fits in 512 MiB, with almost nothing to spare.** This is the ML skeleton + ONNX Runtime + a dummy 150 MB model.
  - Measured: process peak 362–380 MiB; container total peak 344–383 MiB.
  - On Render, the container total (process plus file cache) reached the 512 MiB limit while waking from sleep. No out-of-memory counters were recorded on the hosts, so a kill can't be ruled out.
  - The real libraries (XGBoost, scikit-learn, tree-sitter, rules) are not included yet.
- **Two workers need about 716–804 MiB at peak.**
  - In 512 MiB: 183 out-of-memory kills (measured locally).
  - In 1 GB: they run, with about 308 MiB spare locally (1,024 MiB limit) and about 150 MiB on Railway (954 MiB limit).
- **Render free sleeps when idle.** Waking took 23.4 s (measured). At 0.15 CPU, startup inside the container alone took 11–15 s.
- **Render free can't receive private-network traffic** (provider docs). So on Render free, ML would have to be a public, JWT-protected URL, against ADR-0021 and DOCKER_ARCHITECTURE ("ML: private network only").
- **Railway:** started in 3.2 s; no sleep seen in about 18 idle minutes; private networking on by default (provider docs). Its trial can't be a lasting ₹0 host.
- **Options for T-HUM-003** are in §6. The recommendation is the lighter ML profile on Render free, behind two gates.

## 2. Method

**Image** (`infra/spikes/ml-host/Dockerfile`, 934 MB uncompressed, arm64; measured):
- the real `apps/ml` skeleton from its lockfile
- ONNX Runtime 1.32.0 and NumPy 2.5.5, hash-pinned and spike-only
- a seeded dummy ONNX model of 150.0 MB (143 MiB): one MatMul, 768 × 48,828 float32, standing in for the planned INT8 CodeBERT
- runs as non-root UID 10001; one Uvicorn worker per `WEB_CONCURRENCY`; ONNX Runtime set to 1 thread
- the bytecode for `app/` and `spike_app.py` is compiled at start (`PYTHONDONTWRITEBYTECODE=1`), which adds a little to the measured startup

**Probes** (spike-only; return no request data, environment values or secrets):
- `/spike/ready` returns 200 with the worker's pid once its model is loaded.
- `/spike/stats` returns memory from `/proc`, the container's cgroup v2 memory figures (current, peak, limit, plus `memory.events` oom and oom_kill), the CPU limit, and timings from process start.
- `/spike/infer` runs one inference on a fixed input.

**Measurement** (`measure.py`, with polls and deadlines rather than fixed sleeps):
- `boot` waits until N distinct workers have answered ready.
- `warm` runs N inferences and reports client and server p50 and p95. Percentiles are nearest-rank on the sorted samples.
- `wake` sends the first request after an idle period and checks whether the process had restarted. A restart fits sleep, but a crash, an out-of-memory kill or a redeploy look the same.
- Client latency includes the public internet path from the developer machine and a new TLS connection per request, so it overstates what Gateway → ML calls would see.

**Local runs (main evidence):**
- `run_local.sh` runs the image under Docker `--memory`/`--cpus` limits with no swap. It records Docker's out-of-memory flag, `memory.events`, and worker-death log lines.
- Docker Desktop on arm64 while the hosts run amd64: the CPU timings are indicative only; memory carries over closely.

**Hosts:**
- Render free and the Railway trial, both in Singapore.
- Deployed by the owner from checklists (Render: Public Git Repository; Railway: `railway up` from a clean `git archive` export).
- Each host used a throwaway service JWT key that the owner generated in their own shell.
- Measured by the agent from outside only; the agent never used the owner's host sessions.

**Changes after the host runs (from the review):**
- The probes now stay off unless `SPIKE_PROBES=1` is set, can require `SPIKE_TOKEN`, and limit inference to one call at a time.
- `memory.events` and the readiness check for every worker were added, and the local profiles were re-run.
- The host runs used the earlier probe code. The measured code paths (startup, model load, inference) are the same, but the host rows have no `memory.events` and only first-worker readiness.

**Limits of the method:**
- A dummy model is not the real model set. These figures are a **lower bound**, because XGBoost, scikit-learn, tree-sitter and the rules aren't in the image.
- Each scenario ran once. Treat the latencies as indicative, not as benchmarks.

## 3. Local results (Docker, arm64; measured 2026-12-17)

| Profile | Memory / CPU / workers | OOM kills (`memory.events`) | All workers ready (s) | Process start → ready, one worker (s) | Container peak / at rest (MiB) | Inference p50 / p95 (ms, server) |
|---|---|---|---|---|---|---|
| free-512m-0.1cpu-1w | 512 MiB / 0.1 / 1 | 0 | 18.9 | 20.0 (15.4 startup, 4.4 model) | 345 / 202 | 99.5 / 192.1 |
| render-like-512m-0.15cpu-1w | 512 MiB / 0.15 / 1 | 0 | 10.8 | 11.5 (9.3 startup, 2.1 model) | 344 / 202 | 91.2 / 100.5 |
| 512m-1cpu-1w | 512 MiB / 1 / 1 | 0 | 1.0 | 1.9 (1.8 startup, 0.12 model) | 345 / 201 | 5.2 / 6.4 |
| 512m-1cpu-2w | 512 MiB / 1 / 2 | **183** (Docker OOM flag set; 366 worker-death log lines) | 164.5 (first worker 98.9) | 2.5 ¹ | 512 (limit) / n/a ² | 3.8 / 50.9 ³ |
| 1g-1cpu-1w | 1 GiB / 1 / 1 | 0 | 1.0 | 2.0 | 344 / 201 | 5.5 / 6.3 |
| 1g-1cpu-2w | 1 GiB / 1 / 2 | 0 | 2.6 (first 2.5) | 2.8 | 716 / 430 | 5.0 / 6.5 |
| 2g-1cpu-2w | 2 GiB / 1 / 2 | 0 | 2.6 (first 2.5) | 2.8 | 717 / 430 | 5.4 / 6.2 |
| 2g-2cpu-2w | 2 GiB / 2 / 2 | 0 | 1.8 (first 1.5) | 2.0 | 716 / 430 | 5.4 / 6.9 |

How to read the table:
- **Container peak / at rest** is the container's total memory (cgroup `memory.peak` and `memory.current`), which includes file cache. The process's own peak (VmHWM) was 378–379 MiB in every profile.
- ¹ This comes from a worker that was restarted after an out-of-memory kill, not from the first boot.
- ² Not a resting state: workers were being killed and restarted. The value at boot was 248 MiB.
- ³ Probably from whichever worker survived. That's an inference, not a measurement.

**Slowdown on a small CPU share, compared with 1 CPU and one worker:**

| CPU share | Startup | Model load | Inference p50 |
|---|---|---|---|
| 0.1 CPU | 8.6× (15.4 / 1.8 s) | 37× (4.4 / 0.12 s) | 19× (99.5 / 5.2 ms) |
| 0.15 CPU | 5.2× | 18× | 18× |

## 4. Host results (Singapore; measured unless marked)

| | Render free | Railway trial |
|---|---|---|
| Card asked for (D-010) | **no** (owner-reported) | **no** (owner-reported) |
| Plan terms | Free instances sleep after 15 min idle; 750 free instance-hours a month per workspace; free web services suspend when the hours run out (provider docs) | 30 days or $5.00 (owner-reported) |
| Limits the container reports | 512 MiB memory, 0.15 CPU quota (8 CPUs visible) | 954 MiB memory, no CPU quota (2 CPUs) |
| Docker build from the repo | yes. The first deploy failed until the Dockerfile path was set; each later deploy took about 1 min from start to Live (owner-reported). | yes, via `railway up`. Build and deploy time not measured. |
| Process start → ready, after deploy | 11.2 s (7.6 s startup, 3.5 s model) | 3.2 s (2.5 s startup, 0.66 s model) |
| Memory, one worker | process peak 379.8 MiB; container peak 348 MiB, 209 MiB at rest | process peak 370.8 MiB; container peak 383 MiB, 216 MiB at rest |
| Memory, two workers | not tested (512 MiB ran out of memory locally) | container peak 804 MiB, 548 MiB at rest, limit 954 MiB. Process peaks 361.9 and 362.8 MiB. Both workers stayed up (same start time); 0 of 100 requests failed. |
| Warm inference, server p50 / p95 | 7.3 / 10.8 ms | one worker 8.7 / 16.5 ms · two workers 8.4 / 15.8 ms |
| Warm, client p50 / p95 / mean | 346 / 511 / 392 ms | one worker 279 / 1,278 / 347 ms · two workers 278 / 404 / 311 ms |
| Sleep after idle | **yes.** After 20 min idle, the process had restarted (uptime 15 s). | **none seen in about 18 idle minutes.** The planned 20-minute test was cut short because a `WEB_CONCURRENCY` change restarted the service. |
| Wake time | **23.4 s** to ready (22.5 s to first HTTP answer). Inside the container, 14.8 s (9.2 s startup, 5.4 s model). The other ~8 s is Render starting the instance. | not applicable (no sleep seen) |
| Memory during wake | **container peak reached the 512 MiB limit**; process peak 377.6 MiB. No out-of-memory counters were recorded on this run, so a kill can't be ruled out. | — |
| Private networking | **Free web services can send private-network requests but can't receive them** (provider docs) | Enabled by default for every project (`*.railway.internal`, encrypted mesh) (provider docs); not tested here |
| Secrets store | env vars in the dashboard (used) | service variables (used) |
| Health checks | `/healthz` set as the health check path (owner-reported) | not configured |
| Memory metrics in the dashboard | not available on the free plan (owner-reported) | not checked |

### Excluded without deploying

| Provider | Reason | Source |
|---|---|---|
| Hugging Face Spaces | Docker Spaces on the free CPU tier need a PRO, Team or Enterprise subscription; creating one otherwise fails with HTTP 402 | provider docs |
| Fly.io | without a card, machines stop after 5 min of runtime; adding a card unlocks more | provider docs |
| Koyeb | sources disagree on whether a card is needed; free instance 512 MB in Frankfurt or Washington only. Not tried; the owner chose Railway. | provider docs (instance size); third-party (card) |
| Google Cloud Run | the free tier needs a billing account with a payment method | provider docs |
| Oracle Cloud | most sign-ups need a credit card for verification | provider docs |
| Azure Container Apps | card required for the free account | third-party comparison only; not verified with Microsoft |

## 5. ADR-0021 criteria

| Criterion | ADR / INTEGRATIONS target | Render free | Railway trial |
|---|---|---|---|
| Memory headroom | ≥ 4 GB (ADR-0021) / ≥ 2 GB (OQ-09) | ✗ 512 MiB. One worker fits, with no headroom during wake; two workers run out of memory. | ✗ 954 MiB. Two workers fit with about 150 MiB spare. |
| Cold start | acceptable with warm-up UX (A-14) | 23.4 s wake; 11.2 s process start → ready after deploy | 3.2 s process start → ready |
| Sleep behaviour | no forced sleep, or an acceptable cold start | sleeps after idle (confirmed at 20 min) | none seen in about 18 min |
| Private networking | Gateway ↔ ML private; ML private-only (DOCKER_ARCHITECTURE) | ✗ a free service can't receive private traffic (provider docs), so ML would be public with JWT only | ✓ on by default (provider docs; not tested) |
| Region near India | Mumbai or nearest | Singapore | Singapore |
| Cost / no card | ₹0, no card (D-010) | ✓ ₹0, no card. 750 h a month per workspace is shared by every free service (provider docs). | ✗ as a lasting host (30 days or $5); ✓ no card for the trial |
| Docker, secrets, health checks | required | ✓ / ✓ / ✓ | ✓ / ✓ / not configured |

Neither host meets the memory target, and Render free also fails private networking. Render is the only lasting ₹0, no-card option found, so the T-HUM-003 decision is about how to fit within it, or about changing a constraint.

## 6. Options for T-HUM-003

| Option | What it means | Fits the measurements? | Trade-offs |
|---|---|---|---|
| **A. Lighter ML profile on Render free** | Hosted ML runs trees + rules only (XGBoost, Gradient Boosting, static rules), with CodeBERT off or replaced by a much smaller model, in one worker at 512 MiB | Likely on memory, not yet proven. One worker with a 143 MiB model already reaches the 512 MiB limit during wake. Dropping that model frees roughly its size plus file cache, which the real tree, tree-sitter and rule libraries then use. Needs one more measurement. | ML can't be private on Render free, so it becomes a public URL behind the service JWT (needs an ADR-0021 and SECURITY change). Changes the three-model claim for the hosted version (needs a PRD note). The 23 s wake needs the SCALABILITY §7 warm-up UX. 750 h a month is shared with the Gateway (and Worker), so services must sleep when idle. |
| **B. ML runs locally only (demo deployments)** | Web and Gateway hosted; ML (the full model set) runs on the owner's machine via Docker Compose for demos; the hosted Gateway uses its in-process fallback rules (T-GW-004) | ✓ The full stack runs locally in the 1–2 GB profiles | No always-available hosted ML, which weakens beta testing (T-REL-003) and the public demo. The Gateway's fallback rules become the hosted analyzer. |
| **C. Revisit D-010** | Allow a card for one provider to get ≥ 1–2 GB with private networking (for example a small paid tier, or HF PRO for 16 GB Spaces) | ✓ Two workers fit in 1 GB; 2 GB leaves room for the real libraries | Breaks the ₹0, no-card decision. Monthly cost and card risk; needs the owner to amend D-010 and C-BUD-01. |

**Recommendation: A, with two gates.** It is the only option that keeps D-010 and still gives an always-reachable hosted analyzer. Both gates must pass before ADR-0021 is accepted:

1. **Memory gate.** Re-run this spike with the real ML dependencies and no CodeBERT, in the local `render-like-512m-0.15cpu-1w` and `free-512m-0.1cpu-1w` profiles. Accept only if:
   - the container total peak stays under about 450 MiB during start and after the warm run, and
   - `memory.events` oom_kill stays at 0.
2. **Exposure gate.** The owner accepts that ML on Render free is a public, JWT-only endpoint rather than a private one, and amends ADR-0021, DOCKER_ARCHITECTURE and SECURITY to match. The alternative is choosing B or C.

If either gate fails, fall back to B for R1 and reconsider C before the beta. This is a recommendation; the decision is the owner's (T-HUM-003).

## 7. Follow-ups

- **Doc conflict to resolve in T-HUM-003.** ML memory targets disagree: ADR-0021 and INTEGRATIONS §6 say ≥ 4 GB, OQ-09 says ≥ 2 GB, DOCKER_ARCHITECTURE starts ML at 3 GB, and ML_ARCHITECTURE §93 says < 2 GB. The chosen option should set one figure.
- **Not measured here:**
  - private networking on either host (the docs are quoted instead)
  - Railway's build and deploy time
  - a clean 20-minute or longer Railway idle test
  - Railway health checks
  - out-of-memory counters on the hosts
- **The spike image is for measuring only.** Never deploy it beyond a measurement run, and for any re-run on a public host set `SPIKE_TOKEN`. It must not become the pattern for T-INF-003's image.
- **Owner housekeeping** (security review):
  - Confirm that both host services and their build caches are deleted.
  - If a throwaway key was ever typed on a command line, remove it from your shell history.
  - Never reuse those values for a real `ML_SERVICE_JWT_KEY`.
- **The root `.railwayignore`** used for the Railway upload was removed after the spike. A future Railway deploy needs its own ignore rules (T-INF-007).
- **Reproduce:**
  - Build: `docker build -f infra/spikes/ml-host/Dockerfile -t cs-ml-spike:local .`
  - Run the local profiles: `infra/spikes/ml-host/run_local.sh`
  - Against a host started with `SPIKE_PROBES=1` and `SPIKE_TOKEN`: `SPIKE_TOKEN=… python3 infra/spikes/ml-host/measure.py {boot|warm|wake} --url … --label …`

## Sources (provider docs, checked 2026-12-17)

- [Render: Private Network](https://render.com/docs/private-network)
- [Render: Deploy for Free](https://render.com/docs/free)
- [Render: do apps sleep](https://render.com/articles/do-render-apps-sleep-or-have-cold-starts)
- [Render FAQ](https://render.com/docs/faq)
- [Railway: Private Networking](https://docs.railway.com/networking/private-networking)
- [Hugging Face: Manage your Space](https://huggingface.co/docs/huggingface_hub/en/guides/manage-spaces)
- [Hugging Face: Spaces Overview](https://huggingface.co/docs/hub/spaces-overview)
- [Fly.io free plan](https://docs.fly.io/about/free-plan)
- [Koyeb instances](https://www.koyeb.com/docs/reference/instances)
- [Google Cloud free program](https://docs.cloud.google.com/free/docs/free-cloud-features)
- [Google Cloud free trial FAQ](https://cloud.google.com/signup-faqs)
- [Oracle: Sign up for the free promotion](https://docs.oracle.com/en-us/iaas/Content/GSG/Tasks/signingup_topic-Sign_Up_for_Free_Oracle_Cloud_Promotion.htm)
- Third-party (Azure card requirement only): [Free Cloud Hosting 2026, SnapDeploy](https://snapdeploy.dev/blog/free-cloud-deployment-platforms-2026-comparison)
