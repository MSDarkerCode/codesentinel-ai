## Handoff: T-HUM-003 Choose container host from spike; accept or amend ADR-0021
- **From:** HU-OWNER decision, recorded by DA-LEAD (session 2026-12-17) → **To:** DA-INFRA (T-INF-006, T-INF-007), DA-ML (memory gate), DA-LEAD (proposed tasks)
- **Status:** done (pending owner PR review and squash-merge)
- **Branch / PR:** owner/T-HUM-003 · stacked on task/T-INF-005-hosting-spike-deploy-ml-hello-container- (the spike report is not on `main` yet)

### What was done
- Recorded D-012 in `docs/delivery/DECISIONS.md` (option A, Render free Singapore; lite hosted ML, full ensemble local; D-010 unchanged).
- `docs/architecture/ADR/0021-hosting-topology.md`: rewritten to the decision; status *Accepted, pending the memory gate*; CodeBERT excluded on the host for memory and latency; fallback to option B if the gate fails. ADR index row updated.
- Unified the ML memory figures (hosted lite: container peak ≤ 450 MiB in 512 MiB, 1 worker; local full: ≤ 2 GB) in ADR-0021, `INTEGRATIONS.md` §6, `OPEN_QUESTIONS.md` (OQ-09 set to Decided, decision log row) and `DOCKER_ARCHITECTURE.md` §5 and `ML_ARCHITECTURE.md` §3.1.
- Recorded the exposure gate: hosted ML is public behind the short-lived service JWT (`aud`/`iss`), only `/healthz` and `/readyz` unauthenticated: `SECURITY.md` §6, `DOCKER_ARCHITECTURE.md`.
- Checked two Render free constraints against provider docs (render.com/docs/free, /docs/background-workers, /docs/faq, read 2026-12-17) and recorded them as ADR-0021 consequences (see below).

### Evidence
- Render facts (quoted from the docs): free types are web services, static sites, Postgres and Key Value; "Other service types don't support Free instances" (background workers are not free). "750 Free instance hours to each workspace per calendar month"; spun-down services use no hours; all free web services are suspended when hours run out; spin-down after 15 minutes without inbound traffic (HTTP requests and WebSocket messages); free web services cannot receive private-network traffic.
- Not found in the docs, so unverified: whether a Dockerfile deploy is allowed on a free web service; whether provider health checks count as inbound traffic; whether outbound requests keep a service awake.
- Docs-only change; `tools/dev/verify.sh` result is in the PR.

### Interfaces produced or changed
- None in code or contracts. Docs amended as listed above.

### Decisions made (and why)
- Owner decision (D-012), copied from the owner's message. Nothing here was decided by an agent.
- The ADR index row and the DECISIONS §4 ADR summary were updated to match the ADR status; both are mechanical.

### Known issues / limitations
- **Two ML models on the host.** The PRD, ML docs and any user-facing copy that claim three models on the hosted version need a "lite on host" note.
- **Other docs still say "ML private".** The owner approved amending ADR-0021, DOCKER_ARCHITECTURE, SECURITY, INTEGRATIONS §6, OQ-09 and ML_ARCHITECTURE. These were not edited, so they now disagree with ADR-0021: `ARCHITECTURE.md`, `API_CONTRACTS.md`, `DATA_FLOW.md`, `TECH_STACK.md`, `AUTHENTICATION.md`, `ADR/0003`, `SERVICE_COMMUNICATION.md`, `MODEL_SERVING.md`, `THREAT_MODEL.md`, `UNTRUSTED_CODE_HANDLING.md`, `DEPLOYMENT.md` (`<host-cli>` placeholders), and `SCALABILITY §7`. ADR-0003 is an ADR, so it needs an owner-led change.
- ADR-0021 is not plain *Accepted* until the memory gate passes.

### Next steps
1. DA-ML with DA-INFRA: run the memory gate (task proposed below).
2. Next: T-INF-009 and T-DOC-002 (S2) are ready once this merges.
3. Owner: review and squash-merge T-INF-005 first, then this PR (retarget it to `main`).

### Watch out for
- Keep `WEB_CONCURRENCY=1` on any 512 MiB host: two workers gave 183 out-of-memory kills in the spike.
- No uptime pings on Render services (shared 750 free hours; services must sleep when idle). `DEPLOYMENT.md` and `OBSERVABILITY` uptime probes (`/`, `api.<domain>/readyz`) must not run on a schedule against Render free.
- Gateway and ML can both be asleep: a request may wait for two wake-ups (≈ 23 s each measured for one service).
- Free web services restart at any time and have no persistent disk.

### New tasks (added to tasks.json at the owner's request)
T-INF-008 memory gate (S5; blocks T-INF-007) · T-INF-009 Worker hosting ADR (S2; blocks T-INF-007 and T-WRK-001) · T-INF-010 free-hours and sleep policy (S3) · T-DOC-002 spec alignment (S2). Details below.
1. **ML memory gate re-run (lite profile, real libraries).** Re-run T-INF-005 in the `render-like-512m-0.15cpu-1w` and `free-512m-0.1cpu-1w` profiles with the real ML dependencies and no CodeBERT; pass = container peak ≤ 450 MiB at start and after the warm run, `oom_kill` = 0. Also check in the Render dashboard that a Dockerfile deploy works on a free web service. Decides whether ADR-0021 becomes *Accepted* or falls back to B. · DA-ML with DA-INFRA · before T-INF-007.
2. **Worker hosting on Render free** (Render free has no background workers). Options for the owner, none decided: (a) run the worker loop inside the Gateway process (breaks the "separate process" rule in AGENTS §4 and risks losing jobs on sleep or restart); (b) run it as a second free web service with a health endpoint (uses shared hours, cannot be woken by the queue); (c) run only short jobs in the Gateway and defer > 15 s jobs to the local full stack. Needs an ADR proposal. · DA-INFRA / DA-GW · before T-INF-007.
3. **Free-hours and sleep policy.** Check how Gateway + ML sleep and wake together under the 750 shared hours, the chained wake-up UX (SCALABILITY §7, A-14), and which uptime probes are allowed (no scheduled pings, so adjust DEPLOYMENT and T-OBS tasks). Verify whether Render health checks count as inbound traffic. · DA-INFRA / DA-WEB.
4. **Align the remaining specs with ADR-0021** (list under Known issues), plus a PRD/ML-docs "lite on host" note. · DA-LEAD with owner approval for requirement docs and ADR-0003.
