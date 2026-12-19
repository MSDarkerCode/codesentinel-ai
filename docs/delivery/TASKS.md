# Task Inventory: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DEL-02 |
| Owner | Manav Sharma |
| Source of truth | `tools/delivery/tasks_data.py` (edit there, then run `python3 tools/delivery/build_delivery.py`) |
| Machine-readable | [`tasks.json`](tasks.json) |
| Related | [TASK_BREAKDOWN](TASK_BREAKDOWN.md) · [TASK_DEPENDENCIES](TASK_DEPENDENCIES.md) · [SPRINT_PLAN](SPRINT_PLAN.md) · [TASK_TEMPLATE](TASK_TEMPLATE.md) |

> ⚠️ The table below is **generated**. Manual edits inside the GENERATED markers are overwritten.

## 1. Conventions

| Field | Meaning |
|---|---|
| **ID** | `T-<WORKSTREAM>-<nnn>`, stable forever; never reused |
| **Agent** | Responsible role ([AGENT_ASSIGNMENTS](AGENT_ASSIGNMENTS.md)); `HU-OWNER` = human-only task |
| **Sprint** | Planned sprint ([SPRINT_PLAN](SPRINT_PLAN.md)); S0 = planning (done) |
| **Size** | Agent effort: **S** ≈ 2 h · **M** ≈ 4 h · **L** ≈ 8 h · **XL** ≈ 16 h. Owner tasks: **H<n>** = n hours |
| **Depends on** | Tasks that must be `done` first |
| **Refs** | Requirement IDs (FR, NFR, US, UC, SM, A, OQ, C), ADRs and design documents the task implements |
| **Status** | ⬜ todo · 🟦 in progress · 🟨 review · 🟥 blocked · ✅ done |

Detailed per-task fields (deliverable, acceptance) are in `tasks.json`. When a task is picked up, it is expanded into a task card using [TASK_TEMPLATE](TASK_TEMPLATE.md).

## 2. Inventory by Workstream

<!-- GENERATED:inventory -->
**143 tasks** · agent effort ≈ **626 h** · owner tasks ≈ **29 h** · ✅ done: 40 · ⬜ todo: 80 · 🟦 in_progress: 1 · 🟥 blocked: 22


### PLN: Planning & documentation (4)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-PLN-001 | Phase 1 requirements documents | DA-DOC | S0 | L | — | OBJ-1 | ✅ |
| T-PLN-002 | Phase 2 architecture documents + ADRs 0001–0026 | DA-DOC | S0 | XL | T-PLN-001 | ADR-0001 | ✅ |
| T-PLN-003 | Phase 3 AI/LLM documents + ADRs 0027–0035 | DA-DOC | S0 | XL | T-PLN-002 | ADR-0027 | ✅ |
| T-PLN-004 | Phase 4 delivery plan, task inventory and agent workflow | DA-LEAD | S0 | L | T-PLN-003 | — | ✅ |

### INF: Infrastructure, CI/CD, hosting (11)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-INF-001 | Monorepo scaffold: pnpm workspaces, Turborepo, shared tsconfig/eslint/prettier, folder layout | DA-INFRA | S1 | M | T-HUM-001 | ADR-0004, ADR-0026, SYSTEM_DESIGN | ✅ |
| T-INF-002 | Python toolchain for apps/ml and ml-research: uv, ruff, mypy, pytest | DA-INFRA | S1 | S | T-INF-001 | ADR-0026, TECH_STACK | ✅ |
| T-INF-003 | Docker Compose local stack (web, gateway, worker, ml, mongo, redis, otel collector) | DA-INFRA | S1 | M | T-GW-001, T-MLS-001, T-WEB-001 | NFR-PORT-01, NFR-PORT-02, US-044, DOCKER_ARCHITECTURE, ENVIRONMENT_CONFIGURATION | ✅ |
| T-INF-004 | CI pipeline: lint, typecheck, test per app with Turborepo affected graph | DA-INFRA | S1 | M | T-INF-001, T-INF-002 | NFR-PORT-03, NFR-MNT-01, NFR-MNT-03, CI_CD_PIPELINE | ✅ |
| T-INF-005 | Hosting spike: deploy ML hello-container with a dummy 150 MB model to 2 candidate hosts; measure RAM, cold start, sleep | DA-INFRA | S1 | M | T-MLS-001, T-HUM-001 | OQ-09, ADR-0021, A-13, A-14, DEPLOYMENT | ✅ |
| T-INF-009 | Worker hosting on Render free: options and a Proposed ADR (no background workers on free instances) | DA-INFRA | S2 | S | T-HUM-003 | ADR-0021, ADR-0007, OQ-09, D-012, DEPLOYMENT, DOCKER_ARCHITECTURE | ⬜ |
| T-INF-010 | Free-hours and sleep policy on Render free: chained wake-up, allowed uptime probes, health-check behaviour | DA-INFRA | S3 | S | T-HUM-003, T-INF-009 | ADR-0021, D-012, A-13, A-14, SCALABILITY, DEPLOYMENT, NFR-AVL-01 | ⬜ |
| T-INF-008 | ML memory gate: re-run the hosting spike with the real ML libraries, no CodeBERT, in the Render-like profiles | DA-INFRA | S5 | M | T-HUM-003, T-MLS-003, T-MLS-004 | ADR-0021, D-012, A-10, OQ-09, T-INF-005 | ⬜ |
| T-INF-011 | Turbo cache inputs: web#typecheck and web#test:int also depend on the apps/gateway files the Web tests import (cache gap found in T-GW-002) | DA-INFRA | S3 | S | T-INF-004 | T-GW-002 handoff, CI_CD_PIPELINE | ⬜ |
| T-INF-006 | SSE spike: 5-minute stream through Vercel and the chosen host; buffering/timeouts | DA-INFRA | S2 | S | T-HUM-003 | A-18, ADR-0008, OQ-07 | ⬜ |
| T-INF-007 | Staging/prod deployment pipeline: images, registry, host deploy, Vercel, migrations, smoke tests | DA-INFRA | S5 | L | T-INF-003, T-HUM-009, T-INF-008, T-INF-009 | NFR-PORT-03, NFR-PORT-04, ADR-0021, DEPLOYMENT, CI_CD_PIPELINE, ENVIRONMENT_CONFIGURATION, ROLLBACK_PLAN | ⬜ |

