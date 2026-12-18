# Environment Configuration

| Field | Value |
|---|---|
| Document ID | OPS-02 |
| Version | 1.0 (Draft) |
| Owner | DA-INFRA · Manav Sharma (secrets) |
| Date | 2026-12-16 |
| Related | [SYSTEM_DESIGN §9](../architecture/SYSTEM_DESIGN.md) (variable catalogue) · [BACKEND_ARCHITECTURE §8](../backend/BACKEND_ARCHITECTURE.md) · [MODEL_SERVING §8](../ml/MODEL_SERVING.md) · [SECURITY §7](../architecture/SECURITY.md) (secret locations) · [IMPLEMENTATION_PLAN §8](../delivery/IMPLEMENTATION_PLAN.md) |

The variable catalogue lives in SYSTEM_DESIGN §9 (plus the service-specific additions in BACKEND_ARCHITECTURE §8 and MODEL_SERVING §8). This document defines the **environments**, how values differ between them, where each value is stored and how config is validated.

---

## 1. Environments

| Env | `APP_ENV` | Purpose | Web | Gateway/Worker/ML | MongoDB | Redis | Created |
|---|---|---|---|---|---|---|---|
| local | `local` | Development | `pnpm dev` | Docker Compose | `mongo:8` container (or Atlas dev cluster for search features) | `redis:8` container | S1 |
| test | `test` | CI and integration tests | Built in CI | Compose / Testcontainers | Ephemeral container | Ephemeral container | S1 |
| preview | `preview` | Per-PR Web previews | Vercel preview | Staging backend | Staging DB | Staging Redis | S5 |
| staging | `staging` | Pre-release, load, security scans | Vercel (staging domain) | Host project `staging` | Atlas `codesentinel-staging` DB | Staging Redis | S5 (T-INF-007) |
| prod | `prod` | Public demo / beta | Vercel production | Host project `prod` | Atlas `codesentinel` DB | Prod Redis | S6 (R1) |

Rules:
- ENV-1 Each environment has its **own** secrets, DB users, Redis instance (or DB index on a dedicated instance for staging), OAuth client and GitHub App. Nothing is shared between staging and prod.
- ENV-2 Preview deployments MUST NOT use prod data or prod secrets.
- ENV-3 Redis keys include `REDIS_KEY_ENV` so a mis-pointed URL cannot collide silently.
- ENV-4 Real user code never enters local, test or preview environments.

## 2. Values That Differ

| Variable | local | test | staging | prod |
|---|---|---|---|---|
| `PUBLIC_WEB_URL` | `http://localhost:3000` | `http://web:3000` | `https://staging.<domain>` | `https://<domain>` |
| `GATEWAY_URL` | `http://localhost:8080` | `http://gateway:8080` | `https://api-staging.<domain>` | `https://api.<domain>` |
| `LOG_LEVEL` | `debug` | `warn` | `info` | `info` |
| `MONGODB_URI` | `mongodb://mongo:27017/?replicaSet=rs0` (Compose) | Testcontainers | Atlas, user `cs_gateway` | Atlas, user `cs_gateway` |
| `MONGODB_DB` | `codesentinel_local` (default) | `codesentinel_test` (default) | `codesentinel_staging` (default) | `codesentinel_prod` (default) |
| `REDIS_URL` | `redis://redis:6379` (Compose) | Testcontainers | `rediss://…` (TLS required) | `rediss://…` (TLS required) |
| `REDIS_KEY_ENV` | unset | unset | `staging` when the instance is shared, else unset | unset |
| `MONGODB_MIGRATE_URI` | unset (falls back to `MONGODB_URI`) | unset (falls back) | deploy job only, user `cs_migrate` | deploy job only, user `cs_migrate` |
| `ML_CLIENT` | `http` (or `fake`) | `fake` (unit) / `http` (Compose) | `http` | `http` (enforced) |
| `MODEL_DIR` | `./models` (fixture or real) | `tests/models` (fixtures) | real set | real set |
| `AUTH_TEST_MODE` | `1` allowed | `1` | **unset** (refuse start if set) | **unset** (refuse start if set) |
| `FLAGS` | all on | per test | as prod + flags under test | release flags only |
| `RATE_LIMIT_*`, quotas | relaxed | test values | prod values | prod values (OQ-08) |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | local collector (optional) | collector in Compose | backend | backend |
| AI keys | own dev key with low budget or FakeProvider | none (FakeProvider) | staging key, low budget | prod key, budget caps |

## 3. Files and Stores

| Location | Contents | Committed |
|---|---|---|
| `.env.example` (root and each app) | Every variable name with placeholder and comment | Yes |
| `.env` / `.env.local` | Local values | **No** (git-ignored; Gitleaks enforces) |
| `infra/docker-compose.yml` | Local service wiring, non-secret defaults | Yes |
| `infra/docker-compose.test.yml` | Test wiring | Yes |
| Vercel project env (Production / Preview) | Web variables and secrets | — |
| Container host secrets per project (`staging`, `prod`) | Gateway/Worker/ML variables and secrets | — |
| GitHub Actions secrets/environments | Only what CI needs: registry token, deploy hooks, staging smoke-test account | — |

