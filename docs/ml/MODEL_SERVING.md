# Model Serving: FastAPI Inference Service

| Field | Value |
|---|---|
| Document ID | ML-12 |
| Version | 1.0 (Draft) |
| Owner | DA-ML |
| Date | 2026-12-16 |
| Code | `apps/ml/app/` · `apps/ml/Dockerfile` |
| Wire contract | `packages/contracts/ml.yaml` ([architecture/API_SPECIFICATION §8](../architecture/API_SPECIFICATION.md)) |
| Related | [ML_ARCHITECTURE](ML_ARCHITECTURE.md) · [INFERENCE_PIPELINE](INFERENCE_PIPELINE.md) · [SERVICE_COMMUNICATION §2](../backend/SERVICE_COMMUNICATION.md) · [AUTHENTICATION_FLOW §5.1](../backend/AUTHENTICATION_FLOW.md) · [ERROR_HANDLING §4.4](../architecture/ERROR_HANDLING.md) · [MODEL_REGISTRY §5](MODEL_REGISTRY.md) |

---

## 1. Endpoints

All `/v1/*` routes require the service JWT. JSON is **snake_case**. Timeouts are the caller's ([SERVICE_COMMUNICATION §2.3](../backend/SERVICE_COMMUNICATION.md)); the service also enforces a server-side deadline per route.

| Method | Path | Purpose | Server deadline | Limits | Handler |
|---|---|---|---|---|---|
| POST | `/v1/analyze` | Analyze one snippet/file | 14 s | ≤ 2,000 lines, ≤ 200 KB | `api/v1/analyze.py` |
| POST | `/v1/analyze/batch` | Analyze many files (Worker) | 55 s | ≤ 64 units, ≤ 512 KB total; `engine: fast\|full` | `api/v1/batch.py` |
| POST | `/v1/segment` | Units only (planning, PR mapping) | 9 s | ≤ 50 files, ≤ 2 MB | `api/v1/segment.py` |
| POST | `/v1/explain` | SHAP (trees) + IG (CodeBERT) for one unit | 19 s | One unit ≤ 512 KB | `api/v1/explain.py` |
| POST | `/v1/verify-patch` | Check an AI-proposed patch ([TOOL_DEFINITIONS](../ai/TOOL_DEFINITIONS.md)) | 14 s | Original + patched unit | `api/v1/verify.py` |
| POST | `/v1/embed/text` | Local fallback text embedder (voyage-4-nano) | 25 s | ≤ 64 texts × 8 KB | `api/v1/embed.py` |
| GET | `/v1/models` | Active model set and metadata | 1 s | — | `api/v1/models.py` |
| GET | `/healthz` | Liveness (no auth) | — | — | `api/health.py` |
| GET | `/readyz` | Readiness: model set loaded, warm-up done, `ml-explain` status (no auth) | — | — | `api/health.py` |
| GET | `/metrics` | Prometheus (internal port 9464 only) | — | — | prometheus-client |

`POST /v1/embed` (CodeBERT unit embeddings, FR-ML-12) is **not implemented**: code-unit embeddings come from `voyage-code-4` via the Gateway ([ADR-0029](../architecture/ADR/0029-embeddings-voyage.md)). The route returns 404 and is listed as deprecated in `ml.yaml`.

---

## 2. Application Lifecycle

```python
# app/main.py (sketch)
@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()                                   # pydantic-settings, fails fast on bad env
    registry = ModelRegistry.load(settings.MODEL_DIR)       # schema + hashes + pins (MODEL_REGISTRY §5)
    app.state.runtime = Runtime.build(registry, settings)   # parsers, tokenizer, ORT session, trees, calibrators
    await run_in_threadpool(app.state.runtime.warm_up)      # 3 CodeBERT batches + tree predict + parse each language
    app.state.ready = True
    yield
    app.state.runtime.close()

app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url="/v1/openapi.json")
app.add_middleware(RequestContextMiddleware)                # request id, traceparent, timing, structlog context
app.include_router(v1_router, prefix="/v1", dependencies=[Depends(require_service_jwt)])
app.include_router(health_router)
register_error_handlers(app)                                # ERROR_HANDLING §4.4
```

| Phase | Behaviour |
|---|---|
| Start | Load and verify model set → build runtime → warm up → `ready = True` |
| Not ready | `/readyz` 503 `{ "status": "loading" \| "failed", "reason": … }`; `/v1/*` 503 `MODELS_NOT_READY` |
| Shutdown | Gunicorn graceful timeout 30 s; in-flight requests finish |

