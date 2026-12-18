# Sprint Plan: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DEL-05 |
| Owner | Manav Sharma |
| Cadence | One-week sprints, Monday → Sunday (IST) |
| Source of truth | `tools/delivery/tasks_data.py` → generated sections below |
| Related | [IMPLEMENTATION_PLAN](IMPLEMENTATION_PLAN.md) · [AGENT_ASSIGNMENTS](AGENT_ASSIGNMENTS.md) · [PROGRESS](PROGRESS.md) |

---

## 1. Cadence for an Agent Team

| When | Ritual | Who | Output |
|---|---|---|---|
| Monday (start) | **Sprint planning** (30 min) | Owner + DA-LEAD | Confirm sprint tasks, order critical-path tasks first, dispatch task cards, schedule owner tasks |
| Daily | **Async stand-up** | Every active agent | One line per task in the agent's handoff log: done / next / blocked ([HANDOFF §4](HANDOFF.md)) |
| Daily | **Review window** (≈ 1–2 h) | Owner, DA-LEAD | PR reviews, merges, blocker triage |
| Wednesday | **Mid-sprint check** | DA-LEAD | Re-plan if critical path slips; update [BLOCKERS](BLOCKERS.md) |
| Sunday (end) | **Sprint review/demo** | Owner | Demo the sprint goal; milestone checklist |
| Sunday | **Retro** (15 min) | Owner + DA-LEAD | One keep / one change → [DECISIONS](DECISIONS.md) if it's a process change |
| Sunday | **Housekeeping** | DA-LEAD | Regenerate docs, update PROGRESS, CHANGELOG |

## 2. Capacity Model

| Resource | Capacity | Notes |
|---|---|---|
| Owner (HU-OWNER) | **20 h/week** (A-21) | Own tasks + reviews (S 15 min, M 30 min, L 1 h, XL 2 h per task) |
| Agent role instance | ~24 effort-hours/week guideline | Effort-hours are estimates of agent working time, not wall-clock |
| Parallel instances | ≤ 2 per role | Used in S3 (DA-ML), S7 (DA-BE) and S8 (DA-AI) |
| WIP | ≤ 2 in-progress tasks per instance | Prevents half-done work |

The real constraint is **owner review time**, not agent throughput. Each sprint below shows owner load; the generator warns above 20 h.

## 3. Sprint Overview

| Sprint | Dates | Goal | Milestone |
|---|---|---|---|
| S0 | 14–20 Dec 2026 | Planning docs (done) | — |
| S1 | 21–27 Dec | Foundations, skeletons, CI, spikes | M0 |
| S2 | 28 Dec – 3 Jan | Auth, app shell, parsing, data pipeline | — |
| S3 | 4–10 Jan | Training, fast rules, editor, middleware | — |
| S4 | 11–17 Jan | Benchmarks, ONNX, ML analyze, orchestration | M1 |
| S5 | 18–24 Jan | Snippet E2E, results + models views, staging | M2 |
| S6 | 25–31 Jan | History, dashboard, R1 | M3 |
| S7 | 1–7 Feb | Async jobs, uploads, SSE, GitHub repos | — |
| S8 | 8–14 Feb | Explainability, feedback, KB + AI explain | M4 |
| S9 | 15–21 Feb | PR bot, exports, AI UI/evals, admin, R2 | M5 |
| S10 | 22–28 Feb | Hardening, docs, beta | M6 |
| S11 | 1–7 Mar | Verified fixes, summaries, agent runtime | — |
| S12 | 8–14 Mar | Triage, chat, lessons, semantic search, R3 | M7 |

Holiday note: S1–S2 span 25 Dec and 1 Jan. Owner tasks in those sprints are kept light (≤ 11 h) and scheduled away from the holidays.

## 4. Workload Matrix (effort-hours)

<!-- GENERATED:workload -->
| Agent | S0 | S1 | S2 | S3 | S4 | S5 | S6 | S7 | S8 | S9 | S10 | S11 | S12 | Total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DA-LEAD | 8 | · | · | · | · | · | · | · | · | · | 2 | · | · | **10** |
| DA-INFRA | · | 18 | 4 | 8 | · | 12 | 4 | · | · | 4 | 4 | · | 2 | **56** |
| DA-FE | · | 4 | 18 | 8 | · | 20 | 18 | 8 | 8 | 6 | · | 4 | · | **94** |
| DA-BE | · | 8 | 22 | 14 | 12 | 4 | 8 | 32 | 10 | 24 | · | · | · | **134** |
| DA-ML | · | 8 | 16 | 38 | 32 | 4 | 4 | 8 | 8 | · | 2 | 8 | · | **128** |
| DA-AI | · | · | · | · | · | · | · | 10 | 40 | 16 | · | 20 | 24 | **110** |
| DA-QA | · | · | · | 4 | · | 4 | 4 | 4 | · | · | 8 | · | · | **24** |
| DA-SEC | · | 4 | · | · | · | · | 4 | · | · | · | 4 | · | · | **12** |
| DA-DOC | 40 | · | 6 | 8 | · | · | · | · | · | · | 4 | · | · | **58** |
| HU-OWNER | · | 5 | 2 | 6 | 2 | 2 | 1 | 3 | · | · | 6 | · | 2 | **29** |
| *Owner incl. reviews* | *0.0* | *5.0* | *5.2* | *13.5* | *7.5* | *7.5* | *6.2* | *10.8* | *8.2* | *6.2* | *9.0* | *4.0* | *5.2* | *88* |
<!-- /GENERATED:workload -->

