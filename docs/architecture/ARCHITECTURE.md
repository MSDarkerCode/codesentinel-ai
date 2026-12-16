# Architecture: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-01 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Status | For review |
| Inputs | [Requirements set](../requirements/PROJECT_BRIEF.md) (Phase 1) |
| Related | [SYSTEM_DESIGN](SYSTEM_DESIGN.md) · [TECH_STACK](TECH_STACK.md) · [DATA_FLOW](DATA_FLOW.md) · [ADR index](ADR/README.md) |

---

## 1. Purpose and Reading Order

This document gives the **big picture**: the system's context, its parts and how they are deployed, and the principles that hold it together. Details live in the other Phase 2 documents:

| If you want… | Read |
|---|---|
| Which technologies and versions | [TECH_STACK](TECH_STACK.md), [DEPENDENCIES](DEPENDENCIES.md) |
| How each service works inside | [SYSTEM_DESIGN](SYSTEM_DESIGN.md) |
| Data model | [DATABASE_SCHEMA](DATABASE_SCHEMA.md) |
| Endpoints and payloads | [API_SPECIFICATION](API_SPECIFICATION.md) |
| Step-by-step request paths | [DATA_FLOW](DATA_FLOW.md) |
| Sign-in, tokens, roles | [AUTHENTICATION](AUTHENTICATION.md) |
| Threats and controls | [SECURITY](SECURITY.md) |
| Errors, retries, degradation | [ERROR_HANDLING](ERROR_HANDLING.md) |
| Logs, metrics, traces, alerts | [LOGGING_MONITORING](LOGGING_MONITORING.md) |
| Capacity and growth | [SCALABILITY](SCALABILITY.md) |
| Google, GitHub and other providers | [INTEGRATIONS](INTEGRATIONS.md) |
| UI tokens and components | [DESIGN_SYSTEM](DESIGN_SYSTEM.md) |
| Why decisions were made | [ADR/](ADR/README.md) |

---

## 2. Architectural Drivers

### 2.1 Key requirements that shape the architecture

| Driver | Source | Architectural response |
|---|---|---|
| Three services over REST/JSON | C-TEC-02, OBJ-1 | Web, Gateway, ML as separate deployables ([ADR-0002](ADR/0002-three-services-rest-json.md)) |
| CPU-only inference, 2 vCPU / 2–4 GB RAM | C-TEC-04, C-TEC-05 | ONNX Runtime INT8 CodeBERT, batching, caching ([ADR-0009](ADR/0009-cpu-inference-onnx-int8.md)) |
| Snippet p95 ≤ 3 s; cached ≤ 150 ms | NFR-PERF-01, -02 | Sync path for snippets, content-hash cache in Redis |
| Large scans with live progress | FR-ANL-08, -09 | BullMQ jobs + worker process + SSE ([ADR-0007](ADR/0007-bullmq-job-queue.md), [ADR-0008](ADR/0008-live-progress-sse.md)) |
| Rules-only results when ML is down | FR-ANL-12, NFR-AVL-02 | Rules run in the gateway path's fallback; circuit breaker |
| Persistent memory on two stores | OBJ-5 | Redis = short-term, MongoDB Atlas = long-term ([ADR-0005](ADR/0005-mongodb-redis-persistence.md)) |
| Google OAuth 2.0 | FR-AUTH-01 | Better Auth in the web service; gateway verifies short-lived JWTs ([ADR-0006](ADR/0006-better-auth-and-gateway-jwt.md)) |
| Free-tier budget | C-BUD-01, -02 | Managed services, single region, aggressive TTLs, opt-in code storage |
| Solo developer, 10 weeks | C-TIME-01, -02 | Monorepo, shared schemas, managed services, few moving parts |
| Never execute user code | C-TEC-09, NFR-SEC-06 | Parse and tokenize only; no sandbox runtime anywhere |

### 2.2 Quality attribute priorities

When attributes conflict, decisions follow this order:

1. **Security & privacy**: user code and identity are protected first.
2. **Correctness & honesty**: results are reproducible and limits are stated.
3. **Responsiveness**: snippet feedback within seconds.
4. **Cost**: stay within free tiers.
5. **Scalability**: horizontal scaling is possible but not pre-built.

---

## 3. Architectural Principles

