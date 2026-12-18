# ML Architecture: CodeSentinel AI ML Service (Python / FastAPI)

| Field | Value |
|---|---|
| Document ID | ML-04 |
| Version | 1.0 (Draft) |
| Owner | DA-ML (implementation) · Manav Sharma (approval) |
| Date | 2026-12-16 |
| Code | `apps/ml` (deployed service) · `ml-research` (offline training, not deployed) |
| Related | [SYSTEM_DESIGN §7](../architecture/SYSTEM_DESIGN.md) · [SERVICE_BOUNDARIES §3.4–3.5](../architecture/SERVICE_BOUNDARIES.md) · [SERVICE_COMMUNICATION §2](../backend/SERVICE_COMMUNICATION.md) · [ADR-0009](../architecture/ADR/0009-cpu-inference-onnx-int8.md) · [ADR-0010](../architecture/ADR/0010-ensemble-calibrated-weighted-average.md) |

**ML documents**

| Area | Documents |
|---|---|
| Overview | **ML_ARCHITECTURE** (this) · [ML_MODEL_SPECIFICATION](ML_MODEL_SPECIFICATION.md) (task, ensemble, policies, risk, language policy) |
| Models | [CODEBERT_SPECIFICATION](CODEBERT_SPECIFICATION.md) · [XGBOOST_SPECIFICATION](XGBOOST_SPECIFICATION.md) · [GRADIENT_BOOSTING_SPECIFICATION](GRADIENT_BOOSTING_SPECIFICATION.md) |
| Data | [DATASET_SPECIFICATION](DATASET_SPECIFICATION.md) · [DATA_PREPROCESSING](DATA_PREPROCESSING.md) · [FEATURE_ENGINEERING](FEATURE_ENGINEERING.md) |
| Training and evaluation | [MODEL_TRAINING](MODEL_TRAINING.md) · [MODEL_EVALUATION](MODEL_EVALUATION.md) · [MODEL_COMPARISON](MODEL_COMPARISON.md) |
| Release | [MODEL_REGISTRY](MODEL_REGISTRY.md) · [MODEL_VERSIONING](MODEL_VERSIONING.md) |
| Runtime | [MODEL_SERVING](MODEL_SERVING.md) · [INFERENCE_PIPELINE](INFERENCE_PIPELINE.md) |

Rule words: **MUST**, **MUST NOT**, **SHOULD** as in [BACKEND_ARCHITECTURE](../backend/BACKEND_ARCHITECTURE.md).

---

## 1. Responsibilities

| The ML service owns | It does not own |
|---|---|
| Language detection, parsing, segmentation (tree-sitter) | Users, preferences, suppression, history (Gateway) |
| Fast static rules; Semgrep/Bandit on the async path | Caching results (Gateway caches by content hash) |
| Feature extraction (FEATURE_SPEC v1) | Calling external APIs (no outbound internet at runtime) |
| Inference: CodeBERT (ONNX INT8), XGBoost, Gradient Boosting | Persistence of any kind |
| Calibration, ensemble, thresholds, risk score, findings, fingerprints | Training (offline in `ml-research`) |
| Explanations (SHAP, Integrated Gradients), patch verification, local text embeddings | Personalization by policy (Gateway re-labels from returned probabilities) |
| Model-set loading and version reporting | Deciding which model set is live (owner, via release) |

The service is **stateless and private** (SB-4): same request + same model set ⇒ same response.

---

## 2. Two Halves: Offline Research, Online Service

```mermaid
flowchart LR
    subgraph Offline["ml-research (offline, owner's machine / free GPU notebook)"]
      D[Datasets<br/>Devign, Big-Vul] --> P[Preprocess + features<br/>imports apps/ml/app/pipeline]
      P --> T[Train<br/>CodeBERT · XGBoost · GB]
      T --> X[Export ONNX + INT8<br/>calibrate · ensemble]
      X --> E[Evaluate + gate]
      E --> R[Model-set bundle<br/>manifest + hashes]
    end
    R -->|release asset| MS[(Model store)]
    MS -->|image build, hash-verified| IMG[ML container image]
    subgraph Online["apps/ml (deployed)"]
      IMG --> API[FastAPI /v1]
      API --> PIPE[Inference pipeline]
      API --> EXP[ml-explain process<br/>PyTorch IG]
    end
    GW[Gateway API / Worker] -->|service JWT| API
```