## 5. Sprint Details

<!-- GENERATED:sprints -->

### S0 · 2026-12-14 → 2026-12-20

**Goal:** Planning: requirements, architecture, AI design, delivery plan

| ID | Task | Agent | Size | Depends on | Status |
|---|---|---|---|---|---|
| T-PLN-001 | Phase 1 requirements documents | DA-DOC | L | — | ✅ |
| T-PLN-002 | Phase 2 architecture documents + ADRs 0001–0026 | DA-DOC | XL | T-PLN-001 | ✅ |
| T-PLN-003 | Phase 3 AI/LLM documents + ADRs 0027–0035 | DA-DOC | XL | T-PLN-002 | ✅ |
| T-PLN-004 | Phase 4 delivery plan, task inventory and agent workflow | DA-LEAD | L | T-PLN-003 | ✅ |

*Load:* DA-DOC 40 h · DA-LEAD 8 h · **owner time (own tasks + reviews) ≈ 0.0 h / 20 h**

### S1 · 2026-12-21 → 2026-12-27

**Goal:** Foundations: monorepo, skeletons, CI, spikes  
**Milestone:** M0: Walking skeleton: all services start with one command; CI green

| ID | Task | Agent | Size | Depends on | Status |
|---|---|---|---|---|---|
| T-CON-001 | OpenAPI contracts package: gateway.yaml, ml.yaml, error envelope, TS codegen, contract-test harness | DA-BE | M | T-INF-001 | ✅ |
| T-GW-001 | Gateway skeleton: Express 5, middleware chain, error handler, /healthz, /readyz, config validation | DA-BE | M | T-INF-001, T-CON-001 | ✅ |
| T-WEB-001 | Web skeleton: Next.js 16 App Router, Tailwind 4, shadcn init, ui-tokens package, theme provider | DA-FE | M | T-INF-001 | ✅ |
| T-INF-001 | Monorepo scaffold: pnpm workspaces, Turborepo, shared tsconfig/eslint/prettier, folder layout | DA-INFRA | M | T-HUM-001 | ✅ |
| T-INF-002 | Python toolchain for apps/ml and ml-research: uv, ruff, mypy, pytest | DA-INFRA | S | T-INF-001 | ✅ |
| T-INF-003 | Docker Compose local stack (web, gateway, worker, ml, mongo, redis, otel collector) | DA-INFRA | M | T-GW-001, T-MLS-001, T-WEB-001 | ✅ |
| T-INF-004 | CI pipeline: lint, typecheck, test per app with Turborepo affected graph | DA-INFRA | M | T-INF-001, T-INF-002 | ✅ |
| T-INF-005 | Hosting spike: deploy ML hello-container with a dummy 150 MB model to 2 candidate hosts; measure RAM, cold start, sleep | DA-INFRA | M | T-MLS-001, T-HUM-001 | ✅ |
| T-MLD-001 | Dataset acquisition scripts for Devign (CodeXGLUE) and Big-Vul; licence notes; checksums | DA-ML | M | T-INF-002 | ✅ |
| T-MLS-001 | ML service skeleton: FastAPI lifespan, health/ready, error envelope, service-JWT verification, structlog | DA-ML | M | T-INF-002, T-CON-001 | ✅ |
| T-RUL-001 | Licence review of Semgrep rule sets and Bandit; recommend rule sources | DA-SEC | S | — | ✅ |
| T-SEC-001 | Security baseline in CI: Gitleaks, pnpm audit, pip-audit, repo SECURITY.md | DA-SEC | S | T-INF-004 | ✅ |
| T-HUM-001 | Create accounts: GitHub repo, MongoDB Atlas, Redis provider, Vercel; invite agents' bot identity | HU-OWNER | H2 | — | ✅ |
| T-HUM-002 | Decide monthly budget ceiling (OQ-01) and AI spend cap | HU-OWNER | H1 | — | ✅ |
| T-HUM-003 | Choose container host from spike; accept or amend ADR-0021 | HU-OWNER | H1 | T-INF-005 | ✅ |
| T-HUM-004 | Approve dataset and rule-source licences (A-12, C-BUS-04) | HU-OWNER | H1 | T-RUL-001, T-MLD-001 | ✅ |

*Load:* DA-BE 8 h · DA-FE 4 h · DA-INFRA 18 h · DA-ML 8 h · DA-SEC 4 h · HU-OWNER 5 h · **owner time (own tasks + reviews) ≈ 5.0 h / 20 h**

### S2 · 2026-12-28 → 2027-01-03