| # | Principle | In practice |
|---|---|---|
| AP-1 | **One public door** | Only the Gateway exposes a business API. ML is private. Web talks to Gateway server-side. |
| AP-2 | **Stateless compute** | No service keeps user state in memory between requests; Redis and MongoDB hold all state. |
| AP-3 | **Contracts first** | OpenAPI is the source of truth for Gateway and ML APIs; types are generated from it. |
| AP-4 | **Fail soft** | Lose ML → still return rules. Lose Redis cache → still serve from source. Lose SSE → poll. |
| AP-5 | **Everything versioned** | APIs (`/v1`), models (semver), rule packs (date), cache keys (include versions). |
| AP-6 | **Least data** | Store metadata, not code, unless the user opts in. Minimal OAuth scopes. |
| AP-7 | **Observable by default** | Every request carries a request ID and trace context across all services. |
| AP-8 | **Boring where possible** | Mature libraries and managed services; novelty is reserved for the ML and UX. |

---

## 4. System Context (C4 Level 1)

```mermaid
flowchart TB
    dev([Developer<br/>P1, P2, P3])
    guest([Guest / Evaluator<br/>P4])
    admin([Admin<br/>P5])

    cs[["CodeSentinel AI<br/>Analyzes code with rules + 3 ML models,<br/>explains findings, remembers history"]]

    google[(Google Identity<br/>OAuth 2.0 / OIDC)]
    github[(GitHub<br/>Repos, PRs, Webhooks)]
    atlas[(MongoDB Atlas)]
    redis[(Managed Redis)]
    hf[(Hugging Face Hub<br/>training only)]
    obs[(Observability<br/>backend)]

    dev -->|Uses via browser| cs
    guest -->|Tries demo| cs
    admin -->|Operates| cs
    cs -->|Sign-in| google
    cs <-->|Read code, post comments, receive events| github
    cs -->|Stores long-term data| atlas
    cs -->|Cache, sessions, queue, pub/sub| redis
    cs -.->|Exports telemetry| obs
    hf -.->|Base model weights at training time| cs
```

---

## 5. Containers (C4 Level 2)

```mermaid
flowchart LR
    subgraph Browser
        UI[React UI<br/>Next.js client components]
    end

    subgraph WEB["① Web Service (Next.js 16, Node 26)"]
        RSC[Server Components<br/>+ Route Handlers BFF]
        AUTH[Better Auth<br/>/api/auth/*]
    end

    subgraph GW["② Gateway Service (Express 5, Node 26)"]
        API[REST API /api/v1]
        SSE[SSE endpoint]
        HOOK[GitHub webhook receiver]
        WRK[Worker process<br/>BullMQ consumers]
    end

    subgraph ML["③ ML Service (FastAPI, Python 3.13) — private"]
        PIPE[Parse · Rules · Features]
        INF[CodeBERT ONNX · XGBoost · GBM<br/>Calibrate · Ensemble]
        EXP[SHAP · Integrated Gradients · Embeddings]
    end

    REDIS[(Redis)]
    MONGO[(MongoDB Atlas)]
    GOOGLE[[Google]]
    GITHUB[[GitHub]]

    UI <-->|HTTPS, cookies| RSC
    UI -->|OAuth redirect| AUTH
    AUTH <--> GOOGLE
    AUTH <-->|users, sessions, JWKS| MONGO
    AUTH <-->|session cache| REDIS
    RSC -->|REST/JSON + JWT| API
    UI -.->|EventSource + stream token| SSE
    API <--> REDIS
    API <--> MONGO
    API -->|REST/JSON + service JWT| PIPE
    API -->|enqueue| REDIS
    REDIS -->|jobs| WRK
    WRK -->|REST/JSON batches| PIPE
    WRK <--> MONGO
    WRK -->|progress pub/sub| REDIS
    REDIS -->|events| SSE
    GITHUB -->|webhooks| HOOK
    WRK <-->|contents, comments| GITHUB
    PIPE --> INF --> EXP
```

### 5.1 Container responsibilities