### CON: API contracts & shared packages (1)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-CON-001 | OpenAPI contracts package: gateway.yaml, ml.yaml, error envelope, TS codegen, contract-test harness | DA-BE | S1 | M | T-INF-001 | FR-SYS-02, FR-SYS-06, FR-SYS-07, ADR-0024, API_SPECIFICATION, API_CONTRACTS | ✅ |

### DB: Data layer (MongoDB, Redis) (4)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-DB-001 | MongoDB connection, migration runner, per-service DB users doc, base models (preferences, user_limits) | DA-BE | S2 | M | T-GW-001 | DATABASE_SCHEMA, ADR-0005 | ✅ |
| T-DB-002 | Redis clients (cmd/pub/sub), key builders with cs: prefix, TTL policy helper | DA-BE | S2 | S | T-GW-001 | REDIS_DESIGN, DATABASE_SCHEMA, ADR-0005 | ✅ |
| T-DB-004 | Web migration for identity indexes: TTL on session.expiresAt and verification.expiresAt, unique {providerId, accountId} on account | DA-BE | S2 | S | T-AUTH-001, T-DB-001 | ADR-0006, DATABASE_SCHEMA, T-AUTH-001 handoff | ⬜ |
| T-DB-003 | Scans, issues, feedback, suppressions, scan_sources models + index migrations | DA-BE | S3 | M | T-DB-001 | DATABASE_SCHEMA, FR-HIST-01, NFR-DATA-02 | ⬜ |

### AUTH: Authentication & authorization (7)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-AUTH-001 | Better Auth in Web: Google provider, MongoDB adapter, Redis secondary storage, session config | DA-BE | S2 | M | T-WEB-001, T-HUM-005, T-DB-002 | FR-AUTH-01, FR-AUTH-02, FR-AUTH-03, ADR-0006, US-001, US-002, AUTHENTICATION_FLOW | ✅ |
| T-AUTH-002 | JWT plugin + JWKS; Gateway jose verification middleware; Redis denylist | DA-BE | S2 | M | T-AUTH-001, T-GW-001 | ADR-0006, NFR-SEC-02, AUTHENTICATION, AUTHENTICATION_FLOW | ✅ |
| T-AUTH-003 | Roles and bans: admin plugin, requireAdmin, disabled-user handling | DA-BE | S2 | S | T-AUTH-002 | FR-AUTH-05, FR-AUTH-07, US-040, AUTHORIZATION_RULES | ✅ |
| T-AUTH-004 | Route protection (proxy.ts), login page, return-to, sign-out UI | DA-FE | S2 | S | T-AUTH-001 | FR-AUTH-04, US-001 | ✅ |
| T-AUTH-005 | dev:token script and local JWKS for Gateway-only development | DA-BE | S3 | S | T-AUTH-002 | ADR-0006, T-AUTH-002 handoff | ⬜ |
| T-AUTH-006 | admin:grant script (`pnpm --filter web admin:grant --email ...`) so the owner can grant the first admin without editing MongoDB by hand | DA-BE | S2 | S | T-AUTH-003 | AUTHORIZATION_RULES, ADR-0006, T-AUTH-003 handoff | 🟦 |
| T-AUTH-007 | Periodic denylist reconcile from user_limits.disabled (covers a runtime Redis flush) | DA-BE | S3 | S | T-AUTH-003 | REDIS_DESIGN, T-AUTH-003 handoff | ⬜ |