**Goal:** Auth, app shell, parsing; data pipeline starts

| ID | Task | Agent | Size | Depends on | Status |
|---|---|---|---|---|---|
| T-AUTH-001 | Better Auth in Web: Google provider, MongoDB adapter, Redis secondary storage, session config | DA-BE | M | T-WEB-001, T-HUM-005, T-DB-002 | ✅ |
| T-AUTH-002 | JWT plugin + JWKS; Gateway jose verification middleware; Redis denylist | DA-BE | M | T-AUTH-001, T-GW-001 | ✅ |
| T-AUTH-003 | Roles and bans: admin plugin, requireAdmin, disabled-user handling | DA-BE | S | T-AUTH-002 | ✅ |
| T-AUTH-006 | admin:grant script (`pnpm --filter web admin:grant --email ...`) so the owner can grant the first admin without editing MongoDB by hand | DA-BE | S | T-AUTH-003 | ⬜ |
| T-DB-001 | MongoDB connection, migration runner, per-service DB users doc, base models (preferences, user_limits) | DA-BE | M | T-GW-001 | ✅ |
| T-DB-002 | Redis clients (cmd/pub/sub), key builders with cs: prefix, TTL policy helper | DA-BE | S | T-GW-001 | ✅ |
| T-DB-004 | Web migration for identity indexes: TTL on session.expiresAt and verification.expiresAt, unique {providerId, accountId} on account | DA-BE | S | T-AUTH-001, T-DB-001 | ⬜ |
| T-GW-002 | /me and /config endpoints; lazy preferences creation | DA-BE | S | T-AUTH-002, T-DB-001 | ✅ |
| T-DOC-002 | Align specs with ADR-0021 and D-012: public JWT-protected hosted ML, lite profile, two memory figures | DA-DOC | M | T-HUM-003 | ⬜ |
| T-DOC-003 | Auth doc refresh: AUTHENTICATION §3.1 as-built, AUTHENTICATION_FLOW §2 state cookie and §3.1 no JWT_ALG, web env file lib/auth-env.ts, Web needs Mongo and Redis, REDIS_DESIGN §4.4 source is user_limits.disabled, ENVIRONMENT_CONFIGURATION FLAGS row (SYSTEM_DESIGN §10 defaults everywhere, override locally with FLAGS), DATABASE_USERS cs_gateway user find also serves GET /me profile reads, AUTH-32 and AUTHORIZATION_RULES §3 (BFF answers 401 UNAUTHENTICATED for a known user route without a session, 403 FORBIDDEN for unknown paths and wrong roles), FRONTEND_API_INTEGRATION §2 (types come from packages/contracts, not lib/gateway/types.gen.ts), TECH_STACK §5 line 104 (py-tree-sitter + four pinned grammar wheels, not tree-sitter-language-pack); CONFIDENCE_SCORING: rule confidence wording says 'estimated (prior)' until measured values exist | DA-DOC | S | T-HUM-006 | ⬜ |
| T-AUTH-004 | Route protection (proxy.ts), login page, return-to, sign-out UI | DA-FE | S | T-AUTH-001 | ✅ |
| T-WEB-002 | App shell: sidebar, top bar (theme toggle, SignOutButton), responsive layout, error/not-found boundaries, L2 route guards | DA-FE | M | T-WEB-001, T-AUTH-004 | ⬜ |
| T-WEB-003 | Design-system components: SeverityBadge, RiskScore, ModelChip, AgreementBadge, KpiTile, EmptyState, Skeletons | DA-FE | L | T-WEB-001 | ⬜ |
| T-WEB-004 | BFF proxy route with allow-list + typed Gateway client (openapi-typescript) | DA-FE | M | T-CON-001, T-AUTH-002 | ✅ |
| T-INF-006 | SSE spike: 5-minute stream through Vercel and the chosen host; buffering/timeouts | DA-INFRA | S | T-HUM-003 | ⬜ |
| T-INF-009 | Worker hosting on Render free: options and a Proposed ADR (no background workers on free instances) | DA-INFRA | S | T-HUM-003 | ⬜ |
| T-MLD-002 | Dedup + split pipeline: normalization hash, MinHash near-dups, official Devign split, Big-Vul train-only | DA-ML | L | T-MLD-001, T-HUM-004 | ✅ |
| T-MLS-002 | Language detection, tree-sitter parsing and unit segmentation (functions/methods/module) | DA-ML | L | T-MLS-001 | ✅ |
| T-HUM-005 | Create Google OAuth clients (dev/staging/prod) and consent screen (testing mode) | HU-OWNER | H1 | T-HUM-001 | ✅ |
| T-HUM-006 | Confirm Better Auth spike (plugin options on pinned version); accept ADR-0006 | HU-OWNER | H1 | T-AUTH-002 | ✅ |

*Load:* DA-BE 22 h · DA-DOC 6 h · DA-FE 18 h · DA-INFRA 4 h · DA-ML 16 h · HU-OWNER 2 h · **owner time (own tasks + reviews) ≈ 5.2 h / 20 h**

