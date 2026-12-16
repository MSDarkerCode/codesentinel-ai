# Tech Stack: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-02 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Versions checked | 2026-12-16 against the npm and PyPI registries (latest stable at that date) |
| Related | [DEPENDENCIES](DEPENDENCIES.md) · [ARCHITECTURE](ARCHITECTURE.md) · [ADR-0026](ADR/0026-runtime-and-toolchain-versions.md) |

---

## 1. Version Policy

- **Pin exact versions** in lockfiles (`pnpm-lock.yaml`, `uv.lock`). Versions below are the **baseline** selected on 2026-12-16; P0 commits the lockfiles.
- **Runtimes** use LTS / stable lines only (Node LTS, Python with full ML-library support).
- **Minor and patch** updates arrive through automated weekly update PRs and merge when CI is green.
- **Major** upgrades need a short ADR or an ADR amendment.
- When the newest major breaks a peer dependency, the newest *compatible* major is chosen and the reason is recorded (see TypeScript below).

Legend: **★** = core to the resume claim (C-TEC-01, C-TEC-03).

---

## 2. Runtimes & Platforms

| Layer | Choice | Version | Why | Notes |
|---|---|---|---|---|
| JS runtime | **Node.js** ★ | **26.x LTS** | Current LTS line; Next 16 needs ≥ 20.9 | CI also tests 24.x LTS as a fallback if a host lacks 26 |
| Python runtime | **CPython** ★ | **3.13.x** | Supported by PyTorch 2.15 (3.11–3.15), ONNX Runtime, XGBoost, SHAP, Captum | 3.14 possible later once every ML dependency ships wheels |
| Package manager (JS) | **pnpm** | 12.x | Fast, strict, workspace support | via Corepack |
| Package manager (Py) | **uv** | latest stable | Fast resolver, lockfile | `uv.lock` committed |
| Monorepo task runner | **Turborepo** | 2.11.x | Cached builds and test pipelines | [ADR-0004](ADR/0004-monorepo-pnpm-turborepo.md) |
| Containers | **Docker** + Compose | current stable | Local parity, one-command start | Multi-stage builds, non-root |
| Database | **MongoDB Atlas** ★ | 8.x server | Document model, aggregation, Vector Search | Free cluster at launch (C-BUD-02) |
| Cache / queue | **Redis** ★ | 8.x (managed) | Cache, rate limits, BullMQ, pub/sub | Managed provider ([ADR-0021](ADR/0021-hosting-topology.md)) |

---

## 3. Service ①: Web (Next.js)

| Concern | Choice | Version | Why |
|---|---|---|---|
| Framework | **Next.js** ★ (App Router) | 16.5.x | SSR / React Server Components, route handlers as BFF |
| UI library | **React** ★ | 19.3.x | Required by Next 16 |
| Language | **TypeScript** | **6.0.3** | `typescript-eslint` supports `<6.1` today; 7.x deferred ([ADR-0026](ADR/0026-runtime-and-toolchain-versions.md)) |
| Auth | **Better Auth** ★ (Google provider, MongoDB adapter, JWT plugin) | 1.7.x | Maintained successor path for Auth.js; issues JWKS-verifiable JWTs for the Gateway ([ADR-0006](ADR/0006-better-auth-and-gateway-jwt.md)) |
| Styling | **Tailwind CSS** | 4.3.x | Utility-first, CSS-variable tokens |
| Components | **shadcn/ui** (Radix primitives) | CLI 4.x | Accessible primitives, code owned in repo |
| Icons | **lucide-react** | 1.x | Consistent stroke icon set |
| Server state | **TanStack Query** | 5.x | Caching, optimistic updates |
| Client state | **Zustand** | 5.x | Small global UI store |
| Forms | **React Hook Form** + **Zod** | 7.x / 4.x | Typed validation shared with API schemas |
| Code editor | **Monaco** via `@monaco-editor/react` | 4.7.x / monaco 0.58.x | VS Code editor, markers and decorations API |
| Charts | **Recharts** | 3.x | Declarative React charts |
| Treemap / custom viz | **d3** (`d3-hierarchy`, `d3-scale`) | 7.x | Repo heatmap |
| Virtualized lists | **TanStack Virtual** | 3.x | 1,000+ issues smoothly (NFR-PERF-09) |
| Command palette | **cmdk** | 1.x | ⌘K palette (FR-UX-01) |
| Toasts | **sonner** | 2.x | Undo toasts for feedback |
| Theme | **next-themes** | 0.4.x | Light / dark / system (FR-PREF-03) |
| API types | **openapi-typescript** | 7.x | Types generated from Gateway OpenAPI |

---

## 4. Service ②: Gateway (Express) + Worker

