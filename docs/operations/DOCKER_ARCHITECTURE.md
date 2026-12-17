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
| `codesentinel-gateway` | `apps/gateway/Dockerfile` | `node:26-slim` | API (`node dist/server.js`) **and** Worker (`node dist/worker.js`): same image, different command | 8080 (API), 9464 (metrics) | ≤ 250 MB |
| `codesentinel-ml` | `apps/ml/Dockerfile` | `python:3.13-slim` | Gunicorn API; `ml-explain` with alternate command | 8000, 9464 | ≤ 2.5 GB (models + torch for explain) |
| Web | Not containerized in prod (Vercel); `apps/web/Dockerfile` for local/Compose only | `node:26-slim` | `next start` | 3000 | — |

The ML image bakes in the verified model set (`MODEL_SET` build arg); models are **never** downloaded at runtime (MODEL_REGISTRY §5).

## 2. Gateway Dockerfile (multi-stage)

```dockerfile
# apps/gateway/Dockerfile
FROM node:26-slim AS deps
WORKDIR /repo
RUN corepack enable
COPY pnpm-lock.yaml pnpm-workspace.yaml package.json ./
COPY apps/gateway/package.json apps/gateway/
COPY packages ./packages
RUN pnpm install --frozen-lockfile --filter gateway...

FROM deps AS build
COPY apps/gateway apps/gateway
RUN pnpm --filter gateway build && pnpm --filter gateway deploy --prod /out

FROM node:26-slim AS runtime
ENV NODE_ENV=production
RUN useradd -r -u 10001 app
WORKDIR /srv
COPY --from=build --chown=app /out ./
USER 10001
EXPOSE 8080 9464
HEALTHCHECK --interval=30s --timeout=3s CMD node dist/healthcheck.js || exit 1
CMD ["node", "dist/server.js"]
```

## 3. Image Rules

| Rule | Detail |
|---|---|
| DK-1 | Multi-stage; runtime stage has no compilers, package managers' caches or source maps (source maps uploaded separately if used) |
| DK-2 | Run as non-root UID 10001; read-only root filesystem where the host supports it; writable `/tmp` only |
| DK-3 | Pin base images by digest in CI (`node:26-slim@sha256:…`), refreshed by Renovate |
| DK-4 | No secrets in build args, layers or labels; Trivy secret scan on each image |
| DK-5 | Labels: `org.opencontainers.image.revision` (git SHA), `…source`, `codesentinel.model_set` (ML) |
| DK-6 | Tags: `<git-sha>` (immutable) and `<env>-latest` (moving pointer); deploys reference the SHA tag |
| DK-7 | `.dockerignore` excludes `.env*`, `node_modules`, `.git`, `ml-research/`, test data |
| DK-8 | Healthcheck uses liveness (`/healthz`), not readiness |
| DK-9 | Graceful shutdown: SIGTERM handled; 25 s drain (BACKEND_ARCHITECTURE §5.2) |

## 4. Local Compose (`infra/docker-compose.yml`)

| Service | Image | Depends on | Notes |
|---|---|---|---|
| `mongo` | `mongo:8` | — | Replica set `rs0` (transactions need it); volume `mongo-data` |
| `redis` | `redis:8` | — | `--maxmemory 256mb --maxmemory-policy noeviction` (prod parity) |
| `ml` | build `apps/ml` | — | `MODEL_DIR=/models` mounted from `./models` |
| `gateway` | build `apps/gateway` | mongo, redis, ml (healthy) | `ML_URL=http://ml:8000` |
| `worker` | same as gateway, `command: node dist/worker.js` | gateway | — |
| `web` | build `apps/web` (optional; usually `pnpm dev` on host) | gateway | — |
| `otel-collector` | `otel/opentelemetry-collector-contrib` | — | Profile `obs` only |

Networks: `public` (web, gateway) and `internal` (gateway, worker, ml, mongo, redis); ML is only on `internal` locally (the full profile). In production the hosted lite ML is public behind the service JWT because Render free cannot receive private-network traffic (ADR-0021).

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
| Build images locally | `docker build -f apps/gateway/Dockerfile -t codesentinel-gateway:local .` · `docker build -f apps/ml/Dockerfile --build-arg MODEL_SET=<set> -t codesentinel-ml:local apps/ml` |
| Start stack | `docker compose -f infra/docker-compose.yml up -d --wait` |
| Logs | `docker compose logs -f gateway ml` |
| Scan image | `trivy image --scanners vuln,secret codesentinel-gateway:local` |
| Image size check | `docker image inspect codesentinel-ml:local --format '{{.Size}}'` |
| Stop and wipe volumes | `docker compose down -v` |
