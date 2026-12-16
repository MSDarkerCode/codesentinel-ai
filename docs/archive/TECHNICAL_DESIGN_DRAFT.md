# CodeSentinel AI — Project Brief

> **Multi-Service AI Code Analysis Platform**
> Next.js (React) · Node.js / Express · Python FastAPI · Redis · MongoDB Atlas · Google OAuth 2.0 · CodeBERT · XGBoost · Gradient Boosting

| Field | Value |
|---|---|
| Owner | Manav Sharma |
| Type | Independent, end-to-end full-stack + ML project |
| Status | Brief v1.0: design baseline for implementation |
| Last updated | 2026-12-16 |

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement & Goals](#2-problem-statement--goals)
3. [Users & Personas](#3-users--personas)
4. [Use Cases](#4-use-cases)
5. [Feature Set](#5-feature-set)
6. [System Architecture](#6-system-architecture)
7. [Tech Stack & Rationale](#7-tech-stack--rationale)
8. [Service 1: Frontend (Next.js / React)](#8-service-1--frontend-nextjs--react)
9. [Service 2: API Gateway & Orchestrator (Node.js / Express)](#9-service-2--api-gateway--orchestrator-nodejs--express)
10. [Service 3: ML Inference & Analysis (Python / FastAPI)](#10-service-3--ml-inference--analysis-python--fastapi)
11. [Machine Learning: Models, Data, Training, Benchmarking](#11-machine-learning--models-data-training-benchmarking)
12. [Data Layer & Persistent User Memory](#12-data-layer--persistent-user-memory)
13. [Authentication & Security](#13-authentication--security)
14. [API Contracts](#14-api-contracts)
15. [Key End-to-End Flows](#15-key-end-to-end-flows)
16. [Non-Functional Requirements](#16-non-functional-requirements)
17. [Observability](#17-observability)
18. [Testing Strategy](#18-testing-strategy)
19. [DevOps, CI/CD & Deployment](#19-devops-cicd--deployment)
20. [Repository Structure](#20-repository-structure)
21. [Environment Variables](#21-environment-variables)
22. [Roadmap & Milestones](#22-roadmap--milestones)
23. [Risks & Mitigations](#23-risks--mitigations)
24. [Resume ↔ Implementation Traceability](#24-resume--implementation-traceability)
25. [Interview Talking Points](#25-interview-talking-points)
26. [Glossary](#26-glossary)

---

## 1. Executive Summary

**CodeSentinel AI** is a web platform where developers paste code, upload files or connect a GitHub repository, and get back a **risk assessment** of that code. The assessment covers likely defects, security vulnerabilities, code smells and maintainability risk. It is produced by **three machine-learning models** working together with deterministic static analysis.

The platform is split into **three independently deployable services** that talk over **REST/JSON**:

| # | Service | Runtime | Responsibility |
|---|---|---|---|
| 1 | **Web App** | Next.js (React, TypeScript) | Interactive dashboards, code editor, auth UI, real-time job progress |
| 2 | **Gateway / Orchestrator** | Node.js + Express | Auth verification, rate limiting, job queue, history and memory APIs, GitHub integration |
| 3 | **ML Service** | Python + FastAPI | Parsing, feature extraction, CodeBERT / XGBoost / Gradient Boosting inference, explainability |

State is kept in **two stores**:

- **Redis** holds short-term memory: sessions, cache, queues, rate limits, live progress and recent context.
- **MongoDB Atlas** holds long-term memory: users, analysis history, preferences, feedback, issue fingerprints and vector embeddings.

All access is secured with **Google OAuth 2.0**.

The frontend combines **three data views** into one dashboard:

1. **Code-analysis results**: issues, severity and inline annotations.
2. **Model outputs**: per-model predictions, confidence, agreement and explanations.
3. **User history**: past scans, trends and recurring weaknesses.

---

## 2. Problem Statement & Goals

### 2.1 Problem

- Rule-based linters such as ESLint, Pylint and cppcheck catch **syntactic and pattern** problems. They miss **semantic** defect patterns, and they produce noisy, context-free output.
- Pure deep-learning detectors such as CodeBERT classifiers are **opaque**: they give a probability with no reason. They are also expensive to run on every keystroke.
- Developers, and students especially, get **no longitudinal view**. Nothing tells them that they keep making the same class of mistake across projects.

### 2.2 Goals

| ID | Goal | Measure of success |
|---|---|---|
| G1 | Detect defect- and vulnerability-prone code with ML + static analysis | Benchmarked F1 / ROC-AUC on public datasets, reported per model and for the ensemble |
| G2 | Make every prediction **explainable** | Every flagged item has a human-readable reason, a code location and a feature or token attribution |
| G3 | Give users a **memory**: history, trends, recurring issues, personalized ranking | History and trends available for 100% of signed-in scans |
| G4 | Real-time, interactive UX | p95 snippet analysis under 3 s on cached models; live progress for repo scans |
| G5 | Production-grade architecture | 3 services, containerized, CI-tested, observable, secured with OAuth |

### 2.3 Non-Goals (v1)

- **Executing** user code. CodeSentinel is static-only; no sandboxed runtime.
- Replacing full SAST suites such as CodeQL or Snyk. The platform complements them.
- Auto-committing fixes to user repositories.
- Billing and payments.

---

## 3. Users & Personas

| Persona | Description | Primary needs |
|---|---|---|
| **Student Developer** ("Riya") | Learning DSA, web dev or systems programming; submits assignments and side projects | Quick feedback, explanations, learning from repeated mistakes |
| **Professional Developer** ("Arjun") | Works on team repos; wants a pre-PR sanity check | Repo scan, PR comments, low false-positive rate, SARIF export |
| **Tech Lead / Reviewer** ("Meera") | Owns code quality for a team | Trend dashboards, per-repo risk over time, model comparison |
| **Recruiter / Interviewer** (demo audience) | Evaluating the project | Clear demo flow, architecture clarity, measurable results |
| **Admin** (project owner) | Operates the platform | Model metrics, queue health, user and quota management |

---

## 4. Use Cases

Each use case lists actor, trigger, main flow and the services involved (**W** = Web, **G** = Gateway, **M** = ML, **R** = Redis, **D** = MongoDB).

### UC-01: Sign in with Google
- **Actor:** Any user
- **Flow:** Click "Continue with Google" → OAuth 2.0 Authorization Code flow with PKCE → user profile is upserted in MongoDB → session is created and cached in Redis → redirect to dashboard.
- **Services:** W, G, R, D
- **Edge cases:** consent denied, email not verified, account disabled by admin.

### UC-02: Analyze a code snippet (quick scan)
- **Actor:** Signed-in user (guest mode is optional and rate-limited)
- **Flow:** Paste code into the Monaco editor → pick a language or let it auto-detect → **Analyze** → the gateway hashes the code and checks the Redis cache → on a miss, it calls the ML service synchronously → results render as inline editor markers plus an issues panel plus a model-output panel → the result is saved to history.
- **Services:** W, G, M, R, D
- **Constraints:** max 2,000 lines / 200 KB per snippet.

### UC-03: Upload files or a ZIP for analysis
- **Flow:** Drag and drop files or a `.zip` → the gateway validates size, type and zip-bomb ratio → creates an **async job** (BullMQ on Redis) → the worker splits the upload into functions and calls the ML service in batches → progress streams to the UI over **SSE** → a final project report is shown.
- **Services:** W, G, M, R, D

### UC-04: Scan a GitHub repository
- **Flow:** Connect GitHub (OAuth app or a read-only PAT) → choose repo and branch → the gateway fetches the tree through the GitHub API → filters by language and ignore rules → async job → repo report with a per-file risk heatmap.
- **Services:** W, G, M, R, D

### UC-05: Automated Pull Request review (advanced)
- **Flow:** A GitHub webhook fires on `pull_request.opened/synchronize` → the gateway verifies the HMAC signature → only the **changed hunks** are analyzed → a summary comment and line comments are posted on the PR → the result is linked to the dashboard.
- **Services:** G, M, R, D

### UC-06: Compare model outputs
- **Flow:** Open the **Model Outputs** tab for a scan → see CodeBERT, XGBoost and Gradient Boosting side by side: probability, label, confidence, latency → agreement matrix → ensemble verdict and how it was computed.
- **Services:** W, G, D

### UC-07: Understand *why* code was flagged (explainability)
- **Flow:** Click an issue → the panel shows the rule or model source, a plain-English explanation, **SHAP** feature contributions (tree models) and a **token attribution heatmap** (CodeBERT, using Integrated Gradients) overlaid on the code.
- **Services:** W, G, M

### UC-08: View personal history & trends
- **Flow:** **History** tab → filterable, paginated list of scans → trend charts (risk score over time, issues by category, languages) → "Your recurring weaknesses" card, built from issue fingerprints.
- **Services:** W, G, D, R (cached aggregates)

### UC-09: Give feedback on a finding (false positive / confirmed)
- **Flow:** On any issue, choose 👍 Confirmed, 👎 False positive or Won't fix → stored in MongoDB → the user's future ranking is adjusted (suppression list) → the item is added to the **retraining dataset** (active learning).
- **Services:** W, G, D

### UC-10: Re-scan and diff
- **Flow:** Re-run an analysis on a modified version → the UI shows **Fixed / New / Persisting** issues and the change in risk score.
- **Services:** W, G, M, D

### UC-11: Export a report
- **Flow:** Export the scan as **PDF**, **JSON** or **SARIF 2.1.0** (which GitHub code scanning and IDEs can import).
- **Services:** W, G

### UC-12: Semantic search for similar vulnerable code (advanced)
- **Flow:** Choose "Find similar" on a function → its CodeBERT embedding is matched with **MongoDB Atlas Vector Search** against known-vulnerable samples and the user's own past findings → results are shown with similarity scores.
- **Services:** W, G, M, D

### UC-13: Preferences & personalization
- **Flow:** Settings → default language, severity threshold, enabled rule packs, theme, model weighting (balanced / precision / recall) → stored in MongoDB and cached in Redis → applied to every later scan.
- **Services:** W, G, R, D

### UC-14: Admin monitoring
- **Flow:** An admin opens `/admin` → views model versions and benchmark metrics, queue depth, error rate, top users by usage → can disable users or change quotas.
- **Services:** W, G, M, R, D

### UC-15: Guest / demo mode
- **Flow:** An unauthenticated visitor can run up to N snippet scans per IP per day using preloaded example snippets → nothing is persisted → a prompt asks them to sign in to save history.
- **Services:** W, G, M, R

---

## 5. Feature Set

### 5.1 Core Features (MVP: must ship)

| ID | Feature | Service(s) |
|---|---|---|
| F-01 | Google OAuth 2.0 login, sessions, protected routes | W, G |
| F-02 | Monaco-based code editor with language auto-detect | W |
| F-03 | Snippet analysis: static rules + 3 ML models + ensemble | G, M |
| F-04 | Issues panel with severity, category, line range and message | W |
| F-05 | Inline editor diagnostics (squiggles, gutter icons, hover cards) | W |
| F-06 | Model Outputs view: per-model probability, confidence and latency | W, G |
| F-07 | History view: paginated, searchable, filterable | W, G, D |
| F-08 | Redis result cache keyed by `sha256(code + lang + modelVersion)` | G, R |
| F-09 | Rate limiting per user and per IP (sliding window in Redis) | G, R |
| F-10 | Persistent memory: history, preferences, feedback in MongoDB | G, D |
| F-11 | Health and readiness endpoints for every service | G, M |
| F-12 | Docker Compose for one-command local startup | All |

### 5.2 Advanced Features (differentiators)

| ID | Feature | Why it matters |
|---|---|---|
| A-01 | **Async job pipeline** (BullMQ) for ZIP and repo scans with retries, backoff and a dead-letter queue | Large scans don't block HTTP requests; the system scales horizontally |
| A-02 | **Live progress streaming** over Server-Sent Events, fed by Redis Pub/Sub | Real-time UX: "Analyzing file 34/120…" |
| A-03 | **Ensemble with calibrated probabilities** (isotonic / Platt) and a configurable policy | Better precision/recall trade-off than any single model |
| A-04 | **Explainability**: SHAP for tree models, Integrated Gradients for CodeBERT | Trust; plain answers to "why is this flagged?" |
| A-05 | **Unified dashboard** with cross-linked views (click history → result → model detail) | The resume's "3 data views" made concrete |
| A-06 | **Risk heatmap** of the repo file tree (treemap coloured by risk) | Spot hot spots instantly |
| A-07 | **Re-scan diff** (fixed / new / persisting) | Shows improvement over time |
| A-08 | **Recurring-weakness memory**: issue fingerprints aggregated per user | Personalized learning insights |
| A-09 | **Feedback loop → active learning dataset** | The models improve from real usage |
| A-10 | **GitHub PR bot** via webhooks with HMAC verification | Real developer workflow integration |
| A-11 | **SARIF / PDF / JSON export** | Interoperates with GitHub code scanning and IDEs |
| A-12 | **Semantic code search** with CodeBERT embeddings and Atlas Vector Search | "Find code like this" |
| A-13 | **Model registry & versioning**: every result is stamped with its model version | Reproducibility; cache invalidation when a model changes |
| A-14 | **ONNX Runtime + dynamic INT8 quantization** for CodeBERT on CPU | Cheaper, faster inference without a GPU |
| A-15 | **Command palette** (⌘K), keyboard shortcuts, dark/light theme | Polished, power-user UX |
| A-16 | **Admin console**: model metrics, queue health, quotas | Operability |
| A-17 | **Optional LLM "Explain & Suggest Fix"** plugin behind a feature flag | Natural-language remediation hints (clearly labelled as AI-generated) |
| A-18 | **Observability**: OpenTelemetry traces across all 3 services, Prometheus metrics, Grafana | Shows production thinking |

### 5.3 Stretch Features (post-v1)

- VS Code extension or CLI (`codesentinel scan .`) using the same gateway API
- Team workspaces with RBAC (owner, reviewer, member)
- Scheduled nightly repo scans with email digests
- Custom rule authoring (YAML rule packs)

---

## 6. System Architecture

### 6.1 High-Level Diagram

```mermaid
flowchart LR
    subgraph Client
        B[Browser<br/>Next.js React UI]
    end

    subgraph S1[Service 1 · Web]
        N[Next.js App Router<br/>RSC + Route Handlers<br/>Auth.js Google OAuth]
    end

    subgraph S2[Service 2 · Gateway]
        E[Express API<br/>auth · rate-limit · history]
        Q[(BullMQ Queue)]
        WK[Job Workers]
    end

    subgraph S3[Service 3 · ML]
        F[FastAPI<br/>parse · features · inference]
        MOD[[CodeBERT ONNX<br/>XGBoost<br/>GradBoost]]
    end

    R[(Redis<br/>cache · sessions · queue · pub/sub)]
    M[(MongoDB Atlas<br/>users · scans · feedback · vectors)]
    G[Google OAuth 2.0]
    GH[GitHub API / Webhooks]

    B <--> N
    N -- OAuth --> G
    N -- REST/JSON + JWT --> E
    E <--> R
    E <--> M
    E --> Q
    Q --> WK
    WK -- REST/JSON + service token --> F
    E -- REST/JSON sync --> F
    F --> MOD
    WK <--> R
    E <--> GH
    E -- SSE progress --> N
```

### 6.2 Communication Rules

| From → To | Protocol | Auth | Payload |
|---|---|---|---|
| Browser → Next.js | HTTPS | Auth.js session cookie (HttpOnly, Secure, SameSite=Lax) | JSON / RSC |
| Next.js → Express | HTTPS REST | Short-lived **JWT** (5 min, `aud=gateway`) signed by Next.js server | JSON |
| Express → FastAPI | HTTPS REST (private network) | **Service JWT** (`aud=ml`, `iss=gateway`) or mTLS | JSON |
| Express ↔ Redis | TLS | Password / ACL user | — |
| Express ↔ MongoDB Atlas | TLS (SRV) | SCRAM user, IP allow-list | BSON |
| GitHub → Express | HTTPS webhook | `X-Hub-Signature-256` HMAC | JSON |
| Express → Browser (progress) | **SSE** (`text/event-stream`) | Session-bound job ID | JSON events |

**Design principles**

- **Gateway is the only public API.** FastAPI is never exposed to the internet.
- **Stateless services.** All state lives in Redis or MongoDB, so any instance can serve any request.
- **Correlation IDs.** `X-Request-Id` is generated at the edge and passed through all services and logs.
- **Versioned APIs.** `/api/v1/...` on the gateway, `/v1/...` on the ML service.
- **Consistent error envelope** across services (see §14.4).

### 6.3 Sync vs Async Paths

| Path | When | Mechanism |
|---|---|---|
| **Sync** | Snippet ≤ 2,000 lines | Express → FastAPI `/v1/analyze`, timeout 15 s |
| **Async** | ZIP, multi-file, repo, PR | BullMQ job → worker → batched FastAPI calls → progress via Redis Pub/Sub → SSE |

---

## 7. Tech Stack & Rationale

| Layer | Choice | Why |
|---|---|---|
| Frontend framework | **Next.js (App Router, v15+) + React 19 + TypeScript** | SSR/RSC for fast dashboards, file-based routing, route handlers as a BFF, first-class Auth.js support |
| Styling / UI | **Tailwind CSS + shadcn/ui (Radix)** | Accessible primitives, consistent design system, fast iteration |
| Server state | **TanStack Query** | Caching, background refetch, optimistic updates for feedback |
| Client state | **Zustand** | Lightweight global UI state (editor, selected issue, filters) |
| Editor | **Monaco Editor** (`@monaco-editor/react`) | Same engine as VS Code; markers API for inline diagnostics |
| Charts | **Recharts** (+ a D3 treemap for the heatmap) | Declarative React charts |
| Forms / validation | **React Hook Form + Zod** | Type-safe validation shared with API schemas |
| Auth | **Auth.js (NextAuth v5) + Google provider** | OAuth 2.0 Authorization Code + PKCE handled correctly |
| Gateway | **Node.js 20 LTS + Express + TypeScript** | Mature middleware ecosystem, high-concurrency I/O |
| Queue | **BullMQ** (on Redis) | Retries, backoff, priorities, rate-limited workers, DLQ |
| Validation (Node) | **Zod** | One schema → runtime validation + TS types |
| ODM | **Mongoose** | Schemas, indexes, lean queries |
| ML service | **Python 3.11 + FastAPI + Pydantic v2 + Uvicorn/Gunicorn** | Async, typed, automatic OpenAPI docs |
| Parsing | **tree-sitter** (py-tree-sitter) | Multi-language AST, function extraction |
| Static metrics | **radon** (Python), **lizard** (multi-language) | Cyclomatic complexity, Halstead, LOC, nesting |
| Rule engine | **Semgrep** OSS rules + custom rules; **Bandit** for Python | Deterministic, high-precision findings |
| Deep model | **CodeBERT** (`microsoft/codebert-base`) fine-tuned, exported to **ONNX** | Pretrained on code; ONNX for fast CPU inference |
| Tree models | **XGBoost**, **scikit-learn GradientBoostingClassifier** | Strong on tabular code metrics; SHAP-friendly |
| Explainability | **SHAP** (TreeExplainer), **Captum** (Integrated Gradients) | Feature and token attributions |
| Experiment tracking | **MLflow** (local) or Weights & Biases | Reproducible benchmarks |
| Cache / memory | **Redis 7** (Upstash or Redis Cloud in prod) | Sub-ms reads, TTLs, Pub/Sub, streams |
| Database | **MongoDB Atlas** (+ Atlas Vector Search) | Flexible documents for heterogeneous results, vector index |
| Testing | **Vitest/Jest, Supertest, Pytest, Playwright, k6** | Unit → E2E → load |
| Infra | **Docker, Docker Compose, GitHub Actions** | Reproducible builds and CI/CD |
| Observability | **OpenTelemetry, Prometheus, Grafana, Pino / structlog** | Distributed tracing and metrics |

---

## 8. Service 1: Frontend (Next.js / React)

### 8.1 Route Map (App Router)

```
app/
├── (marketing)/
│   ├── page.tsx                  # Landing: hero, live demo, features
│   └── demo/page.tsx             # Guest mode (rate-limited)
├── (auth)/
│   └── login/page.tsx            # "Continue with Google"
├── (app)/                        # Protected by middleware.ts
│   ├── layout.tsx                # Sidebar, top bar, ⌘K palette
│   ├── dashboard/page.tsx        # Unified overview (3 views summarized)
│   ├── analyze/page.tsx          # Editor + results workspace
│   ├── scans/[scanId]/page.tsx   # Single scan: Issues | Models | Explain | Diff tabs
│   ├── repos/page.tsx            # Connected repos list
│   ├── repos/[repoId]/page.tsx   # Repo heatmap, scan timeline
│   ├── history/page.tsx          # Full history + trends
│   ├── insights/page.tsx         # Recurring weaknesses, learning cards
│   ├── search/page.tsx           # Semantic "find similar code"
│   ├── settings/page.tsx         # Preferences, integrations, API tokens
│   └── admin/page.tsx            # Role-gated admin console
└── api/
    ├── auth/[...nextauth]/route.ts
    └── stream/[jobId]/route.ts   # SSE proxy to gateway
```

### 8.2 The Unified Dashboard (3 Data Views)

```
┌──────────────────────────────────────────────────────────────────────┐
│  Top bar: Search (⌘K) · New Scan · Theme · Avatar                    │
├────────────┬─────────────────────────────────────────────────────────┤
│ Sidebar    │  KPI row: Scans (30d) · Avg Risk · Open Issues · Fix Rate│
│ Dashboard  ├───────────────────────────┬─────────────────────────────┤
│ Analyze    │ VIEW 1 · ANALYSIS RESULTS │ VIEW 2 · MODEL OUTPUTS      │
│ Repos      │ Latest scan issues by     │ Per-model probability bars  │
│ History    │ severity (stacked bar)    │ Agreement matrix (3×3)      │
│ Insights   │ Top 5 risky files         │ Calibration / confidence    │
│ Search     │ Category donut            │ Latency per model           │
│ Settings   ├───────────────────────────┴─────────────────────────────┤
│            │ VIEW 3 · USER HISTORY                                    │
│            │ Risk score over time (line) · Scans table (paginated)    │
│            │ "Recurring weaknesses" chips → click filters all views  │
└────────────┴─────────────────────────────────────────────────────────┘
```

**Cross-linking (what makes it "unified")**

- Clicking a history row loads that scan into Views 1 and 2.
- Clicking an issue category filters history to scans that contain that category.
- Selecting a model in View 2 highlights the issues that model flagged in View 1.
- Shared filter state (date range, repo, language, severity) lives in Zustand and is mirrored to URL search params so views are shareable and bookmarkable.

### 8.3 Analyze Workspace (most interactive screen)

- **Left:** Monaco editor with language selector, "Load example" and a file tab bar.
- **Right:** tabs for **Issues** | **Models** | **Explain** | **Raw JSON**.
- Issues appear as Monaco `markers`: red for critical/high, amber for medium, blue for low.
- Hovering a marker shows a card with message, CWE ID, confidence and "Why?".
- **Explain** tab: token heatmap overlay (Monaco decorations with background opacity = attribution) and a SHAP waterfall chart.
- **Keyboard:** `Ctrl/⌘+Enter` analyze, `F8` next issue, `Shift+F8` previous issue.
- **Optimistic feedback:** 👍/👎 updates the UI immediately; TanStack Query rolls back on error.

### 8.4 Key Components

| Component | Responsibility |
|---|---|
| `<CodeEditor>` | Monaco wrapper; sets markers and decorations from results |
| `<IssueList>` | Virtualized list (TanStack Virtual), group by file / severity / category |
| `<IssueDetailDrawer>` | Explanation, CWE link, SHAP chart, feedback buttons |
| `<ModelComparison>` | Side-by-side model cards, agreement matrix, ensemble breakdown |
| `<RiskTrendChart>` | Recharts line chart with brush for zooming in on dates |
| `<RepoHeatmap>` | D3 treemap; cell size = LOC, colour = risk |
| `<JobProgress>` | Subscribes to SSE; progress bar plus streaming log |
| `<ScanDiffView>` | Fixed / New / Persisting columns |
| `<CommandPalette>` | `cmdk`-based navigation and actions |
| `<ExportMenu>` | PDF / JSON / SARIF |

### 8.5 Data Fetching Pattern

- **Server Components** fetch initial data for dashboards (faster first paint, no client waterfall).
- **Client Components** with TanStack Query handle interactive and mutating parts.
- **Route Handlers** (`app/api/*`) act as a thin BFF: they attach the gateway JWT so tokens never reach browser JavaScript.
- **SSE** consumption: `EventSource('/api/stream/{jobId}')` → the Next route proxies the gateway stream.

### 8.6 UX Quality Bar

- Skeleton loaders, empty states with call-to-action, error boundaries per view.
- Fully responsive (dashboard collapses to tabs on mobile).
- WCAG 2.1 AA: keyboard navigable, ARIA labels, colour + icon for severity (never colour alone).
- Lighthouse ≥ 90 for Performance and Accessibility on the landing and dashboard pages.

---

## 9. Service 2: API Gateway & Orchestrator (Node.js / Express)

### 9.1 Responsibilities

1. **AuthN/AuthZ:** verify JWTs from Next.js; load user and role; enforce RBAC (`user`, `admin`).
2. **Rate limiting & quotas:** Redis sliding window; per-plan daily quota.
3. **Validation:** Zod schemas for every request body and query.
4. **Caching:** content-hash cache lookup before calling ML.
5. **Orchestration:** sync calls to FastAPI; enqueue async jobs in BullMQ.
6. **Workers:** split files into functions, batch ML calls, aggregate a project report.
7. **Persistence:** scans, issues, feedback, preferences in MongoDB.
8. **Memory APIs:** history, trends, recurring weaknesses, preferences.
9. **Integrations:** GitHub repo fetch, PR webhook handling, PR comments.
10. **Streaming:** SSE endpoint fed by Redis Pub/Sub channel `job:{id}:events`.

### 9.2 Middleware Pipeline

```
request
  → helmet()                      # security headers
  → cors({ origin: WEB_ORIGIN })
  → requestId()                   # X-Request-Id
  → pinoHttp()                    # structured logs
  → otelMiddleware()              # tracing
  → express.json({ limit: '256kb' })
  → authenticate()                # JWT verify (aud, iss, exp)
  → rateLimit()                   # Redis sliding window
  → validate(zodSchema)
  → controller
  → errorHandler()                # unified error envelope
```

### 9.3 Internal Modules

```
gateway/src/
├── config/          # env parsing (zod), constants
├── middleware/      # auth, rateLimit, validate, error, requestId
├── routes/v1/       # analyze, scans, history, feedback, prefs, repos, webhooks, admin, stream
├── services/
│   ├── mlClient.ts        # axios instance → FastAPI, retries, circuit breaker
│   ├── cache.ts           # Redis get/set with TTL, key builders
│   ├── memory.ts          # short-term (Redis) + long-term (Mongo) user memory
│   ├── ensemble.ts        # policy application, severity mapping
│   ├── github.ts          # Octokit wrapper
│   ├── sarif.ts           # SARIF 2.1.0 builder
│   └── report.ts          # PDF generation
├── queues/
│   ├── analysisQueue.ts   # BullMQ queue definition
│   └── workers/analysisWorker.ts
├── models/          # Mongoose schemas
└── server.ts
```

### 9.4 Resilience

- **Circuit breaker** (opossum) around the ML client. When open, return `503 ML_UNAVAILABLE` with static-rule-only results, flagged `degraded: true`.
- **Retries** with exponential backoff and jitter for idempotent ML calls (max 3).
- **Timeouts:** sync analyze 15 s; batch call 60 s.
- **BullMQ:** `attempts: 3`, `backoff: exponential`, failed jobs go to the DLQ and appear in the admin console.
- **Idempotency:** `Idempotency-Key` header on `POST /analyze`, stored in Redis for 24 h.

---

## 10. Service 3: ML Inference & Analysis (Python / FastAPI)

### 10.1 Responsibilities

1. Language detection (when not given) and **tree-sitter** parsing.
2. **Function-level segmentation**: each function or method is a unit of analysis.
3. **Static analysis**: Semgrep / Bandit rules → deterministic findings with CWE.
4. **Feature extraction** for the tree models (see §11.3).
5. **Inference**: CodeBERT (ONNX), XGBoost, Gradient Boosting.
6. **Ensembling & calibration** (§11.5).
7. **Explainability** on demand: SHAP and Integrated Gradients.
8. **Embeddings** for semantic search (CodeBERT `[CLS]` / mean-pooled, 768-dim).

### 10.2 Internal Pipeline

```mermaid
flowchart TD
    A[Request: code, language, options] --> B[Detect language]
    B --> C[tree-sitter parse → AST]
    C --> D[Extract functions / units]
    D --> E1[Static rules<br/>Semgrep · Bandit]
    D --> E2[Feature extractor<br/>metrics + token stats]
    D --> E3[Tokenizer<br/>CodeBERT BPE, 512 window]
    E2 --> F1[XGBoost]
    E2 --> F2[Gradient Boosting]
    E3 --> F3[CodeBERT ONNX]
    F1 & F2 & F3 --> G[Calibrate + Ensemble]
    E1 --> H[Merge findings + dedupe]
    G --> H
    H --> I[Response JSON: units, findings, model_outputs, risk_score]
```

### 10.3 Long-Code Handling (CodeBERT's 512-token limit)

- Split into **functions** first using tree-sitter.
- A function longer than 512 tokens is split into **sliding windows** (stride 256); the function score is the **max** of its window probabilities, and the window that produced it is kept for attribution.
- The file score is a **LOC-weighted aggregate** of function scores, with a top-k max term so one very risky function is not averaged away.

### 10.4 Performance

- Models are loaded **once at startup** (FastAPI `lifespan`) and held in memory.
- CodeBERT is exported to ONNX with **dynamic INT8 quantization**, giving a large CPU speed-up with small accuracy loss. Measure and report both.
- Requests to the batch endpoint are micro-batched (up to 32 units).
- Gunicorn with Uvicorn workers; number of workers set by CPU and RAM (CodeBERT ≈ 500 MB per worker in FP32, less quantized).
- CPU-bound inference runs in a thread pool (`run_in_threadpool`) so the event loop is not blocked.

---

## 11. Machine Learning: Models, Data, Training, Benchmarking

### 11.1 Task Definition

| Task | Type | Unit | Output |
|---|---|---|---|
| **T1: Defect / vulnerability prediction** | Binary classification | Function | `p(vulnerable)` ∈ [0,1] |
| **T2: Category tagging** (stretch) | Multi-label | Function | CWE-family labels (e.g. memory safety, injection, resource leak) |
| **T3: Maintainability risk** | Regression / ordinal | File | Risk score 0–100 |

### 11.2 Datasets

| Dataset | Language | Use |
|---|---|---|
| **Devign** (CodeXGLUE Defect Detection: FFmpeg + QEMU functions) | C | Primary benchmark for T1; standard train/valid/test split |
| **Big-Vul** | C/C++ | Additional vulnerable functions with CVE/CWE metadata (T1, T2) |
| **CodeXGLUE / CodeSearchNet** samples | Py, JS, Java… | Negative samples and domain adaptation |
| **User feedback set** (internal) | Mixed | Active-learning additions after review (A-09) |

> **Language scope note:** the public vulnerability benchmarks are mostly **C/C++**. For v1, ML predictions are strongest for C/C++. For Python and JavaScript, the system relies more on static rules and the metric-based tree models. This limitation is stated in the UI.

**Data hygiene**
- Deduplicate near-identical functions (normalized-token hashing) **before** splitting, to avoid train/test leakage.
- Split by project where possible, not randomly.
- Keep class imbalance visible; use `scale_pos_weight` (XGBoost) or class weights.

### 11.3 Feature Engineering (Tree Models)

| Group | Features |
|---|---|
| Size | LOC, SLOC, comment ratio, number of parameters, number of statements |
| Complexity | Cyclomatic complexity, max nesting depth, number of branches/loops, Halstead volume/difficulty/effort |
| Risky API usage | Counts of `strcpy`, `memcpy`, `sprintf`, `malloc/free`, `eval`, `exec`, `pickle.loads`, raw SQL string building, etc. |
| Pointer / memory (C/C++) | Pointer arithmetic count, array indexing without bounds checks, `sizeof` misuse patterns |
| Control flow | Early returns, `goto` count, unchecked return values |
| Lexical | Token count, unique identifiers, literal ratio, average identifier length |
| Static-rule signals | Number of Semgrep/Bandit hits by severity (as features, not labels) |

### 11.4 Models

| Model | Input | Training notes |
|---|---|---|
| **CodeBERT** (`microsoft/codebert-base`, 125M params) | Raw code tokens (BPE, max 512) | Fine-tune with a classification head; AdamW, lr ≈ 2e-5, batch 16–32, 5–10 epochs, linear warm-up; early stopping on validation F1; mixed precision on GPU (Colab/Kaggle) |
| **XGBoost** | Engineered features (§11.3) | `hist` tree method; tune `max_depth`, `eta`, `n_estimators`, `subsample`, `colsample_bytree`, `scale_pos_weight` with Optuna (5-fold CV) |
| **Gradient Boosting** (scikit-learn) | Same features | Tune `n_estimators`, `learning_rate`, `max_depth`, `subsample`; serves as a classical baseline to compare against XGBoost |

### 11.5 Ensemble & Calibration

1. Calibrate each model's probabilities on the validation set (**isotonic regression** for the tree models, **temperature scaling** for CodeBERT).
2. Ensemble = weighted average `p = w₁·p_bert + w₂·p_xgb + w₃·p_gb`, with weights chosen by grid search on validation F1. Alternative: a logistic-regression **stacker**.
3. **Policy modes** (user preference):
   - *Balanced:* threshold at max F1.
   - *Precision:* threshold where precision ≥ 0.80 (fewer false alarms).
   - *Recall:* threshold where recall ≥ 0.80 (catch more).
4. Agreement signal: when all 3 models agree, the badge reads "High agreement"; disagreement is shown, not hidden.

### 11.6 Benchmarking Protocol

- Same held-out **test split** for all models; never used for tuning.
- Report **Accuracy, Precision, Recall, F1, ROC-AUC, PR-AUC**, plus **p50/p95 latency** and **model size**.
- 3 random seeds for CodeBERT; report mean ± std.
- Confusion matrices and reliability (calibration) diagrams.
- Track every run in MLflow (params, metrics, artefacts, git SHA).

**Results table (fill with your measured numbers; do not estimate):**

| Model | Acc | Prec | Rec | F1 | ROC-AUC | p95 latency (CPU) | Size |
|---|---|---|---|---|---|---|---|
| Gradient Boosting | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| XGBoost | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| CodeBERT (FP32) | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| CodeBERT (ONNX INT8) | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| **Ensemble** | TBD | TBD | TBD | TBD | TBD | TBD | — |

> Context for interviews: Devign is known to be a hard benchmark. Published CodeBERT accuracy on the CodeXGLUE defect-detection leaderboard is in the low 60s (%). Your numbers being in that range is normal; say so and explain why (label noise, function-only context).

### 11.7 Explainability

| Model | Method | UI output |
|---|---|---|
| XGBoost / GB | SHAP TreeExplainer | Waterfall chart of top 10 feature contributions |
| CodeBERT | Integrated Gradients (Captum) on input embeddings | Token heatmap over the code in Monaco |
| Static rules | Rule metadata | Rule ID, CWE, message, docs link |

Explanations are computed **on demand** (`POST /v1/explain`) because they cost more than inference, and they are cached in Redis by `unitHash + modelVersion`.

### 11.8 Model Registry & Versioning

- Artefacts stored as `models/{name}/{semver}/` with `model.onnx | model.json | model.pkl`, `metrics.json`, `features.json` and `card.md` (model card).
- The FastAPI `/v1/models` endpoint returns active versions; the gateway includes `modelVersion` in every cache key and every stored scan.
- Changing a model's version automatically invalidates its cache entries (key mismatch) without a manual flush.

---

## 12. Data Layer & Persistent User Memory

### 12.1 Memory Model

| Layer | Store | Holds | Lifetime |
|---|---|---|---|
| **Short-term / working memory** | Redis | Sessions, recent scans list, current preferences snapshot, analysis cache, explanation cache, job progress, rate-limit counters | Minutes → days (TTL) |
| **Long-term memory** | MongoDB Atlas | User profile, all scans and issues, feedback, preferences, issue fingerprints, aggregated weaknesses, embeddings | Persistent |

**How memory personalizes results**
- **Suppression:** a finding marked false positive (same fingerprint) is down-ranked or hidden in later scans.
- **Recurring weaknesses:** fingerprints are aggregated by category, e.g. "You've had 7 unchecked-return-value issues in the last 30 days" → Insights card with a short lesson.
- **Preferences:** thresholds, policy mode, enabled rule packs and default language are applied automatically.
- **Recent context:** the last 10 scans are cached in Redis for instant dashboard load.

### 12.2 MongoDB Collections

```ts
// users
{
  _id: ObjectId,
  googleSub: string,            // unique, from Google ID token
  email: string,                // unique
  name: string,
  avatarUrl: string,
  role: 'user' | 'admin',
  plan: 'free' | 'pro',
  createdAt: Date,
  lastLoginAt: Date,
  disabled: boolean
}
// indexes: { googleSub: 1 } unique, { email: 1 } unique

// preferences
{
  _id: ObjectId,
  userId: ObjectId,             // unique
  defaultLanguage: 'auto' | 'c' | 'cpp' | 'python' | 'javascript' | 'typescript' | 'java',
  policy: 'balanced' | 'precision' | 'recall',
  minSeverity: 'low' | 'medium' | 'high' | 'critical',
  rulePacks: string[],
  theme: 'system' | 'light' | 'dark',
  updatedAt: Date
}

// scans
{
  _id: ObjectId,
  userId: ObjectId,
  source: 'snippet' | 'upload' | 'repo' | 'pr',
  repo?: { provider: 'github', owner: string, name: string, branch: string, commitSha: string, prNumber?: number },
  language: string,
  status: 'queued' | 'running' | 'completed' | 'failed' | 'degraded',
  codeHash: string,             // sha256 of normalized input
  stats: { files: number, units: number, loc: number },
  riskScore: number,            // 0–100
  issueCounts: { critical: number, high: number, medium: number, low: number },
  modelVersions: { codebert: string, xgboost: string, gboost: string, rules: string },
  modelSummary: {
    codebert: { meanProb: number, flagged: number, latencyMs: number },
    xgboost:  { meanProb: number, flagged: number, latencyMs: number },
    gboost:   { meanProb: number, flagged: number, latencyMs: number },
    ensemble: { policy: string, threshold: number, flagged: number, agreementRate: number }
  },
  parentScanId?: ObjectId,      // for re-scan diffs
  createdAt: Date,
  completedAt?: Date
}
// indexes: { userId: 1, createdAt: -1 }, { userId: 1, 'repo.name': 1, createdAt: -1 }, { codeHash: 1 }

// issues  (separate collection: can be thousands per repo scan)
{
  _id: ObjectId,
  scanId: ObjectId,
  userId: ObjectId,
  file: string,
  unit: { name: string, startLine: number, endLine: number },
  range: { startLine: number, startCol: number, endLine: number, endCol: number },
  source: 'rule' | 'model' | 'ensemble',
  ruleId?: string,
  cwe?: string,                 // e.g. "CWE-787"
  category: string,             // e.g. "memory-safety"
  severity: 'low' | 'medium' | 'high' | 'critical',
  confidence: number,
  message: string,
  fingerprint: string,          // sha256(category + normalized unit tokens + ruleId)
  modelScores?: { codebert: number, xgboost: number, gboost: number, ensemble: number },
  status: 'open' | 'confirmed' | 'false_positive' | 'wont_fix' | 'fixed'
}
// indexes: { scanId: 1, severity: -1 }, { userId: 1, fingerprint: 1 }, { userId: 1, category: 1 }

// feedback
{ _id, userId, issueId, scanId, fingerprint, verdict: 'confirmed' | 'false_positive' | 'wont_fix', note?: string, createdAt }

// weaknesses  (materialized aggregate, refreshed by a scheduled job or on feedback)
{ _id, userId, category, count30d, count90d, lastSeen: Date, trend: 'up' | 'down' | 'flat' }

// embeddings  (Atlas Vector Search index on `vector`)
{ _id, ownerId: ObjectId | null, source: 'corpus' | 'user', language, snippet: string, label?: 'vulnerable' | 'safe', cwe?: string, vector: number[768] }

// webhookDeliveries (idempotency for GitHub)
{ _id: deliveryId, receivedAt, event, processed: boolean }
// TTL index on receivedAt (30 days)
```

### 12.3 Redis Key Design

| Key pattern | Type | TTL | Purpose |
|---|---|---|---|
| `sess:{sessionId}` | Hash | 7 d | Session data (if DB sessions are used) |
| `cache:analysis:{sha256}:{modelSetVersion}:{policy}` | String (JSON, gzipped) | 7 d | Analysis result cache |
| `cache:explain:{unitHash}:{model}:{ver}` | String | 7 d | Explanation cache |
| `mem:user:{uid}:recent` | List (LPUSH + LTRIM 10) | 30 d | Recent scans for instant dashboard |
| `mem:user:{uid}:prefs` | Hash | 1 d | Preferences snapshot (write-through from Mongo) |
| `mem:user:{uid}:suppress` | Set | 1 d | Suppressed fingerprints |
| `rl:{uid or ip}:{route}` | Sorted set | window | Sliding-window rate limit |
| `quota:{uid}:{yyyymmdd}` | Counter | 36 h | Daily scan quota |
| `idem:{key}` | String | 24 h | Idempotency responses |
| `bull:analysis:*` | BullMQ internals | — | Job queue |
| `job:{id}:events` | Pub/Sub channel | — | Live progress to SSE |
| `job:{id}:state` | Hash | 1 d | Last known progress (for reconnecting clients) |

**Cache strategy:** cache-aside on reads; write-through for preferences; cache invalidation is implicit through versioned keys.

---

## 13. Authentication & Security

### 13.1 OAuth 2.0 Flow (Google)

```mermaid
sequenceDiagram
    participant U as User
    participant N as Next.js (Auth.js)
    participant G as Google
    participant E as Express
    participant D as MongoDB
    participant R as Redis

    U->>N: Click "Continue with Google"
    N->>G: Authorization request (code + PKCE, state, nonce)
    G->>U: Consent screen
    U->>G: Approve
    G->>N: Redirect with authorization code
    N->>G: Exchange code + code_verifier for tokens
    G-->>N: ID token (JWT) + access token
    N->>N: Verify ID token (iss, aud, exp, nonce, email_verified)
    N->>E: POST /api/v1/auth/sync (signed server JWT, profile)
    E->>D: Upsert user by googleSub
    E->>R: Cache prefs / recent
    E-->>N: { userId, role }
    N-->>U: Set HttpOnly session cookie → /dashboard
```

- **Scopes:** `openid email profile` only; no Google API access is needed.
- **CSRF:** Auth.js `state` and double-submit CSRF token; `SameSite=Lax` cookies.
- **Gateway tokens:** Next.js server mints a 5-minute HS256/RS256 JWT `{ sub: userId, role, aud: 'gateway', iss: 'web' }` for each backend call; it never reaches the browser.

### 13.2 Security Controls (OWASP-aligned)

| Risk | Control |
|---|---|
| Broken access control | Every query is scoped by `userId`; admin routes check `role === 'admin'`; ObjectIDs are never trusted alone |
| Injection (NoSQL) | Zod validation, `express-mongo-sanitize`, no raw user objects passed as queries |
| Code execution | **User code is never executed.** It is only parsed (tree-sitter) and tokenized |
| Zip bombs / path traversal | Max compressed + uncompressed size, compression-ratio check, reject `../` and absolute paths, allow-listed extensions |
| DoS | Rate limiting, body-size limits, per-request ML timeouts, queue concurrency caps |
| Secrets | `.env` never committed; GitHub Actions secrets; Atlas IP allow-list; Redis ACL |
| Transport | HTTPS everywhere; HSTS; TLS to Atlas and Redis |
| Headers | `helmet` (CSP, X-Frame-Options, nosniff, Referrer-Policy) |
| Webhook spoofing | Verify `X-Hub-Signature-256` with constant-time compare; dedupe on `X-GitHub-Delivery` |
| Service-to-service | ML service only on the private network + service JWT with `aud=ml` |
| Data privacy | Users can delete a scan or their whole account (cascading delete of scans, issues, feedback, embeddings, Redis keys); source code is stored only if the user enables "Save code with history" |
| Dependency risk | `npm audit`, `pip-audit`, Dependabot, pinned versions |

---

## 14. API Contracts

### 14.1 Gateway (public): `https://api.<domain>/api/v1`

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/auth/sync` | Server JWT | Upsert user after OAuth |
| GET | `/me` | JWT | Current user + preferences |
| POST | `/analyze` | JWT (or guest IP limit) | Sync snippet analysis |
| POST | `/jobs` | JWT | Create async job (upload / repo) |
| GET | `/jobs/:id` | JWT | Job state |
| GET | `/jobs/:id/stream` | JWT | **SSE** progress stream |
| GET | `/scans` | JWT | List scans (`?page&limit&lang&repo&from&to&minRisk`) |
| GET | `/scans/:id` | JWT | Scan detail + issues (paginated) |
| GET | `/scans/:id/diff` | JWT | Diff vs `parentScanId` |
| DELETE | `/scans/:id` | JWT | Delete scan |
| POST | `/issues/:id/explain` | JWT | On-demand explanation |
| POST | `/issues/:id/feedback` | JWT | Confirmed / false positive / won't fix |
| GET | `/history/trends` | JWT | Time-series aggregates (`?range=30d`) |
| GET | `/insights/weaknesses` | JWT | Recurring weaknesses |
| GET/PUT | `/preferences` | JWT | Read / update preferences |
| POST | `/search/similar` | JWT | Semantic similar-code search |
| GET | `/scans/:id/export?format=sarif\|json\|pdf` | JWT | Export |
| GET | `/repos` · POST `/repos/connect` | JWT | GitHub repos |
| POST | `/webhooks/github` | HMAC | PR events |
| GET | `/admin/metrics` · `/admin/queues` · PATCH `/admin/users/:id` | JWT admin | Admin |
| GET | `/healthz` · `/readyz` | none | Liveness / readiness |

### 14.2 ML Service (private): `http://ml:8000/v1`

| Method | Path | Description |
|---|---|---|
| POST | `/analyze` | Analyze one snippet / file |
| POST | `/analyze/batch` | Analyze up to N units (used by workers) |
| POST | `/explain` | SHAP + IG for one unit |
| POST | `/embed` | 768-d embeddings for units |
| GET | `/models` | Active model versions + metrics |
| GET | `/healthz` · `/readyz` | Liveness / models loaded |

### 14.3 Example: `POST /api/v1/analyze`

**Request**
```json
{
  "language": "c",
  "code": "int copy(char *src) {\n  char buf[16];\n  strcpy(buf, src);\n  return 0;\n}",
  "options": { "policy": "balanced", "explain": false, "saveCode": false }
}
```

**Response `200`**
```json
{
  "scanId": "675f3c2a9b1e4a0012ab34cd",
  "cached": false,
  "degraded": false,
  "language": "c",
  "riskScore": 82,
  "modelVersions": { "codebert": "1.2.0", "xgboost": "1.1.0", "gboost": "1.0.3", "rules": "2026.12" },
  "units": [
    {
      "name": "copy",
      "startLine": 1,
      "endLine": 5,
      "modelOutputs": {
        "codebert": { "prob": 0.88, "label": 1, "latencyMs": 41 },
        "xgboost":  { "prob": 0.79, "label": 1, "latencyMs": 2 },
        "gboost":   { "prob": 0.74, "label": 1, "latencyMs": 3 },
        "ensemble": { "prob": 0.83, "label": 1, "threshold": 0.47, "agreement": "3/3" }
      }
    }
  ],
  "issues": [
    {
      "id": "iss_01",
      "source": "rule",
      "ruleId": "c.unsafe-strcpy",
      "cwe": "CWE-120",
      "category": "memory-safety",
      "severity": "high",
      "confidence": 0.95,
      "message": "strcpy into fixed-size buffer 'buf' without bounds check; use strncpy/strlcpy or check length.",
      "range": { "startLine": 3, "startCol": 3, "endLine": 3, "endCol": 19 },
      "fingerprint": "a91f…"
    }
  ],
  "timingMs": { "parse": 4, "rules": 22, "features": 3, "inference": 46, "total": 88 }
}
```
*(Values above are illustrative of the shape only.)*

### 14.4 Error Envelope (all services)

```json
{
  "error": {
    "code": "RATE_LIMITED",
    "message": "Too many requests. Try again in 42 seconds.",
    "details": { "retryAfter": 42 },
    "requestId": "req_7f3a…"
  }
}
```

| HTTP | Code |
|---|---|
| 400 | `VALIDATION_ERROR` |
| 401 | `UNAUTHENTICATED` |
| 403 | `FORBIDDEN` |
| 404 | `NOT_FOUND` |
| 409 | `CONFLICT` |
| 413 | `PAYLOAD_TOO_LARGE` |
| 422 | `UNSUPPORTED_LANGUAGE` / `PARSE_ERROR` |
| 429 | `RATE_LIMITED` / `QUOTA_EXCEEDED` |
| 503 | `ML_UNAVAILABLE` |
| 504 | `ML_TIMEOUT` |

### 14.5 SSE Event Format

```
event: progress
data: {"jobId":"j_123","phase":"inference","done":34,"total":120,"file":"src/net/parse.c"}

event: partial
data: {"file":"src/net/parse.c","riskScore":71,"issues":3}

event: completed
data: {"jobId":"j_123","scanId":"675f…","riskScore":64}

event: error
data: {"code":"ML_TIMEOUT","message":"…"}
```
Heartbeat comment `: ping` every 15 s; the client reconnects with `Last-Event-ID`, and the server replays from `job:{id}:state`.

---

## 15. Key End-to-End Flows

### 15.1 Snippet Analysis (sync, with cache)

```mermaid
sequenceDiagram
    participant UI as Next.js UI
    participant BFF as Next Route Handler
    participant GW as Express Gateway
    participant R as Redis
    participant ML as FastAPI
    participant DB as MongoDB

    UI->>BFF: POST /api/analyze {code, lang}
    BFF->>GW: POST /api/v1/analyze (+JWT)
    GW->>R: rate limit + quota check
    GW->>R: GET cache:analysis:{hash}:{ver}:{policy}
    alt cache hit
        R-->>GW: result
    else cache miss
        GW->>ML: POST /v1/analyze (+service JWT)
        ML-->>GW: units, issues, model outputs
        GW->>R: SET cache (TTL 7d)
    end
    GW->>R: SMEMBERS mem:user:{uid}:suppress
    GW->>GW: apply suppression + preferences
    GW->>DB: insert scan + issues
    GW->>R: LPUSH mem:user:{uid}:recent
    GW-->>BFF: result
    BFF-->>UI: result → markers, panels, charts
```

### 15.2 Repository Scan (async, streamed)

```mermaid
sequenceDiagram
    participant UI
    participant GW as Gateway
    participant Q as BullMQ (Redis)
    participant W as Worker
    participant GH as GitHub API
    participant ML as FastAPI
    participant DB as MongoDB

    UI->>GW: POST /jobs {repo, branch}
    GW->>DB: create scan(status=queued)
    GW->>Q: add job
    GW-->>UI: 202 {jobId}
    UI->>GW: GET /jobs/{id}/stream (SSE)
    Q->>W: job
    W->>GH: fetch tree + blobs (filtered)
    loop batches of 32 units
        W->>ML: POST /v1/analyze/batch
        ML-->>W: results
        W->>DB: insert issues
        W-->>GW: publish job:{id}:events (progress)
        GW-->>UI: event: progress
    end
    W->>DB: update scan(completed, riskScore)
    GW-->>UI: event: completed
```

### 15.3 Feedback → Memory → Retraining

1. The user marks an issue as false positive → `POST /issues/:id/feedback`.
2. The gateway stores the feedback, sets `issue.status`, and adds the fingerprint to `mem:user:{uid}:suppress` and to Mongo.
3. The `weaknesses` aggregate is recomputed for that category.
4. A nightly export writes all reviewed feedback to `datasets/feedback/{date}.jsonl`, which can be added to retraining after manual review.

---

## 16. Non-Functional Requirements

| Category | Requirement |
|---|---|
| Latency | Snippet analyze p95 < 3 s uncached, < 150 ms cached; dashboard TTFB < 500 ms |
| Throughput | ≥ 20 concurrent snippet analyses on 2 vCPU ML instance (verify with k6) |
| Availability | 99% target for demo deployment; graceful degradation to rules-only if ML is down |
| Scalability | Stateless gateway and ML replicas scale horizontally; queue workers scale independently |
| Data retention | History kept until the user deletes it; Redis entries expire by TTL |
| Accessibility | WCAG 2.1 AA |
| Browser support | Last 2 versions of Chrome, Firefox, Safari, Edge |
| Reproducibility | Every result traceable to model versions + rule pack version |

---

## 17. Observability

- **Tracing:** OpenTelemetry SDK in Next.js (server), Express and FastAPI; W3C `traceparent` propagated → one trace spans UI request → gateway → ML. Export to Jaeger locally or Grafana Tempo.
- **Metrics (Prometheus):**
  - `http_request_duration_seconds{service,route,status}`
  - `ml_inference_duration_seconds{model}`
  - `ml_predictions_total{model,label}`
  - `cache_hits_total` / `cache_misses_total`
  - `bullmq_queue_depth`, `bullmq_job_failures_total`
  - `rate_limit_rejections_total`
- **Logs:** JSON logs (Pino / structlog) with `requestId`, `userId` (hashed), `traceId`; no source code in logs.
- **Dashboards:** Grafana board per service + one "golden signals" overview.
- **Model monitoring:** distribution of predicted probabilities per day; alert on drift (PSI over a threshold) and on a rising false-positive feedback rate.

---

## 18. Testing Strategy

| Level | Tooling | Scope | Target |
|---|---|---|---|
| Unit (web) | Vitest + React Testing Library | Components, hooks, utils | ≥ 70% lines |
| Unit (gateway) | Jest / Vitest | Services, middleware, ensemble policy, SARIF builder | ≥ 80% |
| Unit (ML) | Pytest | Feature extractor, chunker, calibrator, API schemas | ≥ 80% |
| Integration (gateway) | Supertest + Testcontainers (Redis, Mongo) + mocked ML | Routes end-to-end inside the service | All routes |
| Integration (ML) | Pytest + `httpx.AsyncClient` | Real models loaded (small fixtures) | All endpoints |
| Contract | Shared OpenAPI / Zod → Pydantic schema tests | Gateway ↔ ML payload compatibility | Every PR |
| E2E | Playwright | Login (mocked OAuth), analyze snippet, view history, feedback, export | Critical paths |
| ML evaluation | Pytest "model tests" | Minimum F1 on frozen test split; known-bad snippets must be flagged; known-safe must pass | Blocks deploy on regression |
| Load | k6 | `/analyze` sync and job throughput | NFR numbers in §16 |
| Security | `npm audit`, `pip-audit`, OWASP ZAP baseline scan | Dependencies + headers | No high/critical |

---

## 19. DevOps, CI/CD & Deployment

### 19.1 Local Development

```bash
cp .env.example .env
docker compose up --build
# web      → http://localhost:3000
# gateway  → http://localhost:4000
# ml       → http://localhost:8000/docs  (OpenAPI, local only)
# redis    → localhost:6379
# mongo    → Atlas (or local mongo:7 container for offline dev)
```

### 19.2 CI (GitHub Actions)

```
on: [push, pull_request]
jobs:
  web:      lint (eslint) → typecheck (tsc) → test (vitest) → build (next build)
  gateway:  lint → typecheck → test (jest + testcontainers)
  ml:       ruff + mypy → pytest → model-regression tests
  contract: schema compatibility check
  e2e:      docker compose up → playwright
  security: npm audit, pip-audit, trivy image scan
  deploy:   on main → build & push images → deploy
```

### 19.3 Deployment Targets (suggested)

| Component | Option |
|---|---|
| Web (Next.js) | Vercel |
| Gateway + workers | Render / Railway / Fly.io (Docker) |
| ML service | Render / Fly.io (CPU, ONNX) or Hugging Face Spaces (Docker); private networking to gateway where possible |
| Redis | Upstash or Redis Cloud |
| MongoDB | MongoDB Atlas (M0 for dev, M10+ for Vector Search at scale) |
| Secrets | Platform secret stores + GitHub Actions secrets |
| Domain / TLS | Platform-managed certificates |

### 19.4 Docker Images

- `web`: multi-stage, `next build` with `output: 'standalone'`.
- `gateway`: multi-stage, `node:20-alpine`, non-root user.
- `ml`: `python:3.11-slim`, ONNX Runtime CPU, models copied or downloaded at build time, non-root user, `HEALTHCHECK` on `/readyz`.

---

## 20. Repository Structure

```
codesentinel-ai/
├── apps/
│   ├── web/                    # Next.js (App Router, TS, Tailwind, shadcn/ui)
│   │   ├── app/  components/  lib/  hooks/  stores/  styles/  tests/
│   │   └── middleware.ts
│   ├── gateway/                # Express (TS)
│   │   └── src/ config/ middleware/ routes/ services/ queues/ models/ tests/
│   └── ml/                     # FastAPI
│       ├── app/
│       │   ├── main.py  api/  core/  schemas/
│       │   ├── pipeline/  (parse.py, units.py, features.py, rules.py)
│       │   ├── models/    (codebert.py, xgb.py, gboost.py, ensemble.py, calibrate.py)
│       │   └── explain/   (shap_explainer.py, ig_explainer.py)
│       └── tests/
├── ml-research/
│   ├── notebooks/              # EDA, training, benchmarking
│   ├── training/               # train_codebert.py, train_trees.py, export_onnx.py
│   ├── data/                   # (gitignored) raw + processed datasets
│   └── reports/                # benchmark tables, plots, model cards
├── packages/
│   └── shared-schemas/         # OpenAPI spec + generated TS types
├── infra/
│   ├── docker-compose.yml
│   ├── grafana/  prometheus/
│   └── k6/
├── .github/workflows/
├── docs/
│   ├── PROJECT_BRIEF.md        # ← this file
│   ├── ARCHITECTURE.md
│   ├── API.md
│   └── adr/                    # Architecture Decision Records
├── .env.example
└── README.md
```

---

## 21. Environment Variables

```bash
# ---------- web ----------
NEXTAUTH_URL=http://localhost:3000
AUTH_SECRET=
AUTH_GOOGLE_ID=
AUTH_GOOGLE_SECRET=
GATEWAY_URL=http://gateway:4000
GATEWAY_JWT_SECRET=

# ---------- gateway ----------
PORT=4000
WEB_ORIGIN=http://localhost:3000
GATEWAY_JWT_SECRET=
ML_URL=http://ml:8000
ML_SERVICE_JWT_SECRET=
MONGODB_URI=mongodb+srv://...
REDIS_URL=redis://redis:6379
GITHUB_APP_ID=
GITHUB_PRIVATE_KEY=
GITHUB_WEBHOOK_SECRET=
RATE_LIMIT_PER_MIN=30
DAILY_QUOTA_FREE=100

# ---------- ml ----------
ML_SERVICE_JWT_SECRET=
MODEL_DIR=/models
CODEBERT_VERSION=1.2.0
XGBOOST_VERSION=1.1.0
GBOOST_VERSION=1.0.3
MAX_TOKENS=512
WINDOW_STRIDE=256
BATCH_SIZE=32
OTEL_EXPORTER_OTLP_ENDPOINT=
```

---

## 22. Roadmap & Milestones

| Phase | Duration | Deliverables | Exit criteria |
|---|---|---|---|
| **P0: Foundations** | Week 1 | Monorepo, Docker Compose, CI skeleton, shared schemas, health endpoints | `docker compose up` brings all 3 services green |
| **P1: Auth & Shell** | Week 2 | Google OAuth (Auth.js), user upsert, protected layout, sidebar, theme | Login → empty dashboard works end to end |
| **P2: ML Baselines** | Weeks 2–4 | Dataset prep, feature extractor, XGBoost + GB trained, CodeBERT fine-tuned, ONNX export, benchmark report | Results table filled from real runs; MLflow runs logged |
| **P3: Core Analysis** | Weeks 4–5 | FastAPI `/analyze`, gateway `/analyze`, cache, rate limiting, Monaco markers, Issues + Models tabs | Paste → results in < 3 s |
| **P4: Memory & History** | Week 6 | Scans/issues persistence, history page, trends, preferences, recent cache | History and trends correct across sessions |
| **P5: Async & Realtime** | Week 7 | BullMQ jobs, ZIP upload, repo scan, SSE progress, heatmap | 100-file repo scans with live progress |
| **P6: Explainability & Feedback** | Week 8 | SHAP + IG, Explain tab, feedback, suppression, weaknesses insights | Every issue explainable; feedback changes later results |
| **P7: Integrations & Export** | Week 9 | GitHub PR bot, SARIF/PDF/JSON export, semantic search | PR comment appears on a test repo |
| **P8: Hardening & Launch** | Week 10 | Observability, load tests, security scan, E2E suite, docs, demo video | All CI gates green; public demo link |

---

## 23. Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| CodeBERT accuracy on Devign is modest | Users see false positives | Ensemble + calibration + rules; precision mode; show confidence and agreement honestly |
| Dataset leakage inflates metrics | Misleading benchmarks | Dedup before split; project-level split; document the protocol |
| CPU inference too slow / memory heavy | Poor latency, high hosting cost | ONNX + INT8, function-level batching, caching, fewer workers per container |
| Language coverage mismatch (C-heavy datasets) | Weak ML on Python/JS | Clearly label; rely on rules + metric models; plan language-specific fine-tuning |
| Free-tier limits (Atlas M0, Upstash) | Throttling in demos | Cache aggressively; quotas; documented upgrade path |
| OAuth misconfiguration | Login failures / security holes | Use Auth.js defaults (PKCE, state, nonce); E2E test with mocked provider |
| Malicious uploads | DoS, path traversal | Strict validation (§13.2); never execute code |
| Scope creep | Missed deadlines | MVP (§5.1) first; advanced features are phase-gated |

---

## 24. Resume ↔ Implementation Traceability

**Suggested resume header (adds the frontend stack you are actually using):**
> **CodeSentinel AI – Multi-Service AI Code Analysis Platform** | *Next.js, React, TypeScript, Node.js, Express, Python, FastAPI, Redis, MongoDB Atlas, CodeBERT, XGBoost*

| Resume bullet | Where it lives | Evidence to show |
|---|---|---|
| Architected a **3-service platform** (Next.js, Node.js/Express, Python FastAPI) communicating over **REST APIs with JSON** | §6, §9, §10, §14 | Architecture diagram, OpenAPI specs, `docker-compose.yml`, trace spanning 3 services |
| Developed **frontend dashboards unifying 3 data views**: code-analysis results, model outputs, user history | §8.2, §8.3 | Live dashboard, cross-linked filters, screenshots / demo video |
| **Trained and benchmarked 3 ML models** (CodeBERT, XGBoost, Gradient Boosting), serving predictions via FastAPI | §11, §10 | Benchmark table (§11.6), MLflow runs, `/v1/models` endpoint, model cards |
| Implemented **persistent user memory on 2 data stores** (Redis, MongoDB Atlas), secured with **Google OAuth 2.0** | §12, §13 | Redis key design, Mongo schemas, history / insights pages, OAuth flow |

**Optional stronger bullets once you have numbers (fill in from your own measurements):**
- "…ensemble improved F1 by **X pp** over the best single model on the Devign test split."
- "…ONNX INT8 quantization cut CodeBERT CPU p95 latency from **X ms to Y ms** with < **Z pp** F1 loss."
- "…Redis content-hash cache served **X%** of repeat analyses in < **Y ms**."

---

## 25. Interview Talking Points

**Architecture**
- *Why three services and not a monolith?* Different runtimes suit different jobs: the Node event loop for I/O-heavy orchestration, Python for the ML ecosystem, Next.js for SSR UI. Each scales independently (ML is CPU/RAM-heavy; the gateway is I/O-heavy). The cost is network hops and operational complexity, which you reduce with correlation IDs, tracing and contract tests.
- *Why REST and not gRPC or a message bus?* REST/JSON is simple, debuggable and has OpenAPI tooling. The async work already goes through BullMQ. gRPC would be a sensible upgrade for high-volume gateway→ML batches.
- *Why is the gateway the only public entry point?* One place for auth, rate limiting and validation; the ML service stays private.

**ML**
- *Why combine CodeBERT with tree models?* CodeBERT captures semantics from tokens; tree models capture structural metrics cheaply and are explainable with SHAP. Their errors are partly uncorrelated, so an ensemble helps.
- *How do you handle the 512-token limit?* Function-level segmentation with tree-sitter, then sliding windows with max-pooling over window scores.
- *Why calibrate?* Raw probabilities from different models aren't on the same scale; calibration makes weighted averaging and threshold policies meaningful.
- *How do you avoid leakage?* Deduplicate before splitting, split by project, and never tune on the test split.
- *How will the model improve?* The feedback loop produces labelled data; reviewed samples are added to the retraining set; model versions are tracked and the cache invalidates automatically.

**Data & Memory**
- *Why both Redis and MongoDB?* Redis is fast ephemeral state with TTLs, Pub/Sub and queues. MongoDB is durable, flexible documents for heterogeneous results, with aggregation for trends and vector search for similarity.
- *Cache key design?* `sha256(normalized code) + model-set version + policy`, so any model change invalidates naturally.

**Security**
- *OAuth details?* Authorization Code + PKCE; ID token checks (iss, aud, exp, nonce); HttpOnly cookies; backend tokens minted server-side and never exposed to the browser.
- *Untrusted code?* Never executed; parsed only; size and zip checks.

**What you'd do next**
- gRPC for internal batches, Kubernetes with HPA on queue depth, a language-specific fine-tuned model for Python/JS, and team workspaces.

---

## 26. Glossary

| Term | Meaning |
|---|---|
| **Unit** | A function or method extracted from source code; the basic unit of ML analysis |
| **Finding / Issue** | A flagged problem with location, severity, category and explanation |
| **Fingerprint** | Stable hash identifying "the same issue" across scans, used for diffing and suppression |
| **Risk score** | 0–100 aggregate of unit probabilities and rule severities for a file or scan |
| **Policy** | Threshold strategy for the ensemble: balanced, precision or recall |
| **SARIF** | Static Analysis Results Interchange Format, a standard JSON format for analyzer output |
| **SHAP** | SHapley Additive exPlanations: per-feature contribution to a prediction |
| **Integrated Gradients** | Attribution method that scores each input token's contribution in a neural model |
| **BFF** | Backend-for-Frontend: server-side layer in Next.js that talks to backend services |
| **DLQ** | Dead-letter queue: where jobs go after exhausting retries |
| **CWE** | Common Weakness Enumeration: standard IDs for software weakness types |