| Concern | Choice | Version | Why |
|---|---|---|---|
| Framework | **Express** ★ | 5.3.x | Mature; v5 forwards rejected promises to error middleware |
| Language | TypeScript | 6.0.3 | Shared types with Web |
| Validation | **Zod** | 4.x | Runtime validation + inferred types |
| MongoDB ODM | **Mongoose** ★ | 9.x | Schemas, indexes, lean queries |
| Redis client | **ioredis** | 6.x (version used by BullMQ) | BullMQ compatibility, Lua scripts |
| Job queue | **BullMQ** ★ | 6.x | Retries, backoff, priorities, DLQ ([ADR-0007](ADR/0007-bullmq-job-queue.md)) |
| JWT / JWKS | **jose** | 6.x | Verify Web-issued JWTs via JWKS; sign service JWTs |
| HTTP client (→ ML) | **undici** | 8.x | Connection pooling, timeouts, Node-native |
| Circuit breaker | **opossum** | 10.x | ML client protection (NFR-AVL-03) |
| Security headers | **helmet** | 9.x | CSP, HSTS, etc. |
| CORS | **cors** | 2.8.x | Only the Web origin |
| Logging | **pino** + **pino-http** | 10.x / 11.x | Fast JSON logs |
| Metrics | **prom-client** | 15.x | Prometheus metrics endpoint |
| Uploads | **multer** (memory storage) + **yauzl** | 2.x / 3.x | Size-limited uploads; safe ZIP reading |
| GitHub | **@octokit/app**, **@octokit/rest**, **@octokit/webhooks** | 16.x / 22.x / 14.x | GitHub App auth, API, signature verification |
| SARIF types | **@types/sarif** | 2.1.x | Typed SARIF 2.1.0 builder |
| PDF | **PDFKit** | 0.21.x | Lightweight PDF generation ([ADR-0019](ADR/0019-pdf-generation.md)) |

---

## 5. Service ③: ML (FastAPI)

| Concern | Choice | Version | Why |
|---|---|---|---|
| Framework | **FastAPI** ★ | 0.168.x | Async, typed, auto OpenAPI |
| Server | **Uvicorn** workers under **Gunicorn** | 0.57.x / 27.x | Production process management |
| Validation & settings | **Pydantic** v2 + **pydantic-settings** | 2.14.x / 2.16.x | Fast validation, env config |
| Transformer | **Transformers** (training, tokenizer) | 5.27.x | CodeBERT fine-tuning and tokenizer |
| Deep learning | **PyTorch** | 2.15.x | Training; IG explanations (lazy-loaded) |
| Inference runtime | **ONNX Runtime** (CPU) ★ | 1.32.x | Fast CPU inference ([ADR-0009](ADR/0009-cpu-inference-onnx-int8.md)) |
| Export / quantization | **Optimum** + **onnx** | 2.3.x / 1.23.x | ONNX export, dynamic INT8 |
| Gradient boosting | **XGBoost** ★ | 3.4.x | Tree model #1 |
| Classical ML | **scikit-learn** ★ | 1.10.x | GradientBoostingClassifier, calibration, metrics |
| Explainability | **SHAP** / **Captum** | 0.54.x / 0.9.x | Tree SHAP; Integrated Gradients ([ADR-0017](ADR/0017-codebert-attribution.md)) |
| Parsing | **py-tree-sitter** + **tree-sitter-language-pack** | 0.27.x / 2.2.x | Multi-language ASTs |
| Code metrics | **lizard**, **radon** | 1.26.x / 6.0.x | Complexity, Halstead |
| Static rules | **Semgrep** (engine), **Bandit** | 1.189.x / 1.9.x | Pending rule-licence check ([ADR-0012](ADR/0012-static-analysis-engine.md)) |
| Vector index (fallback) | **faiss-cpu** | 1.16.x | If Atlas Vector Search unavailable ([ADR-0018](ADR/0018-vector-search.md)) |
| Numerics | **NumPy**, **pandas**, **joblib** | 2.5.x / 3.1.x / 1.6.x | Data handling, model persistence |
| JWT | **PyJWT** | 2.15.x | Verify service JWTs |
| Logging | **structlog** | 26.x | JSON logs |
| Metrics / tracing | **prometheus-client**, **opentelemetry-sdk** (+ FastAPI instrumentation) | 0.27.x / 1.46.x | Metrics and traces |

### 5.1 ML research tooling (not deployed)

| Tool | Version | Use |
|---|---|---|
| **datasets** (Hugging Face) | 5.2.x | Load and prepare datasets |
| **MLflow** | 3.18.x | Experiment tracking, model artefacts |
| **Optuna** | 5.1.x | Hyperparameter search for tree models |
| Jupyter | current | Notebooks for EDA and benchmarks |
| Compute | Free GPU notebooks + laptop CPU | C-TEC-07, C-BUD-04 |

---

## 5a. AI Layer (Phase 3)