### S3 · 2027-01-04 → 2027-01-10

**Goal:** Training, fast rules, editor, platform middleware

| ID | Task | Agent | Size | Depends on | Status |
|---|---|---|---|---|---|
| T-AUTH-005 | dev:token script and local JWKS for Gateway-only development | DA-BE | S | T-AUTH-002 | ⬜ |
| T-AUTH-007 | Periodic denylist reconcile from user_limits.disabled (covers a runtime Redis flush) | DA-BE | S | T-AUTH-003 | ⬜ |
| T-DB-003 | Scans, issues, feedback, suppressions, scan_sources models + index migrations | DA-BE | M | T-DB-001 | ⬜ |
| T-GW-003 | Rate limiting (sliding window Lua), daily quotas, idempotency middleware | DA-BE | M | T-DB-002, T-AUTH-002 | ⬜ |
| T-GW-018 | Maintenance-mode middleware: writes return 503 DEPENDENCY_UNAVAILABLE while the maintenance flag is on | DA-BE | S | T-GW-002 | ⬜ |
| T-RUL-002 | Rule docs (overview, why, safe patterns, false positives) for every fast rule | DA-DOC | L | T-MLS-003 | ⬜ |
| T-WEB-005 | Analyze page: Monaco (dynamic), language selector, example snippets, keyboard analyze | DA-FE | L | T-WEB-003, T-WEB-004 | ⬜ |
| T-INF-010 | Free-hours and sleep policy on Render free: chained wake-up, allowed uptime probes, health-check behaviour | DA-INFRA | S | T-HUM-003, T-INF-009 | ⬜ |
| T-INF-011 | Turbo cache inputs: web#typecheck and web#test:int also depend on the apps/gateway files the Web tests import (cache gap found in T-GW-002) | DA-INFRA | S | T-INF-004 | ⬜ |
| T-OBS-001 | Observability baseline: OTel in all services, pino/structlog with trace IDs, redaction tests | DA-INFRA | M | T-GW-001, T-MLS-001, T-WEB-001 | ⬜ |
| T-MLD-003 | Feature extractor v1 (FEATURE_SPEC) shared by training and service | DA-ML | L | T-MLS-002 | ✅ |
| T-MLD-004 | Train XGBoost and Gradient Boosting with Optuna; MLflow tracking | DA-ML | L | T-MLD-002, T-MLD-003, T-MLS-003, T-MLS-010, T-MLS-011 | ⬜ |
| T-MLD-005 | CodeBERT fine-tuning script: resumable checkpoints, windowing, class weights, notebook wrapper | DA-ML | L | T-MLD-002 | ⬜ |
| T-MLS-003 | Fast rules engine (tree-sitter queries) + top-20 rules per language with CWE/severity/remediation | DA-ML | L | T-MLS-002, T-HUM-004 | ✅ |
| T-MLS-009 | Detector: C code that uses C++ keywords as identifiers (new, class) is read as C++; add a keyword-as-identifier check on the C tree; held-out set must not drop | DA-ML | S | T-MLS-002 | ⬜ |
| T-MLS-010 | segment.py: emit a unit for macro-wrapped C function headers (parenthesized_declarator, FUNC(name)(args)); re-run S-A and report the new UNSEGMENTED count; segmentation golden set and detection held-out set must not regress | DA-ML | S | T-MLS-002, T-MLD-002 | ✅ |
| T-MLS-011 | features: units from T-MLS-010 header pairs get n_params from the header's argument list and n_early_returns judged against their block; owner-approved v1 correction before any model is trained (record it in FEATURE_ENGINEERING §3.2); update golden digests with the reason in the commit | DA-ML | S | T-MLD-003, T-MLS-010 | ✅ |
| T-QA-001 | Test infrastructure: Vitest, Supertest, Testcontainers, pytest fixtures, Playwright with seeded session | DA-QA | M | T-GW-001, T-MLS-001, T-AUTH-001 | ⬜ |
| T-HUM-007 | Run CodeBERT training sessions on free GPU notebooks; upload checkpoints | HU-OWNER | H6 | T-MLD-005 | ⬜ |

*Load:* DA-BE 14 h · DA-DOC 8 h · DA-FE 8 h · DA-INFRA 8 h · DA-ML 38 h · DA-QA 4 h · HU-OWNER 6 h · **owner time (own tasks + reviews) ≈ 13.5 h / 20 h**

### S4 · 2027-01-11 → 2027-01-17

**Goal:** Benchmarks, ONNX, ML analyze, gateway orchestration  
**Milestone:** M1: Models benchmarked; ML /v1/analyze returns real predictions