### GW: Gateway API (18)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-GW-001 | Gateway skeleton: Express 5, middleware chain, error handler, /healthz, /readyz, config validation | DA-BE | S1 | M | T-INF-001, T-CON-001 | FR-SYS-01, FR-SYS-02, FR-SYS-03, SYSTEM_DESIGN, BACKEND_ARCHITECTURE, API_RESPONSE_FORMAT | ✅ |
| T-GW-018 | Maintenance-mode middleware: writes return 503 DEPENDENCY_UNAVAILABLE while the maintenance flag is on | DA-BE | S3 | S | T-GW-002 | BACKUP_AND_RECOVERY, SYSTEM_DESIGN, T-GW-002 handoff | ⬜ |
| T-GW-002 | /me and /config endpoints; lazy preferences creation | DA-BE | S2 | S | T-AUTH-002, T-DB-001 | FR-AUTH-03, FR-PREF-01, API_SPECIFICATION | ✅ |
| T-GW-003 | Rate limiting (sliding window Lua), daily quotas, idempotency middleware | DA-BE | S3 | M | T-DB-002, T-AUTH-002 | FR-SYS-04, FR-SYS-05, FR-GST-01, NFR-SEC-11, BUSINESS_LOGIC, REQUEST_VALIDATION | ⬜ |
| T-GW-004 | ML client: undici pool, service JWT, retries, circuit breaker, in-process fallback rules | DA-BE | S4 | M | T-CON-001, T-MLS-001 | FR-ANL-12, NFR-AVL-03, NFR-AVL-05, ERROR_HANDLING, SERVICE_COMMUNICATION | ⬜ |
| T-GW-005 | Analysis orchestrator: normalize, hash, cache, personalize, persist; POST /analyze (sync + guest) | DA-BE | S4 | L | T-GW-004, T-GW-003, T-DB-003 | FR-ANL-03, FR-ANL-04, FR-ANL-05, FR-ANL-11, FR-HIST-01, FR-GST-02, US-011, US-012, BUSINESS_LOGIC, REQUEST_VALIDATION | ⬜ |
| T-GW-006 | Scans list/detail/issues, reevaluate policy, delete scan endpoints | DA-BE | S5 | M | T-GW-005 | FR-HIST-02, FR-HIST-06, FR-ML-08, FR-RES-03, US-021, US-023, US-028, AUTHORIZATION_RULES | ⬜ |
| T-GW-007 | Preferences API with Redis write-through snapshot | DA-BE | S6 | S | T-GW-002 | FR-PREF-01, FR-PREF-02, US-036, BUSINESS_LOGIC | ⬜ |
| T-GW-008 | Trends, dashboard summary aggregations, recent-scans cache | DA-BE | S6 | M | T-GW-006 | FR-HIST-03, FR-HIST-04, FR-DASH-03, US-024, BUSINESS_LOGIC | ⬜ |
| T-GW-009 | Admin overview endpoint (health, RPM, error rate, active users) + admin page | DA-BE | S6 | S | T-AUTH-003, T-OBS-001 | FR-ADM-01, US-038, AUTHORIZATION_RULES | ⬜ |
| T-GW-010 | Uploads: upload token, multipart, ZIP safety checks, allow-listed extensions | DA-BE | S7 | L | T-WRK-001, T-GW-003 | FR-ANL-06, FR-ANL-07, US-007, SECURITY, REQUEST_VALIDATION, BUSINESS_LOGIC | ⬜ |
| T-GW-011 | SSE broker, stream tokens, job status polling endpoint | DA-BE | S7 | M | T-WRK-001, T-INF-006 | FR-ANL-09, ADR-0008, AUTHENTICATION, SERVICE_COMMUNICATION, AUTHENTICATION_FLOW, RATE_LIMITING | ⬜ |
| T-GW-012 | Explain endpoint with explanation cache and code availability rules | DA-BE | S8 | S | T-MLS-008, T-GW-006 | US-016, US-017, ADR-0014, BUSINESS_LOGIC | ⬜ |
| T-GW-013 | Feedback, suppression, weaknesses aggregation job, insights API | DA-BE | S8 | M | T-WRK-001, T-GW-006 | FR-MEM-01, FR-MEM-02, FR-MEM-03, FR-MEM-04, US-025, US-026, BUSINESS_LOGIC | ⬜ |
| T-GW-014 | Re-scan diff endpoint + diff view | DA-BE | S8 | M | T-GW-006 | FR-HIST-05, US-027, BUSINESS_LOGIC | ⬜ |
| T-GW-015 | Exports: JSON, SARIF 2.1.0 (schema-validated), PDF (PDFKit) + export menu | DA-BE | S9 | L | T-GW-006 | FR-EXP-01, FR-EXP-02, FR-EXP-03, US-032, US-033, US-034, ADR-0019, BUSINESS_LOGIC, API_RESPONSE_FORMAT | ⬜ |
| T-GW-016 | Admin: queues/DLQ retry, users disable/quota, model metrics + pages | DA-BE | S9 | M | T-WRK-001, T-GW-009 | FR-ADM-02, FR-ADM-03, FR-ADM-04, US-039, US-040, AUTHORIZATION_RULES | ⬜ |
| T-GW-017 | Account deletion purge job + danger-zone UI | DA-BE | S9 | M | T-WRK-001, T-AUTH-001 | FR-AUTH-06, NFR-PRIV-02, US-003, BUSINESS_LOGIC | ⬜ |

### WRK: Worker & async jobs (3)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-WRK-001 | BullMQ queues, worker process, job state model, DLQ handling | DA-BE | S7 | M | T-DB-002, T-DB-003, T-INF-009 | FR-ANL-08, ADR-0007, NFR-AVL-04, API_CONTRACTS, SERVICE_COMMUNICATION | ⬜ |
| T-WRK-002 | Upload/repo scan processor: batching, checkpoints, cancel, aggregation | DA-BE | S7 | L | T-WRK-001, T-MLS-007 | FR-ANL-08, FR-ANL-13, US-008, US-010, BUSINESS_LOGIC | ⬜ |
| T-WRK-003 | Repo scan source adapter: tree/tarball fetch, ignore globs, file cap, rate-limit handling | DA-BE | S7 | M | T-INT-001, T-WRK-002 | FR-ANL-10, US-009, C-BUS-03 | ⬜ |

### INT: GitHub integration (2)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-INT-001 | GitHub connect flow, installation linking, repos/branches endpoints | DA-BE | S7 | M | T-HUM-012, T-DB-003 | FR-INT-01, US-009, ADR-0013, AUTHENTICATION_FLOW | ⬜ |
| T-INT-002 | Webhook receiver, PR scan job, summary/inline PR comments | DA-BE | S9 | L | T-INT-001, T-WRK-002 | FR-INT-02, FR-INT-03, FR-INT-04, US-031, BUSINESS_LOGIC | ⬜ |