---

## 3. Request Handling

```python
# app/api/v1/analyze.py (sketch)
@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze(req: AnalyzeRequest, ctx: RequestCtx = Depends(request_ctx)) -> AnalyzeResponse:
    enforce_limits(req)                                          # 413 PAYLOAD_TOO_LARGE
    async with ctx.runtime.inference_slot(timeout=ctx.remaining(14.0)):   # §4 backpressure
        return await run_in_threadpool(ctx.runtime.pipeline.analyze, req, ctx)
```

| Rule | Detail |
|---|---|
| SV-1 | Pydantic models with `extra="forbid"` for requests; response models are explicit (no dict passthrough) |
| SV-2 | CPU-bound work runs in the threadpool; the event loop only handles I/O and health checks (MA-2) |
| SV-3 | `return_unit_code` defaults to `false`; source code is echoed back only when requested by the Gateway |
| SV-4 | Each response includes `model_set` and `timings_ms` per stage |
| SV-5 | Errors use the shared envelope (snake_case) with `request_id` |

### 3.1 Request/response models (excerpt)

```python
class AnalyzeRequest(BaseModel, extra="forbid"):
    code: str = Field(min_length=1)
    language: Literal["auto", "c", "cpp", "python", "javascript"] = "auto"
    file: str | None = Field(default=None, max_length=500)
    rule_packs: list[str] | None = Field(default=None, max_length=10)   # None ⇒ core pack for the detected language (c-core, py-core, js-core)
    return_unit_code: bool = False

class AnalyzeResponse(BaseModel):
    language: str; language_confidence: float
    model_set: str
    units: list[UnitResult]               # INFERENCE_PIPELINE §7
    findings: list[Finding]
    skipped: list[SkippedModel] = []      # model-level failures for this request
    units_truncated: bool = False
    timings_ms: dict[str, float]
```

---

## 4. Concurrency and Backpressure

| Setting | Value † | Reason |
|---|---|---|
| Server | Gunicorn 27 with `uvicorn.workers.UvicornWorker` | Process management, graceful restarts |
| Workers | 2 per container (2 vCPU) | One CPU-heavy request per core |
| Threadpool | AnyIO default limiter reduced to 4 threads per worker | Avoid oversubscription |
| ORT threads | `intra_op_num_threads = 1`, `inter_op_num_threads = 1` | One core per worker |
| Inference slot | Per-worker semaphore of 1 for model inference; requests wait for a slot up to their remaining deadline | Predictable latency |
| Overload | If no slot frees up before the deadline ⇒ `503 ML_OVERLOADED` (retryable); the Gateway treats it like unavailability (snippet fallback) and counts it toward its breaker | Fail fast instead of piling up |
| Keep-alive | 30 s (matches the Gateway pool) | Connection reuse |
| Max request body | 1 MB (batch) | Guard before JSON parsing |

```python
# gunicorn.conf.py
workers = int(os.getenv("ML_WORKERS", 2)); worker_class = "uvicorn.workers.UvicornWorker"
bind = "0.0.0.0:8000"; graceful_timeout = 30; timeout = 60; keepalive = 30
preload_app = False            # each worker loads its own ORT session (ORT sessions are not fork-safe)
```

---

## 5. Explanations (`/v1/explain`)

| Model | Where computed | Notes |
|---|---|---|
| XGBoost, Gradient Boosting | In the request worker (SHAP `TreeExplainer`) | Top-k features, base value, additivity check ([XGBOOST_SPECIFICATION §5](XGBOOST_SPECIFICATION.md)) |
| CodeBERT | **`ml-explain` process** over a local UNIX socket (`/tmp/ml-explain.sock`), one request at a time | IG per [CODEBERT_SPECIFICATION §8](CODEBERT_SPECIFICATION.md); if `ML_EXPLAIN_MODE=off` or the process is down, the response includes `attributions: null` with `reason: "unavailable"` (SHAP still returned) |

The Gateway caches explanation results (`cs:cache:ex:*`); the ML service does not.

---

## 6. Security