| Concern | Choice | Version | Why |
|---|---|---|---|
| LLM (primary / escalation) | **Claude Haiku 5.5** / **Claude Sonnet 5.5** via Anthropic API | `claude-haiku-5-5`, `claude-sonnet-5-5` | Cost, structured outputs, tool use ([ADR-0028](ADR/0028-primary-llm-claude-haiku.md)) |
| LLM SDK | `@anthropic-ai/sdk` (Gateway), `anthropic` (evals) | 1.21.x / 2.21.x | Official SDKs |
| Embeddings / rerank | Voyage `voyage-4`, `voyage-4-lite`, `voyage-code-4`, `rerank-3-lite` via Atlas Embedding & Reranking API; `voyage-4-nano` local fallback | `voyageai` 0.6.x (TS & Python) | Retrieval-grade, shared embedding space ([ADR-0029](ADR/0029-embeddings-voyage.md)) |
| Vector + lexical search | Atlas Vector Search + Atlas Search | — | Existing cluster ([ADR-0030](ADR/0030-knowledge-store-and-index-budget.md)) |
| Local embedding runtime | sentence-transformers / ONNX Runtime (ML service) | 6.3.x / 1.32.x | voyage-4-nano on CPU |
| Optional second provider | `@google/genai` (code-free tasks only) | 3.10.x | OQ-25, [ADR-0035](ADR/0035-ai-consent-and-provider-policy.md) |

Details: [docs/ai/](../ai/AI_SYSTEM_DESIGN.md).

---

## 6. Quality & Delivery Tooling

| Concern | JS / TS | Python |
|---|---|---|
| Lint | **ESLint 10** (flat config) + **typescript-eslint 8.x** + `eslint-config-next` | **Ruff** 0.17.x |
| Format | **Prettier** 3.x | Ruff formatter |
| Types | `tsc` (TypeScript 6.0.3), `strict` | **mypy** 2.x |
| Unit / integration tests | **Vitest** 5.x (Web + Gateway), **Supertest** 7.x | **pytest** 9.x, **httpx** 0.29.x |
| Containers in tests | **Testcontainers** 12.x | Testcontainers (Python) |
| E2E | **Playwright** 1.66.x | — |
| Load tests | **k6** | — |
| Security | `pnpm audit`, **Trivy**, **Gitleaks**, **OWASP ZAP** baseline | **pip-audit**, **Bandit** (on own code) |
| Accessibility | **axe-core** (Playwright), Lighthouse CI | — |
| Dependency updates | **Renovate** (or Dependabot) weekly | same |
| CI/CD | **GitHub Actions** | same |

---

## 7. Observability Stack

| Signal | Producer | Transport | Backend (proposed) |
|---|---|---|---|
| Traces | OpenTelemetry SDKs (Node `@opentelemetry/sdk-node` 0.302.x, Python `opentelemetry-sdk` 1.46.x) | OTLP/HTTP | Managed Grafana stack free tier, or Jaeger locally |
| Metrics | prom-client / prometheus-client | Prometheus scrape or OTLP | Same |
| Logs | pino / structlog (JSON to stdout) | Host log drain or OTLP | Same |
| Uptime | External HTTP probe | HTTPS | Free uptime monitor |
| Frontend errors | Next.js error boundaries → Gateway `/client-errors` (optional Sentry) | HTTPS | Same backend |

Details: [LOGGING_MONITORING](LOGGING_MONITORING.md), [ADR-0023](ADR/0023-observability-stack.md). Provider free-tier limits must be checked before use (C-BUD-02).

---

## 8. Hosting (proposed)

| Component | Target | Decision |
|---|---|---|
| Web | Vercel (Hobby, non-commercial) | [ADR-0021](ADR/0021-hosting-topology.md) |
| Gateway API, Worker, ML | One container host with private networking, region near India | Chosen by spike in P0 (OQ-09) |
| MongoDB | Atlas, Mumbai region | [ADR-0005](ADR/0005-mongodb-redis-persistence.md) |
| Redis | Managed Redis, same region | [ADR-0021](ADR/0021-hosting-topology.md) |

---

## 9. Considered and Rejected

| Option | For | Why not (now) |
|---|---|---|
| Auth.js / NextAuth v5 | Familiar, earlier plan | v5 still in beta; project now steers new users to Better Auth ([ADR-0006](ADR/0006-better-auth-and-gateway-jwt.md)) |
| TypeScript 7.x | Much faster native compiler | Breaks `typescript-eslint` peer range today; revisit at R2 |
| gRPC between Gateway and ML | Faster for batches | Violates REST/JSON constraint C-TEC-02; tooling overhead |
| Kafka / RabbitMQ | Stronger messaging | Redis + BullMQ is enough and is already required |
| PostgreSQL + pgvector | Relational integrity | Stack fixed to MongoDB (C-TEC-01) |
| Jest | Popular | Vitest is faster and shares config with Vite-based tooling; one runner for Web and Gateway |
| axios | Familiar | undici is Node-native and gives finer pool and timeout control |
| TorchServe / Triton | Production model serving | Too heavy for 2 vCPU / 4 GB; FastAPI + ONNX Runtime is enough |
| Celery (Python queue) | Python-native jobs | The orchestrator is Node; ML stays stateless and request/response |
| WebSockets | Bidirectional | Only server→client progress is needed; SSE is simpler and HTTP-native |