### WEB: Web frontend (19)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-WEB-001 | Web skeleton: Next.js 16 App Router, Tailwind 4, shadcn init, ui-tokens package, theme provider | DA-FE | S1 | M | T-INF-001 | DESIGN_SYSTEM, ADR-0022, FRONTEND_ARCHITECTURE | ✅ |
| T-WEB-002 | App shell: sidebar, top bar (theme toggle, SignOutButton), responsive layout, error/not-found boundaries, L2 route guards | DA-FE | S2 | M | T-WEB-001, T-AUTH-004 | DESIGN_SYSTEM, NFR-USE-06, NFR-A11Y-02, ROUTING_SPECIFICATION, RESPONSIVE_DESIGN, AUTHORIZATION_RULES, T-AUTH-004 handoff | ⬜ |
| T-WEB-003 | Design-system components: SeverityBadge, RiskScore, ModelChip, AgreementBadge, KpiTile, EmptyState, Skeletons | DA-FE | S2 | L | T-WEB-001 | DESIGN_SYSTEM, NFR-A11Y-03, COMPONENT_ARCHITECTURE | ⬜ |
| T-WEB-004 | BFF proxy route with allow-list + typed Gateway client (openapi-typescript) | DA-FE | S2 | M | T-CON-001, T-AUTH-002 | SYSTEM_DESIGN, ADR-0003, FRONTEND_API_INTEGRATION | ✅ |
| T-WEB-005 | Analyze page: Monaco (dynamic), language selector, example snippets, keyboard analyze | DA-FE | S3 | L | T-WEB-003, T-WEB-004 | FR-ANL-01, FR-ANL-02, FR-GST-03, US-004, US-005, US-042, UI_UX_SPECIFICATION, RESPONSIVE_DESIGN | ⬜ |
| T-WEB-006 | Results panel: virtualized issue list, grouping/filters, Monaco markers + hover, issue detail drawer | DA-FE | S5 | L | T-WEB-005, T-GW-005 | FR-RES-01, FR-RES-02, FR-RES-03, FR-RES-04, FR-RES-07, US-013, US-014, US-015, COMPONENT_ARCHITECTURE, STATE_MANAGEMENT | ⬜ |
| T-WEB-007 | Models tab: model cards, agreement matrix, ensemble breakdown, policy switch | DA-FE | S5 | L | T-WEB-006, T-GW-006 | FR-MOD-01, FR-MOD-02, FR-MOD-03, FR-MOD-04, US-019, US-020, US-021, UI_UX_SPECIFICATION, STATE_MANAGEMENT | ⬜ |
| T-WEB-008 | Guest mode: demo page, guest limits UX, sign-in prompts | DA-FE | S5 | M | T-WEB-005, T-GW-005 | FR-GST-01, FR-GST-02, FR-GST-03, US-041, ROUTING_SPECIFICATION | ⬜ |
| T-WEB-009 | Unified dashboard: KPI row, three linked views, URL-synced filters | DA-FE | S6 | L | T-WEB-007, T-GW-008 | FR-DASH-01, FR-DASH-02, FR-DASH-03, FR-DASH-04, US-029, ADR-0022, UI_UX_SPECIFICATION, STATE_MANAGEMENT | ⬜ |
| T-WEB-010 | History page + trend charts (data-viz rules, table views) | DA-FE | S6 | M | T-GW-008 | FR-HIST-02, FR-HIST-03, US-023, US-024, UI_UX_SPECIFICATION | ⬜ |
| T-WEB-011 | Settings page: preferences and theme | DA-FE | S6 | S | T-GW-007 | FR-PREF-01, FR-PREF-03, US-036, UI_UX_SPECIFICATION | ⬜ |
| T-WEB-012 | Landing page with live demo entry and architecture overview | DA-FE | S6 | M | T-WEB-008 | NFR-USE-01, US-041, UI_UX_SPECIFICATION | ⬜ |
| T-WEB-013 | Upload UI + JobProgress with SSE and polling fallback | DA-FE | S7 | M | T-GW-010, T-GW-011 | US-007, US-008, US-010, FR-ANL-09, FRONTEND_API_INTEGRATION | ⬜ |
| T-WEB-014 | Repos page + repository risk heatmap (treemap) | DA-FE | S7 | M | T-WRK-003 | FR-DASH-05, US-030, RESPONSIVE_DESIGN | ⬜ |
| T-WEB-015 | Explain tab: SHAP chart and token heatmap | DA-FE | S8 | M | T-GW-012, T-WEB-006 | US-016, US-017, FR-RES-05, FR-RES-06 | ⬜ |
| T-WEB-016 | Feedback bar (optimistic + undo) and Insights page | DA-FE | S8 | M | T-GW-013 | US-025, US-026, STATE_MANAGEMENT | ⬜ |
| T-WEB-017 | AI UI: streaming explain panel, consent dialog, AI labels, 👍/👎, fallback labels | DA-FE | S9 | M | T-AI-004, T-AI-005 | FR-AI-07, FR-AI-08, FR-AI-09, GUARDRAILS, FRONTEND_API_INTEGRATION | 🟥 |
| T-WEB-018 | Command palette and keyboard shortcuts | DA-FE | S9 | S | T-WEB-009 | FR-UX-01, FR-UX-02, US-018, US-037, UI_UX_SPECIFICATION | ⬜ |
| T-WEB-019 | Fix UI: diff view, verification badge, copy patch | DA-FE | S11 | M | T-AI-011, T-WEB-017 | FR-AI-02, FR-AI-08 | 🟥 |