| ID | Task | Agent | Size | Depends on | Status |
|---|---|---|---|---|---|
| T-GW-004 | ML client: undici pool, service JWT, retries, circuit breaker, in-process fallback rules | DA-BE | M | T-CON-001, T-MLS-001 | ⬜ |
| T-GW-005 | Analysis orchestrator: normalize, hash, cache, personalize, persist; POST /analyze (sync + guest) | DA-BE | L | T-GW-004, T-GW-003, T-DB-003 | ⬜ |
| T-MLD-006 | Calibration, ensemble weights/thresholds and benchmark report (Devign test split) | DA-ML | L | T-MLD-004, T-HUM-007, T-MLD-009 | ⬜ |
| T-MLD-007 | ONNX export + dynamic INT8 quantization; F1 and latency comparison | DA-ML | M | T-HUM-007 | ⬜ |
| T-MLD-009 | DS-3/DS-4 known-bad / known-good suites (synthetic, own code, committed under ml-research/project/): ≥ 60 known-bad and ≥ 60 known-good units per DATASET_SPECIFICATION §3; measure rule hits per rule on known-good (≤ 1) and replace the 0.60 priors with measured values in a new pack version | DA-ML | M | T-MLS-003 | ⬜ |
| T-MLS-004 | Model registry/manifest loader + inference runners (ORT, XGBoost, sklearn) + calibrators | DA-ML | L | T-MLD-006, T-MLD-007 | ⬜ |
| T-MLS-005 | /v1/analyze: full pipeline, ensemble, risk score (ADR-0016), fingerprints (ADR-0015), findings; quality pack (quality.high-complexity, deep-nesting, long-function, many-params) using UnitResult.metrics | DA-ML | L | T-MLS-003, T-MLS-004 | ⬜ |
| T-HUM-008 | Review benchmark report; accept ensemble method (ADR-0010) and datasets (ADR-0011) | HU-OWNER | H2 | T-MLD-006, T-MLD-007 | ⬜ |

*Load:* DA-BE 12 h · DA-ML 32 h · HU-OWNER 2 h · **owner time (own tasks + reviews) ≈ 7.5 h / 20 h**

### S5 · 2027-01-18 → 2027-01-24

**Goal:** End-to-end snippet analysis with results and models views  
**Milestone:** M2: Snippet analysis end to end in staging (paste → results → model outputs)

| ID | Task | Agent | Size | Depends on | Status |
|---|---|---|---|---|---|
| T-GW-006 | Scans list/detail/issues, reevaluate policy, delete scan endpoints | DA-BE | M | T-GW-005 | ⬜ |
| T-WEB-006 | Results panel: virtualized issue list, grouping/filters, Monaco markers + hover, issue detail drawer | DA-FE | L | T-WEB-005, T-GW-005 | ⬜ |
| T-WEB-007 | Models tab: model cards, agreement matrix, ensemble breakdown, policy switch | DA-FE | L | T-WEB-006, T-GW-006 | ⬜ |
| T-WEB-008 | Guest mode: demo page, guest limits UX, sign-in prompts | DA-FE | M | T-WEB-005, T-GW-005 | ⬜ |
| T-INF-007 | Staging/prod deployment pipeline: images, registry, host deploy, Vercel, migrations, smoke tests | DA-INFRA | L | T-INF-003, T-HUM-009, T-INF-008, T-INF-009 | ⬜ |
| T-INF-008 | ML memory gate: re-run the hosting spike with the real ML libraries, no CodeBERT, in the Render-like profiles | DA-INFRA | M | T-HUM-003, T-MLS-003, T-MLS-004 | ⬜ |
| T-MLS-006 | ML performance: window batching, warm-up, readiness, memory budget validation | DA-ML | M | T-MLS-005 | ⬜ |
| T-QA-002 | Contract tests gateway↔ML; E2E snippet flow (US-004–006, 011–014) | DA-QA | M | T-QA-001, T-GW-005, T-WEB-006 | ⬜ |
| T-HUM-009 | Provision staging/prod secrets: Atlas per-service users, Redis, host, Vercel env | HU-OWNER | H2 | T-HUM-003 | ⬜ |

*Load:* DA-BE 4 h · DA-FE 20 h · DA-INFRA 12 h · DA-ML 4 h · DA-QA 4 h · HU-OWNER 2 h · **owner time (own tasks + reviews) ≈ 7.5 h / 20 h**

### S6 · 2027-01-25 → 2027-01-31

**Goal:** History, memory, dashboard; R1 release  
**Milestone:** M3: R1 (MVP) live: history, dashboard, guest mode (SM-01)