| # | Container | Runtime | Owns | Does not own |
|---|---|---|---|---|
| ① | **Web** | Next.js 16 on Node 26 | UI, routing, sign-in (Better Auth), identity collections (`user`, `session`, `account`, `verification`, `jwks`), BFF calls to Gateway | Domain data, business rules, ML |
| ② | **Gateway** (API process) | Express 5 on Node 26 | Public REST API, authZ, rate limits, quotas, caching, idempotency, scans / issues / feedback / preferences / history, exports, GitHub webhooks, SSE | Identity creation, model inference |
| ② | **Gateway** (Worker process) | Same codebase and image, separate process | Async jobs: uploads, repo scans, PR reviews, deletions, aggregates | HTTP serving |
| ③ | **ML** | FastAPI on Python 3.13 | Parsing, segmentation, static rules, features, inference, calibration, ensemble, explanations, embeddings, model registry | Persistence of user data (stateless) |
| — | **Redis** | Managed Redis | Cache, rate-limit counters, sessions cache, BullMQ queues, pub/sub, short-term memory | Anything that must survive a flush |
| — | **MongoDB Atlas** | Managed | All long-term data, vector index | Hot-path caching |

> The **worker** is part of the Gateway service: same code, same image, a different start command. The platform therefore has **three services** (C-TEC-02) and four processes.

### 5.2 Communication matrix

| From → To | Protocol | Auth | Sync / Async | Timeout |
|---|---|---|---|---|
| Browser → Web | HTTPS | Session cookie (HttpOnly) | Sync | — |
| Web → Google | HTTPS (OIDC) | Client ID/secret, PKCE | Sync | 10 s |
| Web (server) → Gateway | HTTPS REST/JSON | Bearer JWT (5 min, `aud=codesentinel-gateway`) | Sync | 20 s |
| Browser → Gateway SSE | HTTPS `text/event-stream` | Single-use stream token (60 s, job-scoped) | Stream | idle 15 s heartbeat |
| Gateway → ML | HTTP(S) on private network | Service JWT (60 s, `aud=codesentinel-ml`) | Sync | 15 s (snippet) / 60 s (batch) |
| Worker → ML | Same as above | Same | Sync per batch | 60 s |
| Gateway/Worker → Redis | TLS | ACL user + password | Sync | 2 s |
| Web/Gateway/Worker → MongoDB | TLS (SRV) | SCRAM user per service | Sync | 5 s |
| GitHub → Gateway | HTTPS webhook | HMAC-SHA256 signature | Async (202) | respond < 10 s |
| Worker → GitHub | HTTPS REST | GitHub App installation token | Sync | 10 s |

---

## 6. Components (C4 Level 3, summary)

Full component design is in [SYSTEM_DESIGN](SYSTEM_DESIGN.md). Summary:

| Service | Components |
|---|---|
| Web | App Router pages · Better Auth server + client · BFF route handlers · Gateway client (generated from OpenAPI) · TanStack Query cache · Zustand UI store · Monaco editor module · Chart module · Design-system components |
| Gateway API | HTTP middleware chain · Auth (JWKS verifier) · Rate limiter · Idempotency store · Analysis orchestrator · Cache service · ML client (circuit breaker) · Scan / Issue / Feedback / Preference / History repositories · Memory service · Export service (JSON / SARIF / PDF) · GitHub webhook handler · SSE broker · Admin module |
| Gateway Worker | Queue consumers (`analysis`, `pr-review`, `maintenance`) · File source adapters (upload, GitHub) · Batch planner · Aggregator · Progress publisher |
| ML | API routers · Language detector · Parser + segmenter (tree-sitter) · Rule engine adapter · Feature extractor · Model registry · Inference runners (ONNX, XGBoost, sklearn) · Calibrators · Ensemble · Risk scorer · Explainers (SHAP, IG) · Embedder |

---

## 7. Deployment View

```mermaid
flowchart TB
    subgraph Edge["Vercel (region: Mumbai where available)"]
        web[Web: Next.js]
    end
    subgraph Host["Container host (single region, private network) — ADR-0021"]
        gw[Gateway API<br/>2 vCPU / 2 GB]
        wk[Gateway Worker<br/>1–2 vCPU / 1 GB]
        ml[ML Service<br/>2 vCPU / 4 GB]
    end
    subgraph Data["Managed data (same region)"]
        mdb[(MongoDB Atlas)]
        rds[(Redis)]
    end
    subgraph Tele["Observability"]
        otel[OTLP endpoint<br/>logs · metrics · traces]
        up[Uptime monitor]
    end

    web -->|HTTPS| gw
    gw -->|private| ml
    wk -->|private| ml
    gw --- rds
    wk --- rds
    gw --- mdb
    wk --- mdb
    web --- mdb
    web --- rds
    gw -.-> otel
    wk -.-> otel
    ml -.-> otel
    web -.-> otel
    up -.->|probes /healthz| gw
    up -.-> web
```