### MLD: ML data, training & benchmarks (9)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-MLD-001 | Dataset acquisition scripts for Devign (CodeXGLUE) and Big-Vul; licence notes; checksums | DA-ML | S1 | M | T-INF-002 | ADR-0011, C-BUS-04, A-07, DATASET_SPECIFICATION, DATA_PREPROCESSING, DATASET_LICENSES | ✅ |
| T-MLD-002 | Dedup + split pipeline: normalization hash, MinHash near-dups, official Devign split, Big-Vul train-only | DA-ML | S2 | L | T-MLD-001, T-HUM-004 | ADR-0011, NFR-ML-01, DATASET_SPECIFICATION | ✅ |
| T-MLD-003 | Feature extractor v1 (FEATURE_SPEC) shared by training and service | DA-ML | S3 | L | T-MLS-002 | FR-ML-03, SYSTEM_DESIGN, ML_MODEL_SPECIFICATION, FEATURE_ENGINEERING | ✅ |
| T-MLD-004 | Train XGBoost and Gradient Boosting with Optuna; MLflow tracking | DA-ML | S3 | L | T-MLD-002, T-MLD-003, T-MLS-003, T-MLS-010, T-MLS-011 | FR-ML-05, FR-ML-06, NFR-ML-05, SM-06, ML_MODEL_SPECIFICATION, XGBOOST_SPECIFICATION, GRADIENT_BOOSTING_SPECIFICATION, MODEL_TRAINING | ✅ |
| T-MLD-005 | CodeBERT fine-tuning script: resumable checkpoints, windowing, class weights, notebook wrapper | DA-ML | S3 | L | T-MLD-002 | FR-ML-04, A-06, C-TEC-07, ML_MODEL_SPECIFICATION, CODEBERT_SPECIFICATION, MODEL_TRAINING | ✅ |
| T-MLD-009 | DS-3/DS-4 known-bad / known-good suites (synthetic, own code, committed under ml-research/project/): ≥ 60 known-bad and ≥ 60 known-good units per DATASET_SPECIFICATION §3; measure rule hits per rule on known-good (≤ 1) and replace the 0.60 priors with measured values in a new pack version | DA-ML | S4 | M | T-MLS-003 | NFR-ML-06, MLT-31, AC-F03-7, DATASET_SPECIFICATION, STATIC_ANALYSIS_DESIGN | ⬜ |
| T-MLD-006 | Calibration, ensemble weights/thresholds and benchmark report (Devign test split) | DA-ML | S4 | L | T-MLD-004, T-HUM-007, T-MLD-009 | FR-ML-07, FR-ML-08, ADR-0010, SM-06, SM-07, SM-08, SM-09, MODEL_EVALUATION, MODEL_COMPARISON | ⬜ |
| T-MLD-007 | ONNX export + dynamic INT8 quantization; F1 and latency comparison | DA-ML | S4 | M | T-HUM-007 | ADR-0009, NFR-ML-04, NFR-PERF-03, SM-10, A-09, MODEL_EVALUATION, CODEBERT_SPECIFICATION | ⬜ |
| T-MLD-008 | Model cards and final benchmark report | DA-ML | S10 | S | T-HUM-008 | NFR-ML-07, SM-06, MODEL_EVALUATION, MODEL_COMPARISON, MODEL_REGISTRY, MODEL_CARD, MODEL_REGRESSION_TESTING | ⬜ |

### MLS: ML service (11)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-MLS-001 | ML service skeleton: FastAPI lifespan, health/ready, error envelope, service-JWT verification, structlog | DA-ML | S1 | M | T-INF-002, T-CON-001 | FR-SYS-01, NFR-SEC-03, ERROR_HANDLING, ML_ARCHITECTURE, MODEL_SERVING | ✅ |
| T-MLS-002 | Language detection, tree-sitter parsing and unit segmentation (functions/methods/module) | DA-ML | S2 | L | T-MLS-001 | FR-ML-01, FR-ANL-02, A-11, DATA_PREPROCESSING | ✅ |
| T-MLS-003 | Fast rules engine (tree-sitter queries) + top-20 rules per language with CWE/severity/remediation | DA-ML | S3 | L | T-MLS-002, T-HUM-004 | FR-ML-02, ADR-0012, ADR-0025 | ✅ |
| T-MLS-009 | Detector: C code that uses C++ keywords as identifiers (new, class) is read as C++; add a keyword-as-identifier check on the C tree; held-out set must not drop | DA-ML | S3 | S | T-MLS-002 | FR-ML-01, DATA_PREPROCESSING | ✅ |
| T-MLS-010 | segment.py: emit a unit for macro-wrapped C function headers (parenthesized_declarator, FUNC(name)(args)); re-run S-A and report the new UNSEGMENTED count; segmentation golden set and detection held-out set must not regress | DA-ML | S3 | S | T-MLS-002, T-MLD-002 | FR-ML-01, DATA_PREPROCESSING | ✅ |
| T-MLS-011 | features: units from T-MLS-010 header pairs get n_params from the header's argument list and n_early_returns judged against their block; owner-approved v1 correction before any model is trained (record it in FEATURE_ENGINEERING §3.2); update golden digests with the reason in the commit | DA-ML | S3 | S | T-MLD-003, T-MLS-010 | FR-ML-03, FEATURE_ENGINEERING | ✅ |
| T-MLS-004 | Model registry/manifest loader + inference runners (ORT, XGBoost, sklearn) + calibrators | DA-ML | S4 | L | T-MLD-006, T-MLD-007 | FR-ML-04, FR-ML-05, FR-ML-06, FR-ML-10, FR-ML-11, MODEL_REGISTRY, MODEL_VERSIONING | ⬜ |
| T-MLS-005 | /v1/analyze: full pipeline, ensemble, risk score (ADR-0016), fingerprints (ADR-0015), findings; quality pack (quality.high-complexity, deep-nesting, long-function, many-params) using UnitResult.metrics | DA-ML | S4 | L | T-MLS-003, T-MLS-004 | FR-ANL-05, FR-ML-07, FR-ML-09, ADR-0015, ADR-0016, ML_MODEL_SPECIFICATION, INFERENCE_PIPELINE | ⬜ |
| T-MLS-006 | ML performance: window batching, warm-up, readiness, memory budget validation | DA-ML | S5 | M | T-MLS-005 | NFR-PERF-01, NFR-PERF-03, A-10, MODEL_SERVING | ⬜ |
| T-MLS-007 | /v1/analyze/batch, /v1/segment and async deep-rules engine (Semgrep/Bandit, approved sources) | DA-ML | S7 | L | T-MLS-005, T-HUM-004 | FR-ANL-08, FR-ML-02, ADR-0012, INFERENCE_PIPELINE, CODE_EXECUTION_SANDBOX | ⬜ |
| T-MLS-008 | Explainability: SHAP for tree models; IG in separate ml-explain image | DA-ML | S8 | L | T-MLS-005 | FR-RES-05, FR-RES-06, ADR-0017, NFR-PERF-08, MODEL_SERVING, CODEBERT_SPECIFICATION | ⬜ |