| ID | Task | Agent | Size | Depends on | Status |
|---|---|---|---|---|---|
| T-GW-007 | Preferences API with Redis write-through snapshot | DA-BE | S | T-GW-002 | ⬜ |
| T-GW-008 | Trends, dashboard summary aggregations, recent-scans cache | DA-BE | M | T-GW-006 | ⬜ |
| T-GW-009 | Admin overview endpoint (health, RPM, error rate, active users) + admin page | DA-BE | S | T-AUTH-003, T-OBS-001 | ⬜ |
| T-WEB-009 | Unified dashboard: KPI row, three linked views, URL-synced filters | DA-FE | L | T-WEB-007, T-GW-008 | ⬜ |
| T-WEB-010 | History page + trend charts (data-viz rules, table views) | DA-FE | M | T-GW-008 | ⬜ |
| T-WEB-011 | Settings page: preferences and theme | DA-FE | S | T-GW-007 | ⬜ |
| T-WEB-012 | Landing page with live demo entry and architecture overview | DA-FE | M | T-WEB-008 | ⬜ |
| T-REL-001 | R1 release: prod deploy, smoke tests, demo script, release notes | DA-INFRA | M | T-WEB-009, T-WEB-010, T-WEB-011, T-QA-002, T-QA-003, T-SEC-002 | ⬜ |
| T-RUL-003 | Rule backlog: c.signed-length, c.fopen-no-fclose, c.malloc-no-free, c.uninitialized-local, c.int-overflow-alloc, c.toctou-access, py.shadowed-builtin; each with fixtures; new pack version | DA-ML | M | T-MLS-003 | ⬜ |
| T-QA-003 | Accessibility (axe) and Lighthouse CI on landing, dashboard, analyze | DA-QA | M | T-WEB-009, T-WEB-012 | ⬜ |
| T-SEC-002 | R1 security review: ownership tests for every resource, headers/CSP, ZAP baseline on staging | DA-SEC | M | T-GW-006, T-INF-007 | ⬜ |
| T-HUM-010 | Approve R1 release (go/no-go) | HU-OWNER | H1 | T-REL-001 | ⬜ |

*Load:* DA-BE 8 h · DA-FE 18 h · DA-INFRA 4 h · DA-ML 4 h · DA-QA 4 h · DA-SEC 4 h · HU-OWNER 1 h · **owner time (own tasks + reviews) ≈ 6.2 h / 20 h**

### S7 · 2027-02-01 → 2027-02-07

**Goal:** Async jobs, uploads, live progress, GitHub repos

| ID | Task | Agent | Size | Depends on | Status |
|---|---|---|---|---|---|
| T-AI-002 | LLM client: provider adapter, models.yaml, prompt registry, structured outputs, caching, cost accounting | DA-AI | L | T-GW-001, T-HUM-013 | 🟥 |
| T-KB-002 | Atlas indexes kb_vec, kb_text, cu_vec via migrations; code_units collection | DA-AI | S | T-DB-001 | 🟥 |
| T-GW-010 | Uploads: upload token, multipart, ZIP safety checks, allow-listed extensions | DA-BE | L | T-WRK-001, T-GW-003 | ⬜ |
| T-GW-011 | SSE broker, stream tokens, job status polling endpoint | DA-BE | M | T-WRK-001, T-INF-006 | ⬜ |
| T-INT-001 | GitHub connect flow, installation linking, repos/branches endpoints | DA-BE | M | T-HUM-012, T-DB-003 | ⬜ |
| T-WRK-001 | BullMQ queues, worker process, job state model, DLQ handling | DA-BE | M | T-DB-002, T-DB-003, T-INF-009 | ⬜ |
| T-WRK-002 | Upload/repo scan processor: batching, checkpoints, cancel, aggregation | DA-BE | L | T-WRK-001, T-MLS-007 | ⬜ |
| T-WRK-003 | Repo scan source adapter: tree/tarball fetch, ignore globs, file cap, rate-limit handling | DA-BE | M | T-INT-001, T-WRK-002 | ⬜ |
| T-WEB-013 | Upload UI + JobProgress with SSE and polling fallback | DA-FE | M | T-GW-010, T-GW-011 | ⬜ |
| T-WEB-014 | Repos page + repository risk heatmap (treemap) | DA-FE | M | T-WRK-003 | ⬜ |
| T-MLS-007 | /v1/analyze/batch, /v1/segment and async deep-rules engine (Semgrep/Bandit, approved sources) | DA-ML | L | T-MLS-005, T-HUM-004 | ⬜ |
| T-QA-004 | k6 load scenarios L1–L6 (initial) and resilience tests (worker kill, ML stop) | DA-QA | M | T-WRK-002, T-INF-007 | ⬜ |
| T-HUM-011 | Decide OQ-24 (promote AI explanations to R2): answered by D-010 (AI off); OQ-26 moved to T-HUM-013 | HU-OWNER | H1 | — | ✅ |
| T-HUM-012 | Register GitHub App (permissions per INTEGRATIONS §3) and store keys | HU-OWNER | H1 | T-HUM-009 | ⬜ |
| T-HUM-013 | Deferred (D-010). On AI re-enable: Anthropic API key with spend limits, OQ-26 KB licences; embeddings via local voyage-4-nano | HU-OWNER | H1 | T-HUM-011 | 🟥 |

*Load:* DA-AI 10 h · DA-BE 32 h · DA-FE 8 h · DA-ML 8 h · DA-QA 4 h · HU-OWNER 3 h · **owner time (own tasks + reviews) ≈ 10.8 h / 20 h**

### S8 · 2027-02-08 → 2027-02-14

**Goal:** Explainability, feedback, KB + retrieval + AI explain  
**Milestone:** M4: AI explanations grounded by RAG behind flag; feedback and memory live

