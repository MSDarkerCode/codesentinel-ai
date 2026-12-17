## Handoff: T-INF-005 Hosting spike: deploy ML hello-container with a dummy 150 MB model to 2 candidate hosts; measure RAM, cold start, sleep
- **From:** DA-INFRA (session 2026-12-17) → **To:** HU-OWNER (T-HUM-003 hosting decision), DA-INFRA (T-INF-003, T-INF-007), DA-ML (memory gate re-run)
- **Status:** done (pending owner PR review and squash-merge)
- **Branch / PR:** task/T-INF-005-hosting-spike-deploy-ml-hello-container- · PR to be opened

### What was done
- `docs/delivery/spikes/T-INF-005-hosting.md`: the spike report. It covers method, local results, host results, an ADR-0021 criteria table, options A–D for T-HUM-003 with a recommendation (not a decision), follow-ups and provider sources. (Owner-approved DA-LEAD path.)
- `infra/spikes/ml-host/`: spike-only tooling, never a pattern for T-INF-003.
  - `Dockerfile` and `Dockerfile.dockerignore`: a two-stage build with a digest-pinned base, non-root user (UID 10001), and uv removed after install. Secret file patterns are excluded from the build context.
  - `make_model.py`: builds a deterministic 150.0 MB (143 MiB) dummy ONNX model.
  - `spike_app.py`: wraps the real `apps/ml` app. The `/spike/*` probes load only with `SPIKE_PROBES=1`, take an optional `SPIKE_TOKEN` header and allow one inference at a time per worker. Memory is read from cgroup v2 and `/proc`, including `memory.events` out-of-memory counters.
  - `measure.py`: stdlib-only measuring client with `boot`, `warm` and `wake` modes and `--workers N`.
  - `run_local.sh`: eight constrained Docker profiles (512 MB–2 GB, 0.1–2 CPU, 1–2 workers). The key and token are passed by environment name only.
  - `requirements*.in/.txt`: hash-pinned with `--exclude-newer`. Licences are MIT, Apache-2.0 and BSD.
  - `README.md`.
- `infra/spikes/ml-host/results/{local,render,railway}.jsonl`: the raw measurements. They contain no URLs or tokens.
- `.railwayignore` was added for the Railway upload, then removed after the spike.

### Evidence
- `tools/dev/verify.sh full`:
  - passed: task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract secrets
  - failed: none
  - skipped: ml:golden (no tests/golden)
- Spike tooling: Ruff, strict mypy on `measure.py`, and shellcheck on `run_local.sh` are clean.
- Image smoke test:
  - probes off → 404; `/healthz` 200
  - wrong or missing token → 404
  - 20 simultaneous inferences → 2 × 200 and 18 × 429
  - `/v1` without the JWT → 401
- Acceptance "Report compares hosts on the ADR-0021 criteria": report §5 compares Render free, Railway trial and the local profiles on each criterion. The ones marked "from provider docs" were not measured; the rest were.
- `/review`: the code reviewer and security reviewer found no blockers, and every should-fix item was addressed (commit `cdd47f4`).

### Interfaces produced or changed
- None for the services. The spike env vars `SPIKE_PROBES`, `SPIKE_TOKEN`, `SPIKE_MODEL_PATH` and `SPIKE_ORT_THREADS` live only in the spike image, so they are not in `.env.example`.
- The results files use a JSONL row format, documented by `measure.py` and `run_local.sh`.

### Decisions made (and why)
- **Hosts that need no card, measured as they are:** Render free (512 MiB, 0.15 CPU) and Railway's trial (1 GB, 2 vCPU). D-010 rules out any provider that asks for a card. Owner-approved.
- **Local constrained Docker runs are the main evidence.** They can be repeated and controlled. The hosts confirm them: the Render-like profile reached ready in 11.5 s from process start, against 11.2 s measured on Render.
- **The probes are off by default and token-gated.** The hosts were public, and the probes expose memory figures and a CPU-heavy endpoint.

### Known issues / limitations
- Not measured:
  - private networking (provider docs are quoted instead)
  - Railway's build and deploy time
  - a clean Railway idle test of 20 minutes or longer (only about 18 minutes; a worker-count change interrupted it)
  - out-of-memory counters on the hosts (host runs used probe code from before `memory.events` was added)
- The dummy model only stands in for a model's memory and compute. Real CodeBERT and tree-model memory is still unmeasured.
- Doc conflict on ML memory: ADR-0021 and INTEGRATIONS §6 say ≥ 4 GB, OQ-09 says ≥ 2 GB, DOCKER_ARCHITECTURE says 3 GB, and ML_ARCHITECTURE says < 2 GB. Not edited here; T-HUM-003 should settle one figure.

### Next steps
1. HU-OWNER: do the housekeeping in report §7:
   - confirm both host services and their build caches are deleted
   - remove any throwaway key from shell history
   - never reuse those values
2. HU-OWNER: decide T-HUM-003 using report §6. The recommendation is option A, a lighter ML profile on Render free, subject to two gates:
   - Memory gate: with the real ML libraries and no CodeBERT, the container peak stays under about 450 MiB with 0 out-of-memory kills in the Render-like profile.
   - Exposure gate: you accept ML as a public, JWT-only endpoint and amend ADR-0021, DOCKER_ARCHITECTURE and SECURITY to match.
   
   If either gate fails, fall back to B (ML runs only locally or in a demo) for R1, then reconsider C (revisit D-010).
3. After the decision, amend the conflicting memory figures (an owner-led ADR or doc change).

### Watch out for
- Two uvicorn workers do not fit in 512 MB: 183 out-of-memory kills locally. Keep `WEB_CONCURRENCY=1` on any 512 MiB host.
- At 0.1–0.15 CPU, startup is 5–37× slower than at 1 CPU, depending on the step. A wake-up after sleep took 23.4 s on Render.
- Render free web services cannot receive private-network traffic.
- Never deploy the spike image beyond a measurement run, and always set `SPIKE_TOKEN` on a public host.
- A Railway upload needs its own ignore rules (T-INF-007). Upload from a clean `git archive` export: the root `.gitignore` re-includes `.env.example` files.

### Proposed new tasks (out of scope here)
- ML memory gate re-run: run the Render-like and free profiles again with the real ML libraries, trees and rules only · it decides whether option A is viable · DA-ML with DA-INFRA
- Settle the ML memory figure across ADR-0021, OQ-09, DOCKER_ARCHITECTURE and ML_ARCHITECTURE · the specs disagree · HU-OWNER / DA-LEAD
