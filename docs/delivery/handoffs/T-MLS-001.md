## Handoff: T-MLS-001 ML service skeleton: FastAPI lifespan, health/ready, error envelope, service-JWT verification, structlog
- **From:** DA-ML (session 2026-12-17) → **To:** DA-ML (T-MLS-002+), DA-BE (gateway ML client), HU-OWNER
- **Status:** done (pending owner PR review and squash-merge)
- **Branch / PR:** task/T-MLS-001-ml-service-skeleton-fastapi-lifespan-hea · PR not opened yet

### What was done
- App factory and lifespan: `apps/ml/app/main.py` (`create_app`, lazy `app` for `uvicorn app.main:app`).
- Config: `apps/ml/app/core/config.py` (pydantic-settings, env only, no `.env` read; key ≥ 32 chars; previous key must differ).
- Service JWT: `apps/ml/app/core/security.py` (HS256, iss `codesentinel-gateway`, aud `codesentinel-ml`, exp ≤ 60 s, 10 s leeway, `sub` ∈ {gateway-api, gateway-worker}, previous key accepted for rotation; every failure → 401 UNAUTHENTICATED with a logged reason). `python -m app.core.security --dev-token` works only when `APP_ENV` is local or test.
- Error envelope and handlers: `apps/ml/app/core/errors.py`; schemas in `apps/ml/app/schemas/common.py`.
- Request context (pure ASGI): `apps/ml/app/core/context.py` (X-Request-Id, contextvars, one log line per request, crash after the response started logged as INTERNAL).
- Logging: `apps/ml/app/core/logging.py` (structlog JSON, camelCase fields, redaction, uvicorn and gunicorn lines in the same JSON format, access log off).
- Probes: `/healthz` 200; `/readyz` 503 `{status: "failed", reason: "no_model_set"}`; `/v1/*` 503 MODELS_NOT_READY (`apps/ml/app/models/state.py`, `apps/ml/app/api/`).
- Tests: `apps/ml/tests/{unit,api,contract}` (84 passing).

### Evidence
- `tools/dev/verify.sh full` and `e2e`: passed task-data, node:lint, node:typecheck, node:test, ml:ruff, ml:mypy, ml:unit, node:test:int, node:test:contract, ml:api, ml:contract, secrets; skipped ml:golden (no tests/golden) and e2e (no compose test file or e2e:smoke script yet).
- Acceptance "Requests without a valid service JWT get 401": `tests/api/test_auth.py` (AUTH-24 parametrized bad tokens, AUTH-22 rotation), `tests/contract/test_ml_contract.py` 401 rows. "Health OK": `tests/api/test_health.py` (FR-SYS-01) and the manual run below.
- Manual run with a throwaway `openssl rand -base64 32` key: healthz 200; readyz 503 no_model_set; `/v1/models` 401 without a token, 503 MODELS_NOT_READY with a dev token; `/v1/openapi.json` 401 without a token, 200 with one; unknown path 404 NOT_FOUND; all log lines JSON; token and key absent from the log.
- `git check-ignore`: `apps/ml/app/models/test.{onnx,pkl,joblib,ubj,bin,safetensors,pt}` ignored; `apps/ml/app/models/registry.py` and `state.py` tracked.

### Interfaces produced or changed
- `packages/contracts/ml.yaml`: NOT_FOUND added to the ML ErrorCode enum; new `GET /v1/openapi.json` (JWT required). `packages/contracts/src/generated/ml.ts` regenerated.

### Decisions made (and why)
- **Owner-approved:** `/readyz` answers 503 failed/no_model_set and `/v1/*` answers 503 MODELS_NOT_READY until T-MLS-004 loads a model set.
- **Owner-approved:** NOT_FOUND added to the ML error codes in `ml.yaml`.
- **Owner-approved:** jsonschema and pyyaml (with type stubs) as ML dev dependencies; DEPENDENCIES.md §6 updated.
- **Owner-approved:** JWT audience is `codesentinel-ml` (matches AUTHENTICATION_FLOW §5.1; NFR-SEC-03 still says `aud=ml`, see Next steps).
- **Owner-approved (2026-12-17):** keep `GET /v1/openapi.json` in `ml.yaml`, served only with a valid service JWT. FastAPI's own docs, redoc and openapi URLs are off.
- **Owner-approved (2026-12-17):** root `.gitignore` exception `!apps/ml/app/models/` for model-runtime source code only. Model files stay ignored everywhere, including that folder: `*.onnx`, `*.pkl`, `*.joblib`, `*.ubj`, `*.bin`, `*.safetensors`, `*.pt` (plus the existing `*.ckpt`).
- Routes declare their full `/v1/...` path and routers set no prefix: in FastAPI 0.168 an included router's `scope["route"].path` is relative, which broke the logged route template.

### Known issues / limitations
- `/v1/models` is a stub: unreachable until T-MLS-004 (the readiness dependency always raises).
- Starlette warns that its test client wants `httpx2`; left as is because it needs a new dependency.

### Next steps
1. Owner: when convenient, change NFR-SEC-03 in `docs/requirements/NON_FUNCTIONAL_REQUIREMENTS.md` (owner-only path). Draft line:
   `| NFR-SEC-03 | Service-to-service auth | Gateway → ML calls carry a short-lived (≤ 60 s) HS256 service JWT with iss=codesentinel-gateway, aud=codesentinel-ml; ML is not reachable from the internet | Network test; unit test |`
2. T-MLS-004: load the verified model bundle, then make `/readyz` and `require_models_ready` report ready.
3. DA-BE (gateway ML client): mint tokens with `sub` gateway-api or gateway-worker, lifetime ≤ 60 s, aud `codesentinel-ml`.

### Watch out for
- `ML_SERVICE_JWT_KEY` must be at least 32 characters; `ML_SERVICE_JWT_KEY_PREV` must differ from it. The service reads environment variables only, not a `.env` file.
- Don't add a router `prefix=` (see Decisions).
- POST routes added later (T-MLS-005) will parse the request body before the JWT dependency runs; add a pure-ASGI auth or body-size check that runs first.

### Proposed new tasks (out of scope here)
- Doc line for the 32-character minimum on ML service JWT keys (ENVIRONMENT_CONFIGURATION / AUTHENTICATION_FLOW) · not in any doc today · DA-LEAD.
- SECRET_DETECTION redaction hook in the ML log processors · catches secrets in free-text fields · T-OBS-001 / DA-ML.
- Uvicorn and gunicorn log config in the container entrypoint · keep server lines JSON in deployment · T-INF-003 / T-OBS-001.