| Environment | Purpose | Data | Notes |
|---|---|---|---|
| **local** | Development | Local `mongo:8` + `redis:8` containers (or Atlas dev cluster) | `docker compose up`; OpenAPI docs exposed |
| **ci** | Automated tests | Testcontainers (ephemeral) | Model tests use small fixture models |
| **staging** (optional) | Pre-release checks | Separate Atlas database and Redis DB index | Same images as production |
| **production** | Public demo and beta | Atlas cluster + managed Redis | OpenAPI docs not public; admin behind role |

Provider choice for the container host is open until the hosting spike (OQ-09 → [ADR-0021](ADR/0021-hosting-topology.md)).

---

## 8. Runtime Views (summary)

Detailed sequences are in [DATA_FLOW](DATA_FLOW.md).

| Scenario | Path | Doc section |
|---|---|---|
| Sign-in | Browser → Web (Better Auth) → Google → Web → MongoDB/Redis | DATA_FLOW §3 |
| Snippet analysis | Browser → Web BFF → Gateway → (Redis cache) → ML → Gateway → MongoDB → Web | DATA_FLOW §4 |
| Upload / repo scan | Gateway → BullMQ → Worker → ML (batches) → MongoDB; progress → Redis pub/sub → SSE → Browser | DATA_FLOW §5 |
| PR review | GitHub → Gateway webhook → BullMQ → Worker → ML → GitHub comments | DATA_FLOW §6 |
| Feedback & memory | Browser → Web → Gateway → MongoDB + Redis suppression set → aggregate job | DATA_FLOW §7 |
| Explanation | Gateway → Redis explain cache → ML explain → cache | DATA_FLOW §8 |
| Account deletion | Web → Gateway → Worker purge job → MongoDB + Redis; Web deletes identity | DATA_FLOW §9 |

---

## 9. Cross-Cutting Concerns

| Concern | Approach | Detail |
|---|---|---|
| Authentication | Better Auth (Google) in Web; JWKS-verified JWTs at Gateway; service JWT to ML | [AUTHENTICATION](AUTHENTICATION.md) |
| Authorization | Role (`user`, `admin`) + ownership checks on every query | [AUTHENTICATION §6](AUTHENTICATION.md) |
| Validation | Zod at Web and Gateway edges; Pydantic in ML; generated from OpenAPI | [API_SPECIFICATION](API_SPECIFICATION.md) |
| Errors | One envelope, stable codes, retryable flag | [ERROR_HANDLING](ERROR_HANDLING.md) |
| Observability | OpenTelemetry traces, Prometheus-style metrics, JSON logs | [LOGGING_MONITORING](LOGGING_MONITORING.md) |
| Caching | Cache-aside with versioned keys; TTLs per data type | [SYSTEM_DESIGN §6](SYSTEM_DESIGN.md) |
| Configuration | Environment variables validated at boot (Zod / pydantic-settings) | [SYSTEM_DESIGN §9](SYSTEM_DESIGN.md) |
| Secrets | Host secret stores; never in images or repo | [SECURITY §7](SECURITY.md) |
| Time | UTC everywhere in storage and APIs (ISO 8601); UI renders local time | — |
| IDs | MongoDB ObjectId for documents; prefixed opaque IDs in APIs (`scn_`, `iss_`, `job_`) | [API_SPECIFICATION §2](API_SPECIFICATION.md) |
| Internationalization | English only (v1); strings centralized for later i18n | — |

---

## 10. Quality Attribute Scenarios