### RUL: Static rules & rule docs (3)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-RUL-001 | Licence review of Semgrep rule sets and Bandit; recommend rule sources | DA-SEC | S1 | S | — | A-12, ADR-0012, C-BUS-05, DATASET_LICENSES | ✅ |
| T-RUL-002 | Rule docs (overview, why, safe patterns, false positives) for every fast rule | DA-DOC | S3 | L | T-MLS-003 | RAG_ARCHITECTURE, CHUNKING_STRATEGY, FR-RES-04 | ⬜ |
| T-RUL-003 | Rule backlog: c.signed-length, c.fopen-no-fclose, c.malloc-no-free, c.uninitialized-local, c.int-overflow-alloc, c.toctou-access, py.shadowed-builtin; each with fixtures; new pack version | DA-ML | S6 | M | T-MLS-003 | FR-ML-02, VULNERABILITY_DETECTION, BUG_DETECTION, STATIC_ANALYSIS_DESIGN | ⬜ |

### KB: Knowledge base (RAG data) (2)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-KB-001 | KB ingestion pipeline: source registry, licence gate, chunking, headers, dedupe, sanitize, embed, upsert | DA-AI | S8 | L | T-RUL-002, T-HUM-013, T-HUM-011 | RAG_ARCHITECTURE, CHUNKING_STRATEGY, OQ-26, A-29 | 🟥 |
| T-KB-002 | Atlas indexes kb_vec, kb_text, cu_vec via migrations; code_units collection | DA-AI | S7 | S | T-DB-001 | ADR-0030, VECTOR_DATABASE | 🟥 |

### AI: AI assistance layer (16)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-AI-001 | Retrieval service: query builder, hybrid search, RRF, rerank, MMR, packing, caches | DA-AI | S8 | L | T-KB-001, T-KB-002 | RETRIEVAL_STRATEGY, NFR-AI-07 | 🟥 |
| T-AI-002 | LLM client: provider adapter, models.yaml, prompt registry, structured outputs, caching, cost accounting | DA-AI | S7 | L | T-GW-001, T-HUM-013 | LLM_SPECIFICATION, MODEL_CONFIG, ADR-0028, ADR-0034 | 🟥 |
| T-AI-003 | Eval harness + EV-RAG suite + embedding bake-off (OQ-27) | DA-AI | S8 | L | T-AI-001 | EVALUATION, OQ-27, ADR-0029, NFR-AI-07 | 🟥 |
| T-AI-004 | AF-1 Explain workflow: P-EXPLAIN, SSE streaming, grounding checks, deterministic fallback | DA-AI | S8 | L | T-AI-001, T-AI-002 | FR-AI-01, FR-AI-11, NFR-AI-01, NFR-AI-09, HALLUCINATION_CONTROL | 🟥 |
| T-AI-005 | Guardrails: consent service, secret masking, injection screen, output checks O-1–O-12 | DA-AI | S8 | L | T-AI-002 | FR-AI-07, FR-AI-08, NFR-AI-06, NFR-AI-08, GUARDRAILS, ADR-0035 | 🟥 |
| T-AI-006 | AI budgets, kill switch and assist rate limits | DA-AI | S9 | M | T-AI-002, T-DB-002 | FR-AI-10, NFR-AI-03, AI_COST_OPTIMIZATION | 🟥 |
| T-AI-007 | EV-EXPLAIN, EV-INJ, EV-POLICY, EV-SECRETS suites + judge calibration | DA-AI | S9 | L | T-AI-004, T-AI-005 | EVALUATION, NFR-AI-04, NFR-AI-06, A-24 | 🟥 |
| T-AI-008 | AI observability: spans, metrics, ai_interactions, admin AI view | DA-AI | S9 | M | T-AI-004, T-OBS-001 | FR-AI-12, AI_OBSERVABILITY, NFR-AI-08 | 🟥 |
| T-AI-009 | ML /v1/verify-patch (parse, same unit, target resolved, no new serious, banned constructs, diff size) | DA-ML | S11 | L | T-MLS-005 | ADR-0031, NFR-AI-05, TOOL_DEFINITIONS | 🟥 |
| T-AI-010 | Agent runner + tool layer (scoped, strict schemas, caps, acceptance checks) | DA-AI | S11 | L | T-AI-002, T-AI-005 | ADR-0032, AGENT_DESIGN, TOOL_DEFINITIONS | 🟥 |
| T-AI-011 | AF-2 Fix Agent with Sonnet escalation + EV-FIX suite | DA-AI | S11 | L | T-AI-009, T-AI-010 | FR-AI-02, A-25, AGENT_WORKFLOWS | 🟥 |
| T-AI-012 | AF-3 Summary with number checks; PR comment integration | DA-AI | S11 | M | T-AI-002, T-INT-002 | FR-AI-03, HALLUCINATION_CONTROL | 🟥 |
| T-AI-013 | AF-4 Triage Agent (assist queue) with deterministic fallback | DA-AI | S12 | L | T-AI-010, T-WRK-001 | FR-AI-04, AGENT_WORKFLOWS | 🟥 |
| T-AI-014 | AF-5 Ask CodeSentinel: router, chat agent, thread memory + chat UI | DA-AI | S12 | L | T-AI-010 | FR-AI-05, MEMORY_DESIGN, EVALUATION | 🟥 |
| T-AI-015 | AF-6 Lessons batch generation + admin review UI | DA-AI | S12 | M | T-AI-002, T-KB-001 | FR-AI-06, GUARDRAILS | 🟥 |
| T-AI-016 | Similar-code search (FR-SRCH) on code_units with voyage-code-4 | DA-AI | S12 | M | T-KB-002, T-AI-003 | FR-SRCH-01, FR-SRCH-02, FR-ML-12, ADR-0029 | 🟥 |