## 4. Validation

| Service | Mechanism | On failure |
|---|---|---|
| Web | `apps/web/env.ts` (Zod, server/client split; client only `NEXT_PUBLIC_*`) | Build fails |
| Gateway/Worker | `config/env.ts` (Zod) | Process exits non-zero before listening |
| ML | `app/config.py` (Pydantic Settings) | Process exits before loading models |

MongoDB variables (Gateway): `MONGODB_URI` is required and must not contain a database name (the name is `MONGODB_DB`, default `codesentinel_{APP_ENV}`); `MONGODB_SERVER_SELECTION_TIMEOUT_MS` (default 10 000) bounds how long boot waits for a server. If no server answers, the Gateway exits 1 with `mongo_unavailable`; once running it never exits on a lost connection and `/readyz` reports `mongo: down` until the driver reconnects. The migration CLI reads `MONGODB_MIGRATE_URI`, and falls back to `MONGODB_URI` only when `APP_ENV` is `local` or `test` ([DATABASE_USERS](../data/DATABASE_USERS.md)).

Redis variables (Gateway): `REDIS_URL` is required (`rediss://` in staging and prod); `REDIS_KEY_ENV` adds an environment segment to every key (lowercase letters, digits and `-`, up to 16); `REDIS_CONNECT_TIMEOUT_MS` (default 5 000) bounds the connection at boot. If Redis does not answer, the Gateway closes its Mongo connection and exits 1 with `redis_unavailable`; once running it never exits on a lost connection, `/readyz` reports `redis: down`, and ioredis reconnects (commands time out after 2 s).

Auth variables (Web, `apps/web/lib/auth-env.ts`, read on the first auth request): `BETTER_AUTH_SECRET` (32+ characters), `PUBLIC_WEB_URL` (the only trusted origin; `https` outside local and test), `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` (one client per environment), `MONGODB_URI` (user `cs_web`; no database name, the name is `MONGODB_DB`), `REDIS_URL` (`rediss://` when deployed) and `REDIS_KEY_ENV` (auth keys are `ba:` or `ba:{env}:`). `AUTH_TEST_MODE=1` plus `AUTH_TEST_IDP_URL` register a stub OpenID provider for tests; the Web refuses it unless `APP_ENV` is `local` or `test`, and without it the provider does not exist. Invalid values make the first auth request fail with the variable names only.

Gateway JWT variables (T-AUTH-002): the Web signs a 5-minute EdDSA JWT per request with Better Auth's JWT plugin and publishes the public keys at `/api/auth/jwks`; the Gateway verifies it. Both derive the issuer from the origin of `PUBLIC_WEB_URL` (no path, no trailing slash) and must agree on `JWT_AUDIENCE_GATEWAY` (default `codesentinel-gateway`). The Gateway reads the key set from `JWKS_URL` (default `${PUBLIC_WEB_URL origin}/api/auth/jwks`; `https` in staging and prod) and pins `EdDSA`. The Web never exposes `/api/auth/token` over HTTP; it mints tokens server-side only. A token with a lifetime over 5 minutes, or older than 5 minutes plus a 30 s clock tolerance, is refused.

Cross-checks enforced at boot: `APP_ENV=prod` ⇒ `AUTH_TEST_MODE` unset, `ML_CLIENT=http`, HTTPS URLs; `SNIPPET_MAX_*` equal in Gateway and ML (ML reports its values on `/v1/models`, Gateway warns on mismatch).

## 5. Secret Rotation Order

To rotate without downtime, services that **verify** accept old + new before services that **sign** switch:

| Secret | Order |
|---|---|
| `ML_SERVICE_JWT_KEY` | ML accepts `ML_SERVICE_JWT_KEY` + `ML_SERVICE_JWT_KEY_PREV` → Gateway signs with new → remove prev |
| `STREAM_TOKEN_KEY` / `UPLOAD_TOKEN_KEY` / `INTERNAL_HMAC_KEY` | Same pattern with `_PREV` |
| Better Auth signing key (JWKS) | Add new key → sign with new → remove old after max token lifetime |
| `MONGODB_URI` passwords | Create new DB user → update services → delete old user |
| GitHub App key | Generate second key → deploy → revoke old |

## 6. Commands

| Task | Command |
|---|---|
| Create local env for Docker Compose | `infra/scripts/init-env.sh` (copies `.env.example`, generates `ML_SERVICE_JWT_KEY`, never overwrites) |
| Validate env without starting | `pnpm --filter gateway env:check` · `cd apps/ml && uv run python -m app.config --check` |
| Generate a random key | `openssl rand -base64 32` |
| Diff variable names vs `.env.example` | `pnpm env:diff` (CI job `env-names`) |
