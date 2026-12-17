## Handoff: T-INF-003 Docker Compose local stack (web, gateway, worker, ml, mongo, redis, otel collector)
- **From:** DA-INFRA (session 2026-12-17) → **To:** HU-OWNER (PR review), then DA-INFRA (T-INF-004 CI compose job, T-INF-007), DA-BE (T-DB-001, T-DB-002, T-GW-004), DA-QA (T-QA-001)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-INF-003-docker-compose-local-stack-web-gateway-w

### What was done
- `infra/docker-compose.yml`: `mongo` (8.0.40, replica set `rs0` initiated by its healthcheck), `redis` (8.6.10, 256 MB, `noeviction`), `ml`, `gateway`, `web`, and `otel-collector` (0.167.0, profile `obs`). Networks `public` (web, gateway) and `internal` (gateway, ml, mongo, redis). App containers are read-only with all capabilities dropped. Host ports bind to 127.0.0.1 and are overridable (`WEB_PORT`, `GATEWAY_PORT`, `ML_PORT`, `MONGO_PORT`, `REDIS_PORT`, `OTEL_*`). Secrets come only from the git-ignored root `.env` (`env_file`, required) for gateway and ml; web gets none.
- `infra/otel-collector.yaml`: OTLP in (4317, 4318), `debug` exporter.
- `apps/gateway/Dockerfile`, `apps/ml/Dockerfile`, `apps/web/Dockerfile`: multi-stage, build context is the repository root, UID 10001, liveness `HEALTHCHECK` with `--start-interval=1s`. Gateway: `pnpm deploy --prod`, `node dist/main.js`, `GIT_SHA` and `BUILT_AT` build args (defaults `0000000` and `1970-01-01T00:00:00Z`, because the Gateway rejects empty values). ML: `uv sync --frozen --no-dev`, `uvicorn app.main:app --no-access-log`. Web: `next start`.
- `.dockerignore` (root): excludes `**/.env*` except `.env.example`, `.git`, `node_modules`, `ml-research`, `docs`, tests.
- `.env.example` (root): `APP_ENV`, `LOG_LEVEL`, `ML_SERVICE_JWT_KEY`, `ML_SERVICE_JWT_KEY_PREV` (names and placeholders).
- `infra/scripts/init-env.sh`: creates `.env` from the example with a generated key; never overwrites, never prints the key, mode 600.
- `infra/scripts/smoke.sh`: fresh-clone check in project `cs-smoke` with its own ports and volumes; always cleans up (trap); reports timing, probes, network isolation, image checks and peak memory.
- Docs: `docs/operations/DOCKER_ARCHITECTURE.md` (§1–§4, §6, DK-3, DK-7) and `ENVIRONMENT_CONFIGURATION.md` §6 updated to match the files. CHANGELOG line.
- Leftovers from T-WEB-001 (owner-approved): `apps/web/.gitignore` now ignores `tsconfig.tsbuildinfo` and `AGENTS.md` (a file `next dev`/`next start` generates); `apps/web/tsconfig.tsbuildinfo` removed from git. `AGENTS.md` is not committed.

### Evidence
- `tools/dev/verify.sh e2e`: passed `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract secrets`; skipped `ml:golden` (no `tests/golden`) and `e2e` (no `infra/docker-compose.test.yml` or `e2e:smoke` script yet).
- Acceptance "Fresh clone → all healthy in ≤ 3 min" (`infra/scripts/smoke.sh`, Docker 29.10 with about 7.7 GB, 10 CPUs):

  | Run | `up --wait` | Total |
  |---|---|---|
  | Fresh `git clone` of committed HEAD, warm build cache | 40 s | 40 s |
  | Working tree, warm build cache | 63 s | 63 s |
  | Cold: `--no-cache --pull`, mongo, redis and node images removed first | 30 s | 84 s (54 s build) |

  The cold run re-downloaded mongo, redis and node; python and uv base layers came from BuildKit's cache (not cleared, to keep the owner's cache). A first-ever run adds only those two small downloads. All checks passed in every run.
- Peak memory, full stack, `docker stats` sampled about every 2 s while starting and idle: 435 MiB total (sum per sample); per container peak mongo 290, ml 51, gateway 53, web 53, redis 8 MiB (maxima across runs). Image builds are not included.
- Checks that passed: gateway, ml and web respond (200); ml without a JWT is 401; mongo is PRIMARY; redis PING and `noeviction`; gateway reaches redis, mongo and ml; web reaches gateway; web cannot reach ml, mongo or redis (mutation check: attaching web to `internal` made all three fail); every image is UID 10001, has a healthcheck, holds no `.env*` file (checked with `find /`, so `apps/web/.env.local` is not in the web image) and runs read-only.
- Also checked by hand: `docker compose config` without `.env` fails with a clear "env file not found"; the `obs` profile accepted an OTLP trace and logged it; `python -m app.core.security --dev-token` in the ml container gives a token that returns 200 on `/v1/openapi.json` (401 without); SIGTERM exits 0 for gateway and ml; gateway and ml logs are JSON.
- `check_ownership.py --task T-INF-003 --base main`: seven paths outside DA-INFRA, all **owner-approved exceptions (2026-12-17)**: `.dockerignore` and `.env.example` (DA-LEAD), `apps/gateway/Dockerfile` (DA-BE), `docs/operations/DOCKER_ARCHITECTURE.md` and `ENVIRONMENT_CONFIGURATION.md` (DA-DOC), `apps/web/.gitignore` and `apps/web/tsconfig.tsbuildinfo` (DA-FE). Required reviewer: HU-OWNER.