### OBS: Observability (2)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-OBS-001 | Observability baseline: OTel in all services, pino/structlog with trace IDs, redaction tests | DA-INFRA | S3 | M | T-GW-001, T-MLS-001, T-WEB-001 | NFR-OBS-01, NFR-OBS-02, NFR-PRIV-03, ADR-0023, SECRET_DETECTION | ⬜ |
| T-OBS-002 | Production dashboards and alerts (platform; AI panels deferred, D-010) | DA-INFRA | S10 | M | T-OBS-001 | NFR-OBS-03, NFR-OBS-04, LOGGING_MONITORING, AI_OBSERVABILITY, MODEL_DRIFT_MONITORING, FAILURE_HANDLING | ⬜ |

### QA: Quality & testing (5)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-QA-001 | Test infrastructure: Vitest, Supertest, Testcontainers, pytest fixtures, Playwright with seeded session | DA-QA | S3 | M | T-GW-001, T-MLS-001, T-AUTH-001 | NFR-MNT-02, SYSTEM_DESIGN, TESTING_STRATEGY, UNIT_TEST_PLAN, INTEGRATION_TEST_PLAN | ⬜ |
| T-QA-002 | Contract tests gateway↔ML; E2E snippet flow (US-004–006, 011–014) | DA-QA | S5 | M | T-QA-001, T-GW-005, T-WEB-006 | NFR-MNT-04, US-004, US-006, TESTING_STRATEGY, API_TEST_PLAN, E2E_TEST_PLAN | ⬜ |
| T-QA-003 | Accessibility (axe) and Lighthouse CI on landing, dashboard, analyze | DA-QA | S6 | M | T-WEB-009, T-WEB-012 | NFR-A11Y-01, NFR-A11Y-05, SM-17, E2E_TEST_PLAN, PERFORMANCE_TEST_PLAN | ⬜ |
| T-QA-004 | k6 load scenarios L1–L6 (initial) and resilience tests (worker kill, ML stop) | DA-QA | S7 | M | T-WRK-002, T-INF-007 | NFR-PERF-01, NFR-SCAL-01, NFR-AVL-02, SCALABILITY, PERFORMANCE_TEST_PLAN, FAILURE_HANDLING | ⬜ |
| T-QA-005 | Full regression: E2E, cross-browser, final load tests vs. NFR targets | DA-QA | S10 | L | T-REL-002, T-QA-004 | NFR-CMP-01, NFR-PERF-01, NFR-PERF-02, SM-12, ACCEPTANCE_CRITERIA, E2E_TEST_PLAN, PERFORMANCE_TEST_PLAN | ⬜ |

### SEC: Security (3)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-SEC-001 | Security baseline in CI: Gitleaks, pnpm audit, pip-audit, repo SECURITY.md | DA-SEC | S1 | S | T-INF-004 | NFR-SEC-08, NFR-SEC-10, SECURITY, SECRET_DETECTION, DEPENDENCY_SECURITY | ✅ |
| T-SEC-002 | R1 security review: ownership tests for every resource, headers/CSP, ZAP baseline on staging | DA-SEC | S6 | M | T-GW-006, T-INF-007 | NFR-SEC-04, NFR-SEC-09, NFR-SEC-13, SECURITY, THREAT_MODEL, SECURITY_TEST_PLAN, AUTH_TESTING | ⬜ |
| T-SEC-003 | Final security review: ZAP, Trivy, pip-audit, threat-model and AI guardrail review | DA-SEC | S10 | M | T-REL-002 | SM-16, NFR-SEC-13, GUARDRAILS, THREAT_MODEL, SECURITY_TEST_PLAN, PRIVACY_POLICY_REQUIREMENTS | ⬜ |

### DOC: Documentation & release content (3)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-DOC-002 | Align specs with ADR-0021 and D-012: public JWT-protected hosted ML, lite profile, two memory figures | DA-DOC | S2 | M | T-HUM-003 | ADR-0021, D-012, SECURITY, ARCHITECTURE, API_CONTRACTS, SERVICE_COMMUNICATION, MODEL_SERVING, THREAT_MODEL | ⬜ |
| T-DOC-003 | Auth doc refresh: AUTHENTICATION §3.1 as-built, AUTHENTICATION_FLOW §2 state cookie and §3.1 no JWT_ALG, web env file lib/auth-env.ts, Web needs Mongo and Redis, REDIS_DESIGN §4.4 source is user_limits.disabled, ENVIRONMENT_CONFIGURATION FLAGS row (SYSTEM_DESIGN §10 defaults everywhere, override locally with FLAGS), DATABASE_USERS cs_gateway user find also serves GET /me profile reads, AUTH-32 and AUTHORIZATION_RULES §3 (BFF answers 401 UNAUTHENTICATED for a known user route without a session, 403 FORBIDDEN for unknown paths and wrong roles), FRONTEND_API_INTEGRATION §2 (types come from packages/contracts, not lib/gateway/types.gen.ts), TECH_STACK §5 line 104 (py-tree-sitter + four pinned grammar wheels, not tree-sitter-language-pack); CONFIDENCE_SCORING: rule confidence wording says 'estimated (prior)' until measured values exist | DA-DOC | S2 | S | T-HUM-006 | ADR-0006, AUTHENTICATION, AUTHENTICATION_FLOW, ENVIRONMENT_CONFIGURATION, DOCKER_ARCHITECTURE | ⬜ |
| T-DOC-001 | README, architecture overview, API docs, THIRD_PARTY_NOTICES, privacy page | DA-DOC | S10 | M | T-REL-002 | NFR-MNT-05, NFR-PRIV-05, OQ-17, SM-26, PRIVACY_POLICY_REQUIREMENTS, DATASET_LICENSES | ⬜ |

