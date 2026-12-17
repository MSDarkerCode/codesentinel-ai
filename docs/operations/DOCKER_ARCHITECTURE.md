# Docker Architecture: Container Structure

| Field | Value |
|---|---|
| Document ID | OPS-03 |
| Version | 1.0 (Draft) |
| Owner | DA-INFRA |
| Date | 2026-12-16 |
| Related | [DEPLOYMENT](DEPLOYMENT.md) · [ENVIRONMENT_CONFIGURATION](ENVIRONMENT_CONFIGURATION.md) · [MODEL_SERVING §9](../ml/MODEL_SERVING.md) (ML image) · [SECURITY §6](../architecture/SECURITY.md) · [CODE_EXECUTION_SANDBOX](../security/CODE_EXECUTION_SANDBOX.md) · ADR-0021 |

---

## 1. Images

| Image | Source | Base | Runs | Ports | Size target |
|---|---|---|---|---|---|
| `codesentinel-gateway` | `apps/gateway/Dockerfile` | `node:26.15.0-slim` | API (`node dist/main.js`) **and** Worker (`node dist/worker.js`, from T-WRK-001): same image, different command | 8080 (API), 9464 (metrics, from T-OBS-001) | ≤ 250 MB (**not met**: the base image alone is 390 MB; measured 408 MB in T-INF-003) |
| `codesentinel-ml` | `apps/ml/Dockerfile` | `python:3.13.18-slim` | uvicorn API, one process (Gunicorn is not a dependency yet); `ml-explain` with alternate command later | 8000, 9464 (metrics, from T-OBS-001) | ≤ 2.5 GB (models + torch for explain); skeleton without models: 228 MB |
| Web | Not containerized in prod (Vercel); `apps/web/Dockerfile` for local/Compose only | `node:26.15.0-slim` | `next start` | 3000 | — (measured 1.06 GB, of which 390 MB is the base image) |

The ML image bakes in the verified model set (`MODEL_SET` build arg, added in T-MLS-004); models are **never** downloaded at runtime (MODEL_REGISTRY §5). The build context for every image is the repository root (the `.dockerignore` there applies to all of them).

## 2. Dockerfiles (multi-stage)

`apps/gateway/Dockerfile`, `apps/ml/Dockerfile` and `apps/web/Dockerfile` are authoritative; this section only records the shape.

| Image | Stages | Notes |
|---|---|---|
| Gateway | `base` (Node + pnpm) → `deps` (`pnpm install --frozen-lockfile --filter gateway...`) → `build` (`pnpm --filter gateway build`, then `pnpm --filter gateway deploy --prod /out`) → `runtime` (copies only `dist`, `node_modules`, `package.json`) | pnpm is installed with `npm install --global pnpm@<version from package.json>`: Node 25+ no longer bundles Corepack. `GIT_SHA` and `BUILT_AT` build args become environment variables (defaults mark a local build; the Gateway refuses empty values) |
| ML | `uv` (pinned uv image) → `build` (`uv sync --frozen --no-dev --no-install-project`, copy `app/`) → `runtime` (copies `.venv` and `app/`) | Starts `uvicorn app.main:app` on 8000 with `--no-access-log`; the app writes its own JSON request lines |
| Web | `base` → `deps` → `build` (`pnpm --filter web build`, then `pnpm --filter web deploy --prod /out`) → `runtime` (copies `node_modules`, `.next`, `package.json`) | `next/font/google` downloads fonts at build time, so the build needs network access |

Common to all three: non-root UID 10001, a `HEALTHCHECK` on liveness (a one-line `node -e` or `python -c` request, no extra files in the image), `--start-interval=1s` so Compose's `--wait` returns as soon as the service is up.

## 3. Image Rules

| Rule | Detail |
|---|---|
| DK-1 | Multi-stage; runtime stage has no compilers, package managers' caches or source maps (source maps uploaded separately if used) |
| DK-2 | Run as non-root UID 10001; read-only root filesystem where the host supports it; writable `/tmp` only |
| DK-3 | Base and service images are pinned by full version (for example `node:26.15.0-slim`, `mongo:8.0.40`), never `:latest`. CI adds digests (`node:26.15.0-slim@sha256:…`), refreshed by Renovate |
| DK-4 | No secrets in build args, layers or labels; Trivy secret scan on each image |
| DK-5 | Labels: `org.opencontainers.image.revision` (git SHA), `…source`, `codesentinel.model_set` (ML) |
| DK-6 | Tags: `<git-sha>` (immutable) and `<env>-latest` (moving pointer); deploys reference the SHA tag |
| DK-7 | The root `.dockerignore` excludes `**/.env*` (except `.env.example`), `node_modules`, `.git`, `ml-research/`, `docs/`, tests. No image contains an `.env*` file; `infra/scripts/smoke.sh` checks this |
| DK-8 | Healthcheck uses liveness (`/healthz`), not readiness |
| DK-9 | Graceful shutdown: SIGTERM handled; 25 s drain (BACKEND_ARCHITECTURE §5.2) |