| Control | Detail |
|---|---|
| Network | Private network only; no public ingress; egress blocked by the host/network policy |
| Auth | `require_service_jwt`: PyJWT HS256, `aud=codesentinel-ml`, `iss=codesentinel-gateway`, `exp` ≤ 60 s, leeway 10 s; missing/invalid ⇒ 401 |
| Input | Size limits before parsing; tree-sitter timeouts; no code execution, no `eval`, no subprocess on user code (Semgrep/Bandit run on temp files in a sandboxed subprocess with no network, CPU/memory limits, `engine: full` only) |
| Models | Loaded only from the verified, read-only model directory (MA-6) |
| Logs | Request ID, route, sizes, unit counts, timings, model set; never code |
| Container | Non-root user, read-only root filesystem except `/tmp`, minimal base image (`python:3.13-slim`), Trivy scan in CI |

---

## 7. Health, Metrics and Tracing

| Signal | Detail |
|---|---|
| `/healthz` | 200 when the process runs |
| `/readyz` | 200 `{ "status": "ready", "model_set": …, "explain": "ready" \| "off" \| "down" }` |
| Metrics | `ml_request_duration_seconds{route}`, `ml_stage_duration_seconds{stage}`, `ml_model_latency_seconds{model}`, `ml_windows_per_request`, `ml_units_per_request`, `ml_inference_slot_wait_seconds`, `ml_overloaded_total`, `ml_model_failures_total{model}`, `ml_prediction_prob{model}` (histogram, for drift) |
| Traces | OTel FastAPI instrumentation; child spans per stage; `traceparent` from the Gateway |
| Logs | structlog JSON with `request_id`, `model_set` |

---

## 8. Configuration

| Variable | Default | Meaning |
|---|---|---|
| `MODEL_DIR` | `/models` | Verified model set |
| `ML_SERVICE_JWT_KEY` | — (secret) | Service JWT key |
| `ML_SERVICE_JWT_KEY_PREV` | unset | Previous key accepted during rotation ([ENVIRONMENT_CONFIGURATION §5](../operations/ENVIRONMENT_CONFIGURATION.md)) |
| `ML_ANALYZERS` | `off` | Semgrep/Bandit subprocesses, worker-only profile ([CODE_EXECUTION_SANDBOX](../security/CODE_EXECUTION_SANDBOX.md)) |
| `ML_WORKERS` | 2 | Gunicorn workers |
| `ORT_THREADS` | 1 | ORT intra-op threads |
| `ML_EXPLAIN_MODE` | `process` | `process` \| `off` |
| `SNIPPET_MAX_LINES` / `SNIPPET_MAX_BYTES` | 2000 / 204800 | Same values as the Gateway |
| `MAX_WINDOWS_PER_REQUEST` | 128 | [CODEBERT_SPECIFICATION §3](CODEBERT_SPECIFICATION.md) |
| `LOG_LEVEL`, `OTEL_*` | `info` | Observability |

---

## 9. Container Image

```dockerfile
# apps/ml/Dockerfile (sketch)
FROM python:3.13-slim AS base
RUN useradd -m app && apt-get update && apt-get install -y --no-install-recommends zstd && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN pip install uv && uv sync --frozen --no-dev
COPY app ./app
ARG MODEL_SET
# model bundle fetched by CI into ./bundle/ and verified (MODEL_REGISTRY §5); never downloaded at runtime
COPY bundle/model-set-${MODEL_SET}/ /models/
RUN uv run python -m app.models.registry --verify /models
USER app
EXPOSE 8000 9464
CMD ["uv", "run", "gunicorn", "app.main:app", "-c", "gunicorn.conf.py"]
```

The `ml-explain` process starts from the same image with `CMD ["uv","run","python","-m","app.explain_worker.server"]` (or as a sidecar).

---

## 10. Commands

| Task | Command (from `apps/ml`) |
|---|---|
| Dev server (fixture models) | `MODEL_DIR=tests/models uv run fastapi dev app/main.py --port 8000` |
| Production-like run | `MODEL_DIR=./models uv run gunicorn app.main:app -c gunicorn.conf.py` |
| Start `ml-explain` locally | `MODEL_DIR=./models uv run python -m app.explain_worker.server` |
| Call analyze | `curl -s -X POST localhost:8000/v1/analyze -H "Authorization: Bearer $(uv run python -m app.core.security --dev-token)" -H 'content-type: application/json' -d '{"code":"int f(char*s){char b[8];strcpy(b,s);return 0;}","language":"c"}'` |
| Readiness | `curl -s localhost:8000/readyz` |
| API + contract tests | `uv run pytest tests/api tests/contract` |
| Load check | `uv run python bench/bench_inference.py --model-dir ./models --concurrency 4 --n 500` |