### REL: Releases (4)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-REL-001 | R1 release: prod deploy, smoke tests, demo script, release notes | DA-INFRA | S6 | M | T-WEB-009, T-WEB-010, T-WEB-011, T-QA-002, T-QA-003, T-SEC-002 | SM-01, SCOPE, DEPLOYMENT, ROLLBACK_PLAN, BACKUP_AND_RECOVERY | ⬜ |
| T-REL-002 | R2 release: deploy, smoke tests, release notes | DA-INFRA | S9 | M | T-INT-002, T-GW-015, T-GW-016, T-GW-017, T-WEB-013, T-WEB-014, T-WEB-015, T-WEB-016 | SM-02, SCOPE, DEPLOYMENT, ROLLBACK_PLAN | ⬜ |
| T-REL-003 | Beta launch: invite 10–20 users, feedback survey, monitoring plan | DA-LEAD | S10 | S | T-QA-005, T-SEC-003, T-HUM-014 | A-05, OQ-20, SM-18 | ⬜ |
| T-REL-004 | R3 release | DA-INFRA | S12 | S | T-REL-003 | SCOPE, DEPLOYMENT | ⬜ |

### HUM: Human-owned tasks (16)

| ID | Title | Agent | Sprint | Size | Depends on | Refs | Status |
|---|---|---|---|---|---|---|---|
| T-HUM-001 | Create accounts: GitHub repo, MongoDB Atlas, Redis provider, Vercel; invite agents' bot identity | HU-OWNER | S1 | H2 | — | C-BUD-02, ADR-0021 | ✅ |
| T-HUM-002 | Decide monthly budget ceiling (OQ-01) and AI spend cap | HU-OWNER | S1 | H1 | — | OQ-01, C-BUD-01, NFR-AI-03 | ✅ |
| T-HUM-003 | Choose container host from spike; accept or amend ADR-0021 | HU-OWNER | S1 | H1 | T-INF-005 | ADR-0021, OQ-09 | ✅ |
| T-HUM-004 | Approve dataset and rule-source licences (A-12, C-BUS-04) | HU-OWNER | S1 | H1 | T-RUL-001, T-MLD-001 | A-12, C-BUS-04, ADR-0012, DATASET_LICENSES | ✅ |
| T-HUM-005 | Create Google OAuth clients (dev/staging/prod) and consent screen (testing mode) | HU-OWNER | S2 | H1 | T-HUM-001 | C-BUS-02, A-16, AUTHENTICATION | ✅ |
| T-HUM-006 | Confirm Better Auth spike (plugin options on pinned version); accept ADR-0006 | HU-OWNER | S2 | H1 | T-AUTH-002 | ADR-0006, OQ-04 | ✅ |
| T-HUM-007 | Run CodeBERT training sessions on free GPU notebooks; upload checkpoints | HU-OWNER | S3 | H6 | T-MLD-005 | A-06, C-TEC-07 | ⬜ |
| T-HUM-008 | Review benchmark report; accept ensemble method (ADR-0010) and datasets (ADR-0011) | HU-OWNER | S4 | H2 | T-MLD-006, T-MLD-007 | ADR-0010, ADR-0011, SM-07, MODEL_EVALUATION | ⬜ |
| T-HUM-009 | Provision staging/prod secrets: Atlas per-service users, Redis, host, Vercel env | HU-OWNER | S5 | H2 | T-HUM-003 | SECURITY, NFR-SEC-08 | ⬜ |
| T-HUM-010 | Approve R1 release (go/no-go) | HU-OWNER | S6 | H1 | T-REL-001 | SM-01, ACCEPTANCE_CRITERIA | ⬜ |
| T-HUM-011 | Decide OQ-24 (promote AI explanations to R2): answered by D-010 (AI off); OQ-26 moved to T-HUM-013 | HU-OWNER | S7 | H1 | — | OQ-24, OQ-26, ADR-0027 | ✅ |
| T-HUM-012 | Register GitHub App (permissions per INTEGRATIONS §3) and store keys | HU-OWNER | S7 | H1 | T-HUM-009 | ADR-0013, C-BUS-03 | ⬜ |
| T-HUM-013 | Deferred (D-010). On AI re-enable: Anthropic API key with spend limits, OQ-26 KB licences; embeddings via local voyage-4-nano | HU-OWNER | S7 | H1 | T-HUM-011 | NFR-AI-03, LLM_SPECIFICATION, EMBEDDING_STRATEGY | 🟥 |
| T-HUM-014 | Privacy notice / terms review; move Google consent screen to production | HU-OWNER | S10 | H2 | T-DOC-001 | OQ-17, C-BUS-02, C-BUS-06 | ⬜ |
| T-HUM-015 | Recruit beta users; record demo video | HU-OWNER | S10 | H4 | T-REL-002 | A-05, OQ-20, SM-26 | ⬜ |
| T-HUM-016 | Review and publish lessons | HU-OWNER | S12 | H2 | T-AI-015 | FR-AI-06 | 🟥 |
<!-- /GENERATED:inventory -->

## 3. Changing the Inventory

1. Edit `tools/delivery/tasks_data.py` (add/modify tasks; never renumber).
2. Run `python3 tools/delivery/build_delivery.py`. It fails on unknown dependencies, cycles, dependencies scheduled after their dependents, missing epic membership or bad sizes, and warns when owner load exceeds 20 h in a sprint.
3. Commit data + regenerated docs in the same PR; CI runs the script with `--check`.
4. Scope changes (new features, moved releases) also need a [DECISIONS](DECISIONS.md) entry.