| Rule | Detail |
|---|---|
| AR-1 | Code that must behave identically in training and serving (normalization, parsing, segmentation, tokenization, features, rules used as features) lives **only** in `apps/ml/app/pipeline/`; `ml-research` imports it (`uv` path dependency) |
| AR-2 | `ml-research` MUST NOT be installed in the ML image; the image contains the service, its runtime dependencies and one model set |
| AR-3 | The only artefact crossing from offline to online is a **model-set bundle** described in [MODEL_REGISTRY](MODEL_REGISTRY.md) |
| AR-4 | Training uses PyTorch; serving uses ONNX Runtime (ADR-0009). PyTorch is loaded online only in the `ml-explain` process |

---

## 3. Runtime Components

| Component | Module | Responsibility | Spec |
|---|---|---|---|
| API layer | `app/api/v1/*` | Routes, auth dependency, request/response models, error envelope | [MODEL_SERVING](MODEL_SERVING.md) |
| Pipeline | `app/pipeline/*` | detect → parse → segment → rules → features → tokenize | [DATA_PREPROCESSING](DATA_PREPROCESSING.md), [FEATURE_ENGINEERING](FEATURE_ENGINEERING.md) |
| Model runtime | `app/models/*` | Registry, ORT session, tree models, calibrators, ensemble, risk | [INFERENCE_PIPELINE](INFERENCE_PIPELINE.md) |
| Findings | `app/findings/*` | Rule + ensemble findings, dedupe, fingerprints (ADR-0015) | [INFERENCE_PIPELINE §6](INFERENCE_PIPELINE.md) |
| Explain | `app/explain/*` | SHAP (in-process), IG client to `ml-explain` | [MODEL_SERVING §5](MODEL_SERVING.md) |
| Verify | `app/verify/*` | Patch verification for AI fixes | [MODEL_SERVING §3](MODEL_SERVING.md) |
| Embed | `app/embed/*` | Local fallback text embedder | [EMBEDDING_STRATEGY](../ai/EMBEDDING_STRATEGY.md) |
| Core | `app/core/*` | Settings, security, logging, telemetry, errors | [MODEL_SERVING §6–§8](MODEL_SERVING.md) |

### 3.1 Process model

| Process | Count † | Loads | Purpose |
|---|---|---|---|
| `ml` (Gunicorn + Uvicorn workers) | 2 workers per container (2 vCPU) | Tokenizer, parsers, ORT INT8 session, tree models, calibrators | All `/v1/*` except IG |
| `ml-explain` | 1 (same container or separate, `ML_EXPLAIN_MODE=process\|off`) | PyTorch FP32 CodeBERT + Captum | Integrated Gradients only |

Memory budget per container, two profiles (ADR-0021): **lite** (hosted on Render free: trees + rules, CodeBERT and `ml-explain` off, 1 worker, `WEB_CONCURRENCY=1`) keeps the container peak ≤ 450 MiB in 512 MiB; **full** (local Docker Compose: ≈ 2 × 300 MB workers + ≈ 600 MB `ml-explain`) stays ≤ 2 GB (A-10). CodeBERT is also off on the host because 0.15 CPU cannot meet the latency budget.

---

## 4. Repository Layout

