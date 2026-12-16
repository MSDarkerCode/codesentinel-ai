# Service Boundaries: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-16 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [ARCHITECTURE §5](ARCHITECTURE.md) · [SYSTEM_DESIGN](SYSTEM_DESIGN.md) · [API_CONTRACTS](API_CONTRACTS.md) · [DATABASE_SCHEMA §2](DATABASE_SCHEMA.md) · [ADR-0002](ADR/0002-three-services-rest-json.md) · [AGENTS.md](../../AGENTS.md) |

This document says **which service is responsible for what**, and just as importantly, what each service must *not* do. Agents use it to decide where new code goes. If a change crosses a boundary described here, it needs an ADR.

---

## 1. The Three Services at a Glance

```mermaid
flowchart LR
    B[Browser] -->|cookie| W[① Web<br/>Next.js]
    B -->|stream / upload token| GA
    W -->|Bearer JWT| GA[② Gateway API<br/>Express]
    GA <-->|BullMQ · pub/sub| GW[② Gateway Worker]
    GA -->|service JWT| ML[③ ML<br/>FastAPI]
    GW -->|service JWT| ML
    GH[GitHub] -->|HMAC webhook| GA
    W --- MDBI[(MongoDB<br/>identity collections)]
    GA --- MDBD[(MongoDB<br/>domain collections)]
    GW --- MDBD
    GA --- R[(Redis)]
    GW --- R
    W --- R
```

| Service | One-sentence responsibility | Code path | Owning agent |
|---|---|---|---|
| **① Web** | Everything the user sees and the sign-in session | `apps/web` | DA-FE (auth server config: DA-BE) |
| **② Gateway** (API + Worker processes) | The system of record: business rules, user data, orchestration, jobs and integrations | `apps/gateway` | DA-BE |
| **③ ML** | Stateless code intelligence: parse, rule-check, score, explain, embed | `apps/ml` | DA-ML |

Shared packages: `packages/contracts` (OpenAPI + generated types; multi-owner review), `packages/ui-tokens` (DA-FE), `packages/config` (DA-INFRA).

---

## 2. Boundary Rules

| ID | Rule | Why |
|---|---|---|
| SB-1 | **Each MongoDB collection has exactly one writing service.** Others never write to it and read it only where §5 allows | No hidden coupling; clear migrations |
| SB-2 | **Services talk only through documented contracts** ([API_CONTRACTS](API_CONTRACTS.md)): REST/JSON, BullMQ jobs, Redis pub/sub events | Contract tests can catch breaks |
| SB-3 | **The browser never calls ML**, and never calls the Gateway with a session cookie; only short-lived, scoped tokens | Smaller attack surface |
| SB-4 | **ML is stateless and private**: no database, no user identity, no outbound internet at runtime | Easy to scale; can't leak user data |
| SB-5 | **Business rules live in the Gateway** (quotas, ownership, personalization, suppression, retention). Web only renders; ML only computes | One place to change behaviour |
| SB-6 | **Detection logic lives in ML** (rules, features, models, calibration, ensemble, risk, fingerprints). The Gateway never re-scores | Results are reproducible from the model set |
| SB-7 | **User code is never executed** anywhere, and is never stored beyond 24 h unless opted in (NFR-SEC-06, ADR-0014) | Safety and privacy |
| SB-8 | **The Worker is part of the Gateway service**: same code, same image, different entry point. It owns no data the API doesn't | Keeps "three services" honest (C-TEC-02) |
| SB-9 | **AI provider calls (LLM, embeddings) go out from the Gateway only**, through the AI module and its guardrails ([AI_SYSTEM_DESIGN](../ai/AI_SYSTEM_DESIGN.md)) | Consent, budget and logging in one place |
| SB-10 | **Cross-service changes are contract-first**: contract PR merged before either implementation (D-006) | Parallel agent work |

---

## 3. Service Responsibilities in Detail

### 3.1 ① Web (Next.js 16, React 19)

| Owns | Details |
|---|---|
| UI and routing | App Router pages: landing, analyze, dashboard, history, scan detail, settings, admin, docs |
| Sign-in and sessions | Better Auth server config (Google provider, MongoDB adapter, Redis secondary storage, JWT plugin, JWKS endpoint) |
| Identity data | Collections `user`, `session`, `account`, `verification`, `jwks` |
| BFF | Route handler `/api/bff/*` with an allow-list; mints 5-minute Gateway JWTs; forwards request ID and `traceparent` |
| Client state | TanStack Query cache, Zustand UI state, URL-synced filters |
| Presentation logic | Formatting, charts, editor markers, accessibility, themes |