## 4. Local Compose (`infra/docker-compose.yml`)

| Service | Image | Depends on | Notes |
|---|---|---|---|
| `mongo` | `mongo:8.0.40` | — | Replica set `rs0` (transactions need it), initiated by the healthcheck; volume `mongo-data`; no auth yet (per-service users come with T-DB-001) |
| `redis` | `redis:8.6.10` | — | `--maxmemory 256mb --maxmemory-policy noeviction` (prod parity) |
| `ml` | build `apps/ml` | — | Reads `ML_SERVICE_JWT_KEY` from the root `.env`. `MODEL_DIR=/models` is added with the model set (T-MLS-004) |
| `gateway` | build `apps/gateway` | mongo, redis, ml (healthy) | `ML_URL=http://ml:8000`; reads the root `.env` |
| `worker` | same image as gateway, `command: node dist/worker.js` | gateway | **Not in the file yet**: arrives with the worker process in T-WRK-001 |
| `web` | build `apps/web` (optional; usually `pnpm dev` on host) | gateway | No secrets; no `.env*` in the image |
| `otel-collector` | `otel/opentelemetry-collector-contrib:0.167.0` | — | Profile `obs` only; logs received OTLP to stdout until a backend is chosen |

"Healthy" locally means **liveness** (`/healthz`, Mongo PRIMARY, Redis PING). The Gateway's `/readyz` is 200 once its Mongo and Redis checks pass (T-DB-001, T-DB-002; ML down keeps it ready in degraded mode, and the ML check arrives with T-GW-004); the ML service's own `/readyz` stays 503 until its model set is baked in (T-MLS-004). App containers run read-only with all capabilities dropped; host ports bind to `127.0.0.1` and can be moved with `WEB_PORT`, `GATEWAY_PORT`, `ML_PORT`, `MONGO_PORT`, `REDIS_PORT`.

Networks: `public` (web, gateway) and `internal` (gateway, ml, mongo, redis, and the worker later); ML, Mongo and Redis are not reachable from the Web container (`infra/scripts/smoke.sh` checks this). In production the hosted lite ML is public behind the service JWT because Render free cannot receive private-network traffic (ADR-0021).

## 5. Production Topology

| Process | Where | Exposure |
|---|---|---|
| Web | Vercel | Public |
| Gateway API | Render free web service `gateway` (Singapore) | Public (HTTPS) |
| Worker | Open: Render free has no background workers (proposed task, ADR-0021) | None (private) |
| ML, **lite profile** (no CodeBERT, no `ml-explain`) | Render free web service `ml` (Singapore), `WEB_CONCURRENCY=1` | **Public HTTPS, service JWT required** (short-lived, `aud`/`iss` checked); only `/healthz` and `/readyz` are unauthenticated (ADR-0021) |
| ML, **full profile** (+ `ml-explain`) | Local Docker Compose only | `internal` network only |
| MongoDB | Atlas | IP access list + TLS |
| Redis | Managed Redis | TLS + ACL |

Resource starting points (tuned by L1–L3): gateway 0.5 vCPU / 512 MB; worker 0.5 vCPU / 512 MB; ml **lite** (hosted, Render free) 0.1–0.15 vCPU / 512 MiB with container peak ≤ 450 MiB; ml **full** (local) 2 vCPU / ≤ 2 GB.

## 6. Commands

| Task | Command |
|---|---|
| Create the local `.env` (never overwrites; key not printed; mode 600) | `infra/scripts/init-env.sh` |
| Build images locally | `docker build -f apps/gateway/Dockerfile -t codesentinel-gateway:local .` · `docker build -f apps/ml/Dockerfile -t codesentinel-ml:local .` · `docker build -f apps/web/Dockerfile -t codesentinel-web:local .` (all from the repository root; `MODEL_SET` build arg arrives with T-MLS-004) |
| Start stack | `docker compose -f infra/docker-compose.yml up -d --wait` (add `--profile obs` for the collector) |
| Fresh-clone check (own project `cs-smoke`, own ports, cleans up) | `infra/scripts/smoke.sh` (`--working-tree` for uncommitted changes, `--cold` for a no-cache build) |
| Get an ML service token for the OpenAPI document | `docker compose -f infra/docker-compose.yml exec ml python -m app.core.security --dev-token`, then `GET http://127.0.0.1:8000/v1/openapi.json` with `Authorization: Bearer <token>` |
| Logs | `docker compose -f infra/docker-compose.yml logs -f gateway ml` |
| Scan image | `trivy image --scanners vuln,secret codesentinel-gateway:local` |
| Image size check | `docker image inspect codesentinel-ml:local --format '{{.Size}}'` |
| Stop and wipe volumes | `docker compose -f infra/docker-compose.yml down -v` |
