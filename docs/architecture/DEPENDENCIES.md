# Dependencies & Compatibility: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-13 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Versions checked | 2026-12-16, latest stable on npm / PyPI at that date |
| Related | [TECH_STACK](TECH_STACK.md) · [SECURITY §8](SECURITY.md) · [ADR-0026](ADR/0026-runtime-and-toolchain-versions.md) |

---

## 1. Policy

| Rule | Detail |
|---|---|
| Pinning | Exact versions in `pnpm-lock.yaml` and `uv.lock`; manifests use caret ranges only for the baseline major |
| Minimalism | Add a dependency only if it saves meaningful work **and** is maintained (release in the last 12 months) and widely used |
| Licences | Allowed: MIT, ISC, BSD-2/3, Apache-2.0, 0BSD, Python-2.0, MPL-2.0 (file-level). **Review required:** LGPL (used as separate executables only), any custom licence. **Not allowed:** GPL/AGPL in linked code, non-commercial-only data licences in shipped artefacts unless the project stays non-commercial and the licence permits hosting |
| Updates | Renovate weekly: patch/minor auto-PRs; majors grouped monthly with an ADR note |
| Security | `pnpm audit` / `pip-audit` / Trivy in CI; critical within 7 days, high within 30 days (SP-09) |
| SBOM | CycloneDX SBOM generated per image in CI (`syft` or `cyclonedx` tooling) and attached to releases |
| Licence check | `license-checker`-style scan (JS) and `pip-licenses` (Python) in CI against the allow-list |

Licences in the tables below are the ones commonly published for each project. **The CI licence scan is authoritative**; mismatches update this document.

---

## 2. Runtime Compatibility Matrix

| Component | Required | Baseline | Notes |
|---|---|---|---|
| Node.js | Next 16: ≥ 20.9 | **26.x LTS** | CI matrix: 26 and 24 |
| Python | PyTorch 2.15: 3.11–3.15 | **3.13.x** | All ML libraries have 3.13 wheels; 3.14 possible later |
| TypeScript | typescript-eslint 8.x: `>=4.8.4 <6.1.0` | **6.0.3** | TS 7.0 blocked until typescript-eslint supports it ([ADR-0026](ADR/0026-runtime-and-toolchain-versions.md)) |
| React | Next 16 peer: `^18.2 \|\| ^19` | **19.3.x** | |
| MongoDB driver | Better Auth peer: `mongodb ^6 \|\| ^7`; Mongoose 9 bundles its own driver | **mongodb 7.x** | Use a single driver version across Web and Gateway (pnpm `overrides` if needed) |
| MongoDB server | Atlas | **8.x** | Vector Search on supported tiers |
| Redis server | BullMQ needs Lua, blocking commands, pub/sub | **7.x / 8.x** | Not compatible with HTTP-only Redis APIs |
| ONNX opset | ORT 1.32 | Opset used by Optimum export (record in model card) | Export and runtime versions pinned together |
| XGBoost model format | UBJSON (`.ubj`) | Saved with 3.4.x | Load with the same major |
| scikit-learn model | joblib pickle | Saved with 1.10.x | **Must** load with the same minor; pickle compatibility is version-bound |
| CUDA (training only) | Notebook-provided | Whatever the free notebook provides | Training is not part of the runtime |

---

## 3. Web Service Dependencies