### Interfaces produced or changed
- Start: `infra/scripts/init-env.sh` then `docker compose -f infra/docker-compose.yml up -d --wait`. Fresh-clone check: `infra/scripts/smoke.sh [--working-tree] [--cold] [--budget N]` (`SMOKE_ENFORCE_BUDGET=1` makes an over-budget run exit non-zero).
- Compose service names and in-network URLs: `mongo:27017` (replica set `rs0`), `redis:6379`, `ml:8000`, `gateway:8080`, `web:3000`. The gateway receives `MONGODB_URI`, `REDIS_URL`, `ML_URL` for later tasks; the skeleton does not read them.
- Images built by compose are named `<project>-<service>` (no fixed tags), so a second project (`-p`) never reuses or overwrites another's images. Manual builds use `codesentinel-<service>:local`.

### Decisions made (and why)
- **Owner-approved:** the worker service is omitted; a comment in the compose file says it arrives in T-WRK-001 (no `dist/worker.js` exists).
- **Owner-approved:** cold and warm timings are both reported; no registry or paid service (D-010).
- **Owner-approved:** all seven ownership exceptions above.
- **Owner-approved:** image sizes accepted as known gaps (below); no change now.
- Healthy means liveness (`/healthz`): `/readyz` is 503 by design until T-DB-001, T-DB-002, T-GW-004 and T-MLS-004.
- `env_file: ../.env` (required) instead of Compose interpolation, because `docker compose -f infra/docker-compose.yml` would otherwise read `infra/.env`.
- Local ML runs uvicorn (one process): Gunicorn is not a dependency yet. The pnpm install in the images uses `npm install --global pnpm@12.29.0` (Node 26 has no Corepack).
- The Gateway healthcheck is an inline `node -e` request: `dist/healthcheck.js` does not exist and adding it would edit DA-BE's `src/`.
- `internal` is an ordinary bridge network, not `internal: true`, so ML can publish `127.0.0.1:8000` for local OpenAPI access (JWT still required).
- Mongo has no authentication yet; per-service users arrive with T-DB-001.

### Known issues / limitations
- **Image sizes:** gateway 408 MB against the 250 MB target in DOCKER_ARCHITECTURE (the `node:26.15.0-slim` base alone is 390 MB); web 1.06 GB; ml 228 MB. DOCKER_ARCHITECTURE §1 marks the gateway target as not met.
- **Cold timing** is not a first-ever pull on a new machine: python and uv base layers were cached in BuildKit. Network speed on this machine is fast; a slow connection will take longer.
- US-044 point 2: ML OpenAPI is reachable with a dev token (documented); the Gateway has no docs route yet (FR-SYS-07, later task).
- Not done (out of scope): `infra/docker-compose.test.yml` and the e2e smoke (T-QA-001), a CI job that runs `smoke.sh` (T-INF-004), Trivy scans (not installed locally), digest pinning (CI).
- Peak memory is sampled, so a short spike between samples can be missed.

### Next steps
1. HU-OWNER: review and squash-merge the PR; the seven ownership exceptions are recorded above.
2. T-INF-004: add a CI job that runs `infra/scripts/smoke.sh` (set `SMOKE_ENFORCE_BUDGET=1`); the NFR-PORT-01 job is AC-F11-1's "AT (CI job)".
3. T-DB-001 / T-DB-002 / T-GW-004: register the readiness checks, then switch the Compose "healthy" meaning from liveness to readiness where useful, and create per-service Mongo users.
4. T-WRK-001: add the `worker` service (same Gateway image, `node dist/worker.js`).
5. T-MLS-004: bake the model set into the ML image (`MODEL_SET` build arg) and add `MODEL_DIR`.

### Watch out for
- `.env` must exist before any `docker compose` command that includes `gateway` or `ml` (compose errors out clearly otherwise). Create it with `infra/scripts/init-env.sh`; never read or print it.
- `smoke.sh` needs ports 13000, 18080, 18000, 27117 and 16379 free; it removes only the `cs-smoke` project's containers, volumes and images.
- The gateway runtime stage copies only `dist`, `node_modules` and `package.json`; a new runtime file must be added to that `COPY`.
- `ARG GIT_SHA` and `BUILT_AT` must never be empty for the Gateway (it refuses to boot); keep the defaults.
- `next dev` and `next start` re-create `apps/web/AGENTS.md`; it is now git-ignored.

### Proposed new tasks (out of scope here)
- Revise the 250 MB gateway image target in DOCKER_ARCHITECTURE §1 (the base image alone is 390 MB; consider `node:26-alpine` or distroless, or a measured new target) · DA-INFRA / DA-DOC.
- Slim the web image with Next's `output: "standalone"` (needs a `next.config.ts` change in `apps/web`) · DA-FE / DA-INFRA.
- CI job for `smoke.sh` and the cold-timing budget · DA-INFRA (T-INF-004).
- A `dist/healthcheck.js` or shared probe script if a Node-free healthcheck is wanted · DA-BE.