| ID | Task | Agent | Size | Depends on | Status |
|---|---|---|---|---|---|
| T-AI-001 | Retrieval service: query builder, hybrid search, RRF, rerank, MMR, packing, caches | DA-AI | L | T-KB-001, T-KB-002 | 🟥 |
| T-AI-003 | Eval harness + EV-RAG suite + embedding bake-off (OQ-27) | DA-AI | L | T-AI-001 | 🟥 |
| T-AI-004 | AF-1 Explain workflow: P-EXPLAIN, SSE streaming, grounding checks, deterministic fallback | DA-AI | L | T-AI-001, T-AI-002 | 🟥 |
| T-AI-005 | Guardrails: consent service, secret masking, injection screen, output checks O-1–O-12 | DA-AI | L | T-AI-002 | 🟥 |
| T-KB-001 | KB ingestion pipeline: source registry, licence gate, chunking, headers, dedupe, sanitize, embed, upsert | DA-AI | L | T-RUL-002, T-HUM-013, T-HUM-011 | 🟥 |
| T-GW-012 | Explain endpoint with explanation cache and code availability rules | DA-BE | S | T-MLS-008, T-GW-006 | ⬜ |
| T-GW-013 | Feedback, suppression, weaknesses aggregation job, insights API | DA-BE | M | T-WRK-001, T-GW-006 | ⬜ |
| T-GW-014 | Re-scan diff endpoint + diff view | DA-BE | M | T-GW-006 | ⬜ |
| T-WEB-015 | Explain tab: SHAP chart and token heatmap | DA-FE | M | T-GW-012, T-WEB-006 | ⬜ |
| T-WEB-016 | Feedback bar (optimistic + undo) and Insights page | DA-FE | M | T-GW-013 | ⬜ |
| T-MLS-008 | Explainability: SHAP for tree models; IG in separate ml-explain image | DA-ML | L | T-MLS-005 | ⬜ |

*Load:* DA-AI 40 h · DA-BE 10 h · DA-FE 8 h · DA-ML 8 h · **owner time (own tasks + reviews) ≈ 8.2 h / 20 h**

### S9 · 2027-02-15 → 2027-02-21

**Goal:** PR bot, exports, AI UI and evals, admin; R2 release  
**Milestone:** M5: R2 deployed: uploads, repos, PR bot, exports, AI safety (SM-02)

| ID | Task | Agent | Size | Depends on | Status |
|---|---|---|---|---|---|
| T-AI-006 | AI budgets, kill switch and assist rate limits | DA-AI | M | T-AI-002, T-DB-002 | 🟥 |
| T-AI-007 | EV-EXPLAIN, EV-INJ, EV-POLICY, EV-SECRETS suites + judge calibration | DA-AI | L | T-AI-004, T-AI-005 | 🟥 |
| T-AI-008 | AI observability: spans, metrics, ai_interactions, admin AI view | DA-AI | M | T-AI-004, T-OBS-001 | 🟥 |
| T-GW-015 | Exports: JSON, SARIF 2.1.0 (schema-validated), PDF (PDFKit) + export menu | DA-BE | L | T-GW-006 | ⬜ |
| T-GW-016 | Admin: queues/DLQ retry, users disable/quota, model metrics + pages | DA-BE | M | T-WRK-001, T-GW-009 | ⬜ |
| T-GW-017 | Account deletion purge job + danger-zone UI | DA-BE | M | T-WRK-001, T-AUTH-001 | ⬜ |
| T-INT-002 | Webhook receiver, PR scan job, summary/inline PR comments | DA-BE | L | T-INT-001, T-WRK-002 | ⬜ |
| T-WEB-017 | AI UI: streaming explain panel, consent dialog, AI labels, 👍/👎, fallback labels | DA-FE | M | T-AI-004, T-AI-005 | 🟥 |
| T-WEB-018 | Command palette and keyboard shortcuts | DA-FE | S | T-WEB-009 | ⬜ |
| T-REL-002 | R2 release: deploy, smoke tests, release notes | DA-INFRA | M | T-INT-002, T-GW-015, T-GW-016, T-GW-017, T-WEB-013, T-WEB-014, T-WEB-015, T-WEB-016 | ⬜ |

*Load:* DA-AI 16 h · DA-BE 24 h · DA-FE 6 h · DA-INFRA 4 h · **owner time (own tasks + reviews) ≈ 6.2 h / 20 h**

### S10 · 2027-02-22 → 2027-02-28

**Goal:** Hardening, observability, docs; beta launch  
**Milestone:** M6: Beta launched; release gates met (NFR, SM-16, SM-17)