| Package | Version | Type | Purpose | Licence |
|---|---|---|---|---|
| next | 16.5.x | runtime | Framework | MIT |
| react, react-dom | 19.3.x | runtime | UI | MIT |
| better-auth | 1.7.x | runtime | Auth (Google, sessions, JWT, admin) | MIT |
| mongodb | 7.x | runtime | Better Auth adapter driver | Apache-2.0 |
| ioredis | 6.x | runtime | Better Auth secondary storage | MIT |
| @tanstack/react-query | 5.x | runtime | Server state | MIT |
| zustand | 5.x | runtime | UI state | MIT |
| zod | 4.x | runtime | Validation | MIT |
| react-hook-form | 7.x | runtime | Forms | MIT |
| @monaco-editor/react | 4.7.x | runtime | Editor wrapper | MIT |
| monaco-editor | 0.58.x | runtime | Editor | MIT |
| recharts | 3.x | runtime | Charts | MIT |
| d3 (hierarchy, scale) | 7.x | runtime | Treemap | ISC |
| @tanstack/react-virtual | 3.x | runtime | Virtual lists | MIT |
| cmdk | 1.x | runtime | Command palette | MIT |
| sonner | 2.x | runtime | Toasts | MIT |
| next-themes | 0.4.x | runtime | Theme | MIT |
| lucide-react | 1.x | runtime | Icons | ISC |
| @radix-ui/* (via shadcn) | 1.x | runtime | Primitives | MIT |
| tailwindcss | 4.3.x | build | Styling | MIT |
| shadcn (CLI) | 4.x | dev | Component scaffolding | MIT |
| openapi-typescript | 7.x | dev | Types from OpenAPI | MIT |
| @opentelemetry/* | sdk-node 0.302.x | runtime | Tracing | Apache-2.0 |

## 4. Gateway Dependencies

| Package | Version | Type | Purpose | Licence |
|---|---|---|---|---|
| express | 5.3.x | runtime | HTTP | MIT |
| mongoose | 9.x | runtime | ODM | MIT |
| ioredis | 6.x | runtime | Redis | MIT |
| bullmq | 6.x | runtime | Queues | MIT |
| zod | 4.x | runtime | Validation | MIT |
| jose | 6.x | runtime | JWT/JWKS | MIT |
| undici | 8.x | runtime | HTTP client to ML | MIT |
| opossum | 10.x | runtime | Circuit breaker | Apache-2.0 |
| helmet | 9.x | runtime | Headers | MIT |
| cors | 2.8.x | runtime | CORS | MIT |
| pino, pino-http | 10.x / 11.x | runtime | Logs | MIT |
| prom-client | 15.x | runtime | Metrics | Apache-2.0 |
| multer | 2.x | runtime | Multipart | MIT |
| yauzl | 3.x | runtime | ZIP reading | MIT |
| @octokit/app, /rest, /webhooks | 16.x / 22.x / 14.x | runtime | GitHub | MIT |
| pdfkit | 0.21.x | runtime | PDF | MIT |
| @types/sarif | 2.1.x | dev | SARIF types | MIT |
| @opentelemetry/sdk-node, auto-instrumentations-node | 0.302.x / 0.84.x | runtime | Tracing | Apache-2.0 |

## 5. ML Service Dependencies

| Package | Version | Type | Purpose | Licence |
|---|---|---|---|---|
| fastapi | 0.168.x | runtime | API | MIT |
| uvicorn | 0.57.x | runtime | ASGI server | BSD-3-Clause |
| gunicorn | 27.x | runtime | Process manager | MIT |
| pydantic, pydantic-settings | 2.14.x / 2.16.x | runtime | Validation, config | MIT |
| onnxruntime | 1.32.x | runtime | CodeBERT inference | MIT |
| transformers (tokenizer only at runtime) | 5.27.x | runtime | Tokenizer | Apache-2.0 |
| torch (CPU wheel; explain worker only) | 2.15.x | runtime (optional) | Integrated Gradients | BSD-3-Clause |
| captum | 0.9.x | runtime (optional) | IG | BSD-3-Clause |
| xgboost | 3.4.x | runtime | Tree model | Apache-2.0 |
| scikit-learn | 1.10.x | runtime | GBM, calibration | BSD-3-Clause |
| shap | 0.54.x | runtime | Tree SHAP | MIT |
| numpy, pandas, joblib | 2.5.x / 3.1.x / 1.6.x | runtime | Numerics, persistence | BSD-3-Clause |
| tree-sitter | 0.27.0 | runtime | Parsing | MIT |
| pyyaml | >=6.0.5,<7 | runtime (`apps/ml`) | Loads the rule pack files with `safe_load` only (T-MLS-003) | MIT |
| tree-sitter-c, tree-sitter-cpp, tree-sitter-python, tree-sitter-javascript | 0.24.2 / 0.23.4 / 0.25.0 / 0.25.0 | runtime | Grammars (pinned exactly; installed offline, no runtime download) | MIT (checked on PyPI, tree-sitter org) |
| lizard, radon | 1.26.x / 6.0.x | runtime | Metrics | MIT |
| semgrep (engine CLI) | 1.189.x | runtime (async path) | Rules | LGPL-2.1 engine, run as a separate executable; **rule sets have their own licences** (A-12) |
| bandit | 1.9.x | runtime (async path) | Python rules | Apache-2.0 |
| faiss-cpu | 1.16.x | runtime (fallback) | Vector index | MIT |
| pyjwt | 2.15.x | runtime | Service JWT | MIT |
| structlog | 26.x | runtime | Logs | MIT / Apache-2.0 |
| prometheus-client | 0.27.x | runtime | Metrics | Apache-2.0 |
| opentelemetry-sdk (+ FastAPI instrumentation) | 1.46.x | runtime | Tracing | Apache-2.0 |
| optimum, onnx | 2.3.x / 1.23.x | build (export) | ONNX export + INT8 | Apache-2.0 |
| datasets, mlflow, optuna | 5.2.x / 3.18.x / 5.1.x | research | Data, tracking, tuning | Apache-2.0 / Apache-2.0 / MIT |
| pyarrow | 26.0.1 (exact) | research (`ml-research` only) | Reads the Devign Parquet files and writes the split meta files (T-MLD-002) | Apache-2.0 |
| xgboost | 3.4.1 (exact; released 2026-08-15) | research (`ml-research` only) | XGBoost training (T-MLD-004); serving adds it in T-MLS-004 / T-MLD-008 | Apache-2.0 |
| scikit-learn | 1.10.0 (exact; released 2026-12-09) | research (`ml-research` only) | Gradient Boosting, grouped CV, metrics (T-MLD-004). `model.joblib` loads only with this exact version, so serving must pin the same one | BSD-3-Clause |
| optuna | >=5.1.0,<6 (5.1.0 released 2026-11-16) | research (`ml-research` only) | Hyperparameter search with an SQLite study (T-MLD-004) | MIT |
| mlflow-skinny | >=3.18.2,<4 (3.18.2 released 2026-12-17) | research (`ml-research` only) | Local run tracking (`mlruns/`, git-ignored; the file store needs `MLFLOW_ALLOW_FILE_STORE=true`) (T-MLD-004) | Apache-2.0 |
| torch | 2.15.0 (exact; released 2026-10-28) | research (`ml-research` only) | CodeBERT fine-tuning (T-MLD-005). On Linux it comes from the PyTorch CPU wheel index (`[tool.uv.sources]`, `explicit = true`, so no other package can come from it); macOS uses PyPI. The GPU notebook uses the platform's CUDA build and records its version in `stage.json` | Apache-2.0 AND Apache-2.0 WITH LLVM-exception AND BSD-2-Clause AND BSD-3-Clause AND BSL-1.0 AND ISC AND MIT AND Zlib (PyPI licence expression) |
| transformers | 5.27.1 (exact; released 2026-12-11) | research (`ml-research` only) | CodeBERT model classes and the one-off `tokenizer.json` export (T-MLD-005). Pulls tokenizers 0.23.3, safetensors 0.8.0 and huggingface-hub 2.8.0 | Apache-2.0 |
| regex, filelock, typer (constraints) | `<2026.12.19`, `<4.7.0`, `<0.29.5` | research (`ml-research` only), transitive | Releases under two days old when torch and transformers were added are held back with `constraint-dependencies` (T-MLD-005); lift them in a later update | Apache-2.0 AND CNRI-Python / MIT / MIT |
| numpy (research pin) | 2.5.5 (exact) | research (`ml-research` only) | MinHash signatures and the exhaustive overlap scan (T-MLD-002) | BSD-3-Clause (the wheel also bundles 0BSD, MIT, Zlib and CC0 parts) |

**Image size:** installing the full `torch` wheel pushes the ML image past NFR-PORT-05 (≤ 2.5 GB). Options: (a) the CPU-only wheel index; (b) build a separate `ml-explain` image with torch and keep the main `ml` image torch-free. **(b) is preferred** ([ADR-0017](ADR/0017-codebert-attribution.md)).

## 5a. AI Layer Dependencies (Phase 3)

| Package | Version | Service | Purpose | Licence |
|---|---|---|---|---|
| @anthropic-ai/sdk | 1.21.x | Gateway | Claude API client | MIT |
| voyageai (npm) | 0.6.x | Gateway | Embeddings/rerank via Atlas API | MIT **(verify)** |
| @google/genai | 3.10.x | Gateway (optional) | Second provider for code-free tasks | Apache-2.0 **(verify)** |
| anthropic (PyPI) | 2.21.x | Evals | Batch judges | MIT |
| voyageai (PyPI) | 0.6.x | KB ingest, evals | Embeddings | MIT **(verify)** |
| sentence-transformers | 6.3.x | ML | voyage-4-nano local fallback | Apache-2.0 |
| voyage-4-nano weights | — | ML | Local embedding model | Apache-2.0 (model card) |

The voyage-4-nano examples load with `trust_remote_code=True`; pin the exact model revision hash and review the loaded code before deployment (SECURITY T18).

## 6. Tooling (dev only)

| Tool | Version | Purpose | Licence |
|---|---|---|---|
| typescript | 6.0.3 | Types | Apache-2.0 |
| eslint / typescript-eslint / eslint-config-next | 10.x / 8.x / 16.x | Lint | MIT |
| prettier | 3.x | Format | MIT |
| vitest | 5.x | Tests | MIT |
| @redocly/cli | 2.93.x | OpenAPI lint (`packages/contracts`) | MIT |
| ajv / ajv-formats | 8.x / 3.x | JSON Schema validation in the contract harness (`packages/contracts`) | MIT / MIT |
| yaml | 2.x | Load OpenAPI YAML in the contract harness (`packages/contracts`) | ISC |
| supertest | 7.x | HTTP tests | MIT |
| @types/node, @types/express, @types/cors, @types/supertest | 26.x / 5.x / 2.8.x / 7.x | Type definitions for the Gateway (`apps/gateway`, compile time only) | MIT |
| @playwright/test | 1.66.x | E2E | Apache-2.0 |
| testcontainers, @testcontainers/mongodb | 12.x | Ephemeral DBs (Gateway and Web integration tests). pnpm install scripts of its optional native modules (`ssh2`, `cpu-features`) and `protobufjs` stay denied in `pnpm-workspace.yaml` (`allowBuilds`) | MIT |
| jose (Web, dev) | 6.x | Signs ID tokens in the test OIDC provider (`apps/web/test/support/oidc-stub.ts`). The Gateway uses it at runtime (§4) | MIT |
| turbo | 2.11.x | Task runner | MIT |
| pnpm | 12.x | Package manager | MIT |
| ruff, mypy, pytest, httpx | 0.17.x / 2.x / 9.x / 0.29.x | Python quality | MIT / MIT / MIT / BSD-3 |
| jsonschema, pyyaml (+ types-jsonschema, types-pyyaml) | 4.x / 6.x | ML contract tests against `packages/contracts/ml.yaml` (`apps/ml/tests/contract`) | MIT / MIT (stubs Apache-2.0) |
| uv | current | Python packaging | MIT / Apache-2.0 |
| GitHub Actions: actions/checkout, actions/setup-node, pnpm/action-setup, astral-sh/setup-uv, dorny/paths-filter, oasdiff/oasdiff-action; actionlint | pinned by commit SHA in `.github/workflows/ci.yml` / 1.7.x | CI (`ci.yml`): checkout, toolchains, path filters, OpenAPI breaking-change check, workflow lint | MIT (oasdiff-action Apache-2.0) |
| k6 | current | Load testing | AGPL-3.0 (**tool only, not shipped or linked**) |

**Dev-only licence exception (owner decision, T-CON-001):** BlueOak-1.0.0 is allowed for dev-only dependencies, including transitive ones (for example `minimatch` and `@isaacs/nonrecursive-glob-match` under the tooling above), as long as they are not shipped in runtime code. Runtime dependencies still follow the §1 allow-list. The CI licence scan must apply this exception to the dev dependency tree only.

---

## 7. Non-Code Assets (Third-Party Notices)

Terms and allowed use for datasets, base models and KB sources are tracked in [DATASET_LICENSES](../ml/DATASET_LICENSES.md); dependency admission rules in [DEPENDENCY_SECURITY](../security/DEPENDENCY_SECURITY.md).

| Asset | Source | Licence | Status |
|---|---|---|---|
| CodeBERT base weights + tokenizer | `microsoft/codebert-base` | As published on the model card **(verify)** | Fine-tuned derivative shipped in the ML image |
| Devign / CodeXGLUE defect-detection data | CodeXGLUE | As published **(verify)** | Training only; not redistributed |
| Big-Vul | Original authors' release | As published **(verify)** | Training only; not redistributed |
| Corpus snippets in `corpus_units` | Above datasets | Must permit hosting excerpts **(verify)** | Imported only if permitted (C-BUS-04) |
| tree-sitter grammars (c, cpp, python, javascript) | tree-sitter org / maintainers | MIT (checked on PyPI metadata for each pinned wheel) | Shipped |
| Semgrep rule sets | Semgrep registry / community | Rule licence terms vary and may restrict hosted use **(verify)** | Pending A-12; custom rules as fallback ([ADR-0012](ADR/0012-static-analysis-engine.md)) |
| Inter, JetBrains Mono fonts | Google Fonts / JetBrains | SIL OFL 1.1 | Shipped via `next/font` ([DESIGN_SYSTEM](DESIGN_SYSTEM.md)) |
| lucide icons | lucide.dev | ISC | Shipped |

`THIRD_PARTY_NOTICES.md` at the repo root lists all of the above, generated in part from the SBOM.

---

## 8. Known Compatibility Risks

| Risk | Impact | Mitigation |
|---|---|---|
| TS 7 adoption pressure | Missed compile-speed gains | Re-check typescript-eslint support at each R-gate |
| Better Auth minor releases change plugin options | Auth breakage | Pin exact; upgrade with E2E auth tests; wrapper module |
| Two MongoDB drivers (Mongoose's and the standalone one) | Larger bundles, subtle differences | Align versions with pnpm overrides; Web uses only the standalone driver |
| scikit-learn pickle version lock | Model fails to load after upgrade | Pin sklearn exactly in the ML image; re-export models on upgrade; CI loads every model |
| ONNX opset vs ORT version | Load failure | Pin both; CI smoke-loads the model |
| Next.js majors (proxy/middleware, caching defaults) | Behaviour changes | Upgrade only via ADR with an E2E pass |
| Redis provider command restrictions | BullMQ fails | Provider compatibility test in P0 (INTEGRATIONS §5) |
| Node 26 on hosting platforms | Deployment blocked | CI tests on Node 24; switch baseline if needed |