| Does **not** own | Goes to |
|---|---|
| Scans, issues, preferences, feedback, any domain data | Gateway |
| Rate limits, quotas, ownership checks | Gateway |
| Any scoring, risk calculation or policy thresholds | ML (computed) / Gateway (applied) |
| Long-running work | Gateway Worker |

**Failure behaviour:** if the Gateway is down, Web shows a status banner and keeps already-loaded data; sign-in still works.

### 3.2 ② Gateway API process (Express 5)

| Owns | Details |
|---|---|
| Public REST API `/api/v1` | All endpoints in [API_SPECIFICATION §5](API_SPECIFICATION.md) |
| Authentication of API calls | JWT verification via Web's JWKS; stream/upload tokens; service JWTs to ML; denylist |
| Authorization | Role checks; ownership helper (`404` for others' data) |
| Domain data | `preferences`, `user_limits`, `scans`, `issues`, `scan_sources`, `feedback`, `suppressions`, `weaknesses`, `code_units`, `github_installations`, `repo_links`, `webhook_deliveries`, `audit_logs`, `events`, AI collections |
| Orchestration | Analysis orchestrator: normalize → cache → ML → personalize → persist |
| Cross-cutting | Rate limits, quotas, idempotency, caching, request IDs, error envelope, OpenAPI docs |
| Real-time | SSE broker (subscribes to Redis pub/sub, fans out to browsers) |
| Integrations | GitHub webhooks and API; AI providers (Anthropic, Voyage via Atlas) |
| Exports | JSON, SARIF, PDF generation |

| Does **not** own | Goes to |
|---|---|
| Parsing, rules, features, inference, calibration, risk formula, fingerprints | ML |
| Sign-in flow, identity records | Web |
| Work longer than ~15 s per request | Worker |
| Rendering HTML | Web |

### 3.3 ② Gateway Worker process

| Owns | Details |
|---|---|
| Queues | `analysis` (upload/repo scans), `pr-review`, `maintenance` (aggregates, purges, embeddings, exports) |
| Job lifecycle | Checkpoints, retries, cancellation, DLQ, progress events |
| Batching | Splitting files into ML batches (≤ 32 units / 512 KB) |

Same data ownership as the API process (SB-8). It never serves HTTP except a health endpoint.

### 3.4 ③ ML service (FastAPI, Python 3.13)

| Owns | Details |
|---|---|
| Language detection, parsing, segmentation | tree-sitter for C, C++, Python, JavaScript (TypeScript R2) |
| Static rules | Fast tree-sitter rules (sync); Semgrep/Bandit (async batch only) |
| Features | FEATURE_SPEC v1 ([FEATURE_ENGINEERING](../ml/FEATURE_ENGINEERING.md)) |
| Inference | CodeBERT (ONNX INT8), XGBoost, Gradient Boosting |
| Post-processing | Calibration, ensemble, policy thresholds, risk score, finding builder, fingerprints |
| Explanations | SHAP (tree models), Integrated Gradients (CodeBERT, separate `ml-explain` process) |
| Verification & local embeddings | `/v1/verify-patch`, `/v1/embed/text` (fallback embedder) |
| Model registry | Manifest loading, versions, `/v1/models` |

| Does **not** own | Why |
|---|---|
| Any persistence, user IDs, preferences, suppression | Stateless (SB-4); the Gateway personalizes |
| Caching of results | Gateway caches by content hash |
| Calling external APIs | No outbound internet at runtime |
| Model training | Lives in `ml-research/` (offline, not deployed) |

### 3.5 Offline: `ml-research/` (not a service)

Dataset preparation, training, calibration, benchmarking and export ([DATASET_SPECIFICATION](../ml/DATASET_SPECIFICATION.md), [MODEL_EVALUATION](../ml/MODEL_EVALUATION.md)). Its only output into the platform is a **versioned model set** (files + manifest) that the ML service loads. Shared code that must behave identically in training and serving (tokenization, feature extraction, normalization) lives in `apps/ml/app/pipeline/` and is imported by `ml-research/`, never copied.

---

## 4. Ownership of Shared Infrastructure

| Resource | Writers | Readers | Notes |
|---|---|---|---|
| MongoDB identity collections | Web | Gateway (read-only: `user` for admin views, denylist sync) | Better Auth owns schema |
| MongoDB domain collections | Gateway (API + Worker) | Gateway | — |
| MongoDB `kb_*` (AI knowledge base) | Ingest scripts (DA-AI, offline) | Gateway | Read-only at runtime |
| Redis `ba:*` | Web (Better Auth) | Web | — |
| Redis `cs:*` | Gateway (API + Worker) | Gateway | Full catalogue in [REDIS_DESIGN](REDIS_DESIGN.md) |
| Redis `bull:*` | Gateway (API enqueues, Worker consumes) | Gateway | — |
| Model store (files) | Owner via release of a model set | ML | Integrity hashes in manifest |
| `packages/contracts` | DA-BE (gateway.yaml), DA-ML (ml.yaml) | All | Changes need both sides' review |

---

## 5. Allowed Cross-Boundary Reads

| Reader | Data | Allowed? | Mechanism |
|---|---|---|---|
| Gateway | `user` (Web-owned) | ✅ read-only | Admin user list, role lookup fallback |
| Gateway | `session` | ❌ | Use JWT claims instead |
| Web | Any domain collection | ❌ | Call the Gateway API |
| ML | Anything in MongoDB/Redis | ❌ | Receives everything in the request |
| Worker | Same as Gateway API | ✅ | Same service |

---

## 6. Where Does It Go? (decision guide for agents)

| If you are adding… | Put it in | Not in |
|---|---|---|
| A new rule or detector | ML (`pipeline/rules/`) + rule doc | Gateway |
| A new user setting | Gateway (`preferences`) + Web settings page | Web local storage only |
| A new filter on results | Web (presentation) if data already returned; Gateway query param if server-side | ML |
| A threshold that changes what users see | ML manifest (model thresholds) or Gateway (personal policy) | Web |
| A background or scheduled task | Worker queue `maintenance` | API request handler |
| A call to an outside API | Gateway integration module | ML, Web server code |
| A new chart on the dashboard | Web; new aggregate endpoint in Gateway if needed | — |
| A new model | ML (`models/`), manifest, ensemble config (NFR-MNT-06) | Gateway changes limited to display of the new model name |
| Data needed by both training and serving | `apps/ml/app/pipeline/` | Duplicated in `ml-research/` |

---

## 7. Failure Isolation

| Failure | Web | Gateway API | Worker | ML |
|---|---|---|---|---|
| **Web down** | — | Unaffected (API, webhooks keep working) | Unaffected | Unaffected |
| **Gateway API down** | Banner; read-only cached views | — | Keeps processing queued jobs | Unaffected |
| **Worker down** | Jobs show "queued" | Accepts jobs; snippet analysis unaffected | — | Unaffected |
| **ML down** | Degraded banner | Rule-only results from cache or `ML_UNAVAILABLE` where no fallback (FR-ANL-12) | Jobs retry, then DLQ | — |
| **Redis down** | Sessions fall back to MongoDB | Cache bypassed; rate limits fail closed for guests, open (logged) for signed-in users; uploads/repo scans return `DEPENDENCY_UNAVAILABLE` ([REDIS_DESIGN §9](REDIS_DESIGN.md), [ERROR_HANDLING §6](ERROR_HANDLING.md)) | Paused | Unaffected |
| **MongoDB down** | Sign-in fails | `DEPENDENCY_UNAVAILABLE` for persistence; guest analysis still works | Paused | Unaffected |

---

## 8. Scaling Units

| Service | Scales by | Stateful? |
|---|---|---|
| Web | Replicas (serverless or containers) | No |
| Gateway API | Replicas; SSE fan-out via Redis | No |
| Worker | Processes × concurrency per queue | No (state in Redis/Mongo) |
| ML | Replicas; workers per replica bounded by RAM (A-10) | No |

Details: [SCALABILITY](SCALABILITY.md).

---

## 9. Changing a Boundary

1. Write a *Proposed* ADR explaining the new responsibility split.
2. Update this document, [ARCHITECTURE §5](ARCHITECTURE.md) and affected contracts in the same PR.
3. Owner accepts the ADR before implementation starts.