| ID | Task | Agent | Size | Depends on | Status |
|---|---|---|---|---|---|
| T-DOC-001 | README, architecture overview, API docs, THIRD_PARTY_NOTICES, privacy page | DA-DOC | M | T-REL-002 | ⬜ |
| T-OBS-002 | Production dashboards and alerts (platform; AI panels deferred, D-010) | DA-INFRA | M | T-OBS-001 | ⬜ |
| T-REL-003 | Beta launch: invite 10–20 users, feedback survey, monitoring plan | DA-LEAD | S | T-QA-005, T-SEC-003, T-HUM-014 | ⬜ |
| T-MLD-008 | Model cards and final benchmark report | DA-ML | S | T-HUM-008 | ⬜ |
| T-QA-005 | Full regression: E2E, cross-browser, final load tests vs. NFR targets | DA-QA | L | T-REL-002, T-QA-004 | ⬜ |
| T-SEC-003 | Final security review: ZAP, Trivy, pip-audit, threat-model and AI guardrail review | DA-SEC | M | T-REL-002 | ⬜ |
| T-HUM-014 | Privacy notice / terms review; move Google consent screen to production | HU-OWNER | H2 | T-DOC-001 | ⬜ |
| T-HUM-015 | Recruit beta users; record demo video | HU-OWNER | H4 | T-REL-002 | ⬜ |

*Load:* DA-DOC 4 h · DA-INFRA 4 h · DA-LEAD 2 h · DA-ML 2 h · DA-QA 8 h · DA-SEC 4 h · HU-OWNER 6 h · **owner time (own tasks + reviews) ≈ 9.0 h / 20 h**

### S11 · 2027-03-01 → 2027-03-07

**Goal:** R3: verified fixes, summaries, agent runtime

| ID | Task | Agent | Size | Depends on | Status |
|---|---|---|---|---|---|
| T-AI-010 | Agent runner + tool layer (scoped, strict schemas, caps, acceptance checks) | DA-AI | L | T-AI-002, T-AI-005 | 🟥 |
| T-AI-011 | AF-2 Fix Agent with Sonnet escalation + EV-FIX suite | DA-AI | L | T-AI-009, T-AI-010 | 🟥 |
| T-AI-012 | AF-3 Summary with number checks; PR comment integration | DA-AI | M | T-AI-002, T-INT-002 | 🟥 |
| T-WEB-019 | Fix UI: diff view, verification badge, copy patch | DA-FE | M | T-AI-011, T-WEB-017 | 🟥 |
| T-AI-009 | ML /v1/verify-patch (parse, same unit, target resolved, no new serious, banned constructs, diff size) | DA-ML | L | T-MLS-005 | 🟥 |

*Load:* DA-AI 20 h · DA-FE 4 h · DA-ML 8 h · **owner time (own tasks + reviews) ≈ 4.0 h / 20 h**

### S12 · 2027-03-08 → 2027-03-14

**Goal:** R3: triage, chat, lessons, semantic search; R3 release  
**Milestone:** M7: R3: verified fixes, triage, chat, lessons, semantic search

| ID | Task | Agent | Size | Depends on | Status |
|---|---|---|---|---|---|
| T-AI-013 | AF-4 Triage Agent (assist queue) with deterministic fallback | DA-AI | L | T-AI-010, T-WRK-001 | 🟥 |
| T-AI-014 | AF-5 Ask CodeSentinel: router, chat agent, thread memory + chat UI | DA-AI | L | T-AI-010 | 🟥 |
| T-AI-015 | AF-6 Lessons batch generation + admin review UI | DA-AI | M | T-AI-002, T-KB-001 | 🟥 |
| T-AI-016 | Similar-code search (FR-SRCH) on code_units with voyage-code-4 | DA-AI | M | T-KB-002, T-AI-003 | 🟥 |
| T-REL-004 | R3 release | DA-INFRA | S | T-REL-003 | ⬜ |
| T-HUM-016 | Review and publish lessons | HU-OWNER | H2 | T-AI-015 | 🟥 |

*Load:* DA-AI 24 h · DA-INFRA 2 h · HU-OWNER 2 h · **owner time (own tasks + reviews) ≈ 5.2 h / 20 h**
<!-- /GENERATED:sprints -->

## 6. Sprint Definition of Done

A sprint is done when:

- [ ] The sprint goal is demonstrated end to end (screen recording or live demo).
- [ ] All tasks are `done`, or explicitly carried over with a reason in [PROGRESS](PROGRESS.md).
- [ ] CI is green on `main`; staging deployed (from S5).
- [ ] Milestone exit criteria met if the sprint has a milestone ([IMPLEMENTATION_PLAN §3.1](IMPLEMENTATION_PLAN.md)).
- [ ] [BLOCKERS](BLOCKERS.md) reviewed; [CHANGELOG](CHANGELOG.md) and [DECISIONS](DECISIONS.md) updated.
- [ ] `build_delivery.py` re-run and committed.

## 7. Carry-Over Policy

| Situation | Action |
|---|---|
| Task ≤ 50% done at sprint end | Move to next sprint; re-estimate; note in PROGRESS |
| Task on critical path slips | DA-LEAD re-plans dependents the same day; consider a second agent instance |
| Same task slips twice | Split it ([TASK_BREAKDOWN §1, §4](TASK_BREAKDOWN.md)) or cut scope per [SCOPE §7](../requirements/SCOPE.md) |
| Owner task slips | Highest priority in the next review window; flagged in BLOCKERS |