| # | Attribute | Stimulus | Response | Measure | NFR |
|---|---|---|---|---|---|
| QAS-1 | Performance | Signed-in user analyzes a 150-line C file, models warm | Result rendered | p95 ≤ 3 s | NFR-PERF-01 |
| QAS-2 | Performance | Same code analyzed again | Served from cache | p95 ≤ 150 ms | NFR-PERF-02 |
| QAS-3 | Availability | ML container crashes | Rules-only results, `degraded` banner | 100% of requests still answered | NFR-AVL-02 |
| QAS-4 | Reliability | Worker killed mid repo scan | Job resumes on restart | No lost jobs | NFR-AVL-04 |
| QAS-5 | Security | Forged webhook | Rejected 401, nothing enqueued | 100% rejection | NFR-SEC-12 |
| QAS-6 | Security | User A requests User B's scan ID | 404 | 0 leaks | NFR-SEC-04 |
| QAS-7 | Scalability | Second worker added | Repo-scan throughput rises | ≥ 70% of linear | NFR-SCAL-03 |
| QAS-8 | Modifiability | Add a 4th model | Change ML service + ensemble config only | No Web/Gateway code change except display labels | NFR-MNT-06 |
| QAS-9 | Observability | Slow analysis reported | Trace shows time per service and stage | One trace spans Web → Gateway → ML | NFR-OBS-02 |
| QAS-10 | Privacy | User deletes account | All data removed | ≤ 24 h | NFR-PRIV-02 |

---

## 11. Phase 1 Changes Introduced by This Architecture

| Item | Change | Reason |
|---|---|---|
| Auth library | **Better Auth** replaces Auth.js / NextAuth | Auth.js is now maintained by the Better Auth team and new projects are steered to Better Auth ([ADR-0006](ADR/0006-better-auth-and-gateway-jwt.md)) |
| `POST /auth/sync` | Removed | Better Auth creates and updates the user record itself; the Gateway creates preferences lazily (FR-AUTH-03 still met) |
| Live progress | Browser connects **directly** to Gateway SSE with a short-lived stream token | Avoids long-lived streams through serverless web hosting ([ADR-0008](ADR/0008-live-progress-sse.md)) |
| TypeScript | Pinned to **6.0.x** | Lint tooling does not yet support 7.x ([ADR-0026](ADR/0026-runtime-and-toolchain-versions.md)) |
| LLM layer (Phase 3) | Gateway gains an `assist` module (Claude via `@anthropic-ai/sdk`, Voyage embeddings via the Atlas API); ML gains `/v1/verify-patch` and `/v1/embed/text` | [AI_SYSTEM_DESIGN](../ai/AI_SYSTEM_DESIGN.md), [ADR-0027](ADR/0027-llm-assistance-layer.md), [ADR-0033](ADR/0033-ai-orchestration-in-gateway.md) |
| Data volume target NFR-SCAL-04 | Needs a paid database tier | 1M issues exceeds free-tier storage; see [SCALABILITY §5](SCALABILITY.md) |

These changes are reflected in the requirements' [OPEN_QUESTIONS](../requirements/OPEN_QUESTIONS.md) decision log.

---

## 12. Architecture Risks and Technical Debt

| ID | Risk / debt | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| AR-1 | CodeBERT CPU latency misses targets | M | H | INT8 + batching; tree-model pre-filter (A-09 fallback) |
| AR-2 | Free-tier hosts sleep → cold starts break the demo | M | M | Warm-up endpoint; "waking up" UI state; host choice by spike |
| AR-3 | SSE blocked or buffered by a proxy | L | M | Automatic polling fallback |
| AR-4 | Web and Gateway share the MongoDB cluster | M | L | Separate DB users with collection-level roles; ownership rules in [DATABASE_SCHEMA §2](DATABASE_SCHEMA.md) |
| AR-5 | Single region, no HA | H | M | Accepted for demo/beta (C-OPS-02); documented RPO/RTO |
| AR-6 | Better Auth plugin APIs change | M | M | Pin exact version; wrap auth calls behind one module |
| AR-7 | Worker and API share a codebase, so a bad deploy hits both | M | M | Separate processes and health checks; canary restart of worker first |

---

## 13. Decision Index

See [ADR/README.md](ADR/README.md) for the full list. Key decisions:

| ADR | Decision | Status |
|---|---|---|
| 0002 | Three services over REST/JSON | Accepted |
| 0003 | Gateway is the only public API | Accepted |
| 0005 | MongoDB Atlas + Redis persistence | Accepted |
| 0006 | Better Auth + gateway JWTs | Proposed |
| 0007 | BullMQ queue + worker process | Accepted |
| 0008 | SSE direct to Gateway, polling fallback | Proposed |
| 0009 | CPU inference with ONNX INT8 | Accepted |
| 0010 | Calibrated weighted-average ensemble | Proposed |
| 0021 | Hosting topology | Proposed |