```
apps/ml/
├── app/
│   ├── main.py                  # FastAPI app + lifespan (load model set, warm up)
│   ├── api/v1/                  # analyze.py batch.py segment.py explain.py verify.py embed.py models.py
│   ├── api/health.py            # /healthz /readyz
│   ├── core/                    # config.py security.py errors.py logging.py telemetry.py limits.py
│   ├── schemas/                 # Pydantic request/response models (snake_case)
│   ├── pipeline/                # detect.py parse.py segment.py normalize.py tokenize.py features.py rules/
│   ├── models/                  # registry.py codebert_onnx.py xgb.py gbm.py calibrate.py ensemble.py risk.py
│   ├── findings/                # build.py dedupe.py fingerprint.py categories.py
│   ├── explain/                 # shap_tree.py ig_client.py
│   ├── explain_worker/          # ml-explain process: ig_codebert.py server.py (UNIX socket)
│   ├── verify/                  # patch.py checks.py
│   └── embed/                   # embedder.py
├── tests/                       # unit/ api/ contract/ golden/ fixtures/ models/ (tiny fixture models)
├── bench/bench_inference.py     # latency benchmark (MODEL_EVALUATION §8)
├── Dockerfile  pyproject.toml  uv.lock
ml-research/
├── data/                        # download_*.py prepare.py checksums.json (raw/ interim/ processed/ git-ignored)
├── train/                       # trees.py codebert.py (+ notebooks/codebert_finetune.ipynb)
├── export/                      # onnx_export.py quantize.py parity.py
├── calibrate/                   # fit.py
├── ensemble/                    # weights.py thresholds.py
├── eval/                        # benchmark.py gate.py slices.py stats.py
├── registry/                    # build_bundle.py verify_bundle.py publish.py
├── reports/                     # generated reports (committed: markdown/json only)
└── pyproject.toml  uv.lock      # depends on ../apps/ml (path) for pipeline code
```

---

## 5. Data Flow per Request (summary)

```
Gateway ──POST /v1/analyze──▶ auth ▶ limits ▶ detect ▶ parse ▶ segment ▶ fast rules ▶ features ▶ tokenize
                                    ▶ XGB + GB (vectorized) ▶ CodeBERT (batched windows) ▶ calibrate ▶ ensemble
                                    ▶ risk ▶ findings + fingerprints ▶ response (model_set, timings)
```

Full step-by-step contract and budgets: [INFERENCE_PIPELINE](INFERENCE_PIPELINE.md).

---

## 6. Architectural Rules

| ID | Rule |
|---|---|
| MA-1 | No database, cache or network client in `apps/ml` (except the local UNIX socket to `ml-explain`) |
| MA-2 | All CPU-heavy work runs off the event loop (`run_in_threadpool` / dedicated executor) so health checks stay responsive |
| MA-3 | Model objects are loaded once per worker at startup (lifespan) and treated as read-only |
| MA-4 | Every response includes `model_set`; every model file is hash-verified before use ([MODEL_REGISTRY §5](MODEL_REGISTRY.md)) |
| MA-5 | User code is never logged, traced or written to disk; only sizes, hashes and timings |
| MA-6 | No `pickle`/`joblib` load from any path other than the verified model directory |
| MA-7 | Adding a model MUST NOT require Gateway changes beyond display names (NFR-MNT-06): models are listed in the manifest and the ensemble config |
| MA-8 | CI uses tiny fixture models with real interfaces; real model sets are tested on release PRs only |

---

## 7. Dependencies (pinned majors)

Runtime: FastAPI 0.168, Uvicorn 0.57 / Gunicorn 27, Pydantic 2 + pydantic-settings, ONNX Runtime 1.32, Transformers 5.27 (tokenizer only at runtime), XGBoost 3.4, scikit-learn 1.10, SHAP 0.54, py-tree-sitter 0.27.0 + four pinned grammar wheels (tree-sitter-c, -cpp, -python, -javascript), lizard, radon, NumPy 2.5, joblib, PyJWT, structlog, prometheus-client, OpenTelemetry. `ml-explain` adds PyTorch 2.15 (CPU) + Captum 0.9. Research adds datasets, MLflow, Optuna, Optimum + onnx. Source: [TECH_STACK §5](../architecture/TECH_STACK.md).

---

## 8. Commands

| Task | Command (from `apps/ml` unless noted) |
|---|---|
| Install | `uv sync` |
| Dev server with fixture models | `MODEL_DIR=tests/models uv run fastapi dev app/main.py --port 8000` |
| Dev server with a real model set | `MODEL_DIR=/path/to/model-set uv run fastapi dev app/main.py --port 8000` |
| Lint / types | `uv run ruff check . && uv run ruff format --check . && uv run mypy app` |
| Tests | `uv run pytest` · contract only: `uv run pytest tests/contract` |
| Latency benchmark | `uv run python bench/bench_inference.py --model-dir $MODEL_DIR --n 1000` |
| Build image | `docker build -t codesentinel-ml --build-arg MODEL_SET=2027.01.0 .` |
| Research environment | `cd ml-research && uv sync` (pipeline steps in [MODEL_TRAINING §8](MODEL_TRAINING.md)) |
