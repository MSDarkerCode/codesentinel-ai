# Task Breakdown: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DEL-03 |
| Owner | Manav Sharma |
| Source of truth | Epic mapping in `tools/delivery/tasks_data.py` (generated §2); subtasks below are hand-written |
| Related | [TASKS](TASKS.md) · [TASK_TEMPLATE](TASK_TEMPLATE.md) · [USER_STORIES](../requirements/USER_STORIES.md) |

---

## 1. Hierarchy

```
Objective (OBJ-n)                      → why       (PROJECT_BRIEF)
└─ Epic (EP-nn)                        → what area (this document)
   └─ User story / requirement         → what users get (US-nnn, FR-*, NFR-*)
      └─ Task (T-WS-nnn)               → one PR, one agent, ≤ 16 h (TASKS)
         └─ Subtask (T-WS-nnn.a)       → ≤ 2 h step inside the PR (task card / this doc)
```

| Level | Size | Tracked in | Owner |
|---|---|---|---|
| Epic | 2–20 tasks | `EPICS` in tasks_data.py | DA-LEAD |
| Task | S–XL (2–16 h) | `T` in tasks_data.py | Assigned agent |
| Subtask | ≤ 2 h | Task card checklist | Assigned agent |

**Splitting rules:** split a task when it is larger than XL, spans two agents' paths, mixes a contract change with its consumers, or has more than ~6 acceptance criteria. Split along: contract → implementation → UI; happy path → error paths; core → performance tuning.

---

## 2. Epics → Tasks

<!-- GENERATED:epics -->
| Epic | Name | Tasks | Effort (h) | Done | Sprints |
|---|---|---|---|---|---|
| EP-00 | Planning | 4 | 48 | 4 | S0–S0 |
| EP-01 | Platform foundations | 20 | 72 | 11 | S1–S5 |
| EP-02 | Identity & access | 10 | 24 | 6 | S2–S3 |
| EP-03 | Detection models | 9 | 54 | 5 | S1–S10 |
| EP-04 | Analysis engine | 12 | 64 | 6 | S1–S7 |
| EP-05 | Snippet analysis experience | 13 | 70 | 1 | S2–S6 |
| EP-06 | History, memory & dashboard | 9 | 34 | 0 | S6–S9 |
| EP-07 | Async scanning & GitHub | 9 | 48 | 0 | S7–S9 |
| EP-08 | Explainability & exports | 4 | 22 | 0 | S8–S9 |
| EP-09 | AI assistance | 20 | 126 | 0 | S7–S12 |
| EP-10 | Admin & account | 3 | 10 | 0 | S6–S9 |
| EP-11 | Quality, security & release | 14 | 54 | 1 | S1–S12 |
| EP-12 | Owner decisions & accounts | 16 | 29 | 7 | S1–S12 |

### EP-00: Planning

*Goal:* Requirements, architecture, AI design and delivery plan

| Task | Title | Agent | Sprint | Size |
|---|---|---|---|---|
| T-PLN-001 | Phase 1 requirements documents | DA-DOC | S0 | L |
| T-PLN-002 | Phase 2 architecture documents + ADRs 0001–0026 | DA-DOC | S0 | XL |
| T-PLN-003 | Phase 3 AI/LLM documents + ADRs 0027–0035 | DA-DOC | S0 | XL |
| T-PLN-004 | Phase 4 delivery plan, task inventory and agent workflow | DA-LEAD | S0 | L |

### EP-01: Platform foundations

*Goal:* Monorepo, skeletons, contracts, data access, CI/CD, observability, hosting

| Task | Title | Agent | Sprint | Size |
|---|---|---|---|---|
| T-CON-001 | OpenAPI contracts package: gateway.yaml, ml.yaml, error envelope, TS codegen, contract-test harness | DA-BE | S1 | M |
| T-GW-001 | Gateway skeleton: Express 5, middleware chain, error handler, /healthz, /readyz, config validation | DA-BE | S1 | M |
| T-INF-001 | Monorepo scaffold: pnpm workspaces, Turborepo, shared tsconfig/eslint/prettier, folder layout | DA-INFRA | S1 | M |
| T-INF-002 | Python toolchain for apps/ml and ml-research: uv, ruff, mypy, pytest | DA-INFRA | S1 | S |
| T-INF-003 | Docker Compose local stack (web, gateway, worker, ml, mongo, redis, otel collector) | DA-INFRA | S1 | M |
| T-INF-004 | CI pipeline: lint, typecheck, test per app with Turborepo affected graph | DA-INFRA | S1 | M |
| T-INF-005 | Hosting spike: deploy ML hello-container with a dummy 150 MB model to 2 candidate hosts; measure RAM, cold start, sleep | DA-INFRA | S1 | M |
| T-MLS-001 | ML service skeleton: FastAPI lifespan, health/ready, error envelope, service-JWT verification, structlog | DA-ML | S1 | M |
| T-WEB-001 | Web skeleton: Next.js 16 App Router, Tailwind 4, shadcn init, ui-tokens package, theme provider | DA-FE | S1 | M |
| T-DB-001 | MongoDB connection, migration runner, per-service DB users doc, base models (preferences, user_limits) | DA-BE | S2 | M |
| T-DB-002 | Redis clients (cmd/pub/sub), key builders with cs: prefix, TTL policy helper | DA-BE | S2 | S |
| T-INF-006 | SSE spike: 5-minute stream through Vercel and the chosen host; buffering/timeouts | DA-INFRA | S2 | S |
| T-INF-009 | Worker hosting on Render free: options and a Proposed ADR (no background workers on free instances) | DA-INFRA | S2 | S |
| T-DB-003 | Scans, issues, feedback, suppressions, scan_sources models + index migrations | DA-BE | S3 | M |
| T-INF-010 | Free-hours and sleep policy on Render free: chained wake-up, allowed uptime probes, health-check behaviour | DA-INFRA | S3 | S |
| T-INF-011 | Turbo cache inputs: web#typecheck and web#test:int also depend on the apps/gateway files the Web tests import (cache gap found in T-GW-002) | DA-INFRA | S3 | S |
| T-OBS-001 | Observability baseline: OTel in all services, pino/structlog with trace IDs, redaction tests | DA-INFRA | S3 | M |
| T-QA-001 | Test infrastructure: Vitest, Supertest, Testcontainers, pytest fixtures, Playwright with seeded session | DA-QA | S3 | M |
| T-INF-007 | Staging/prod deployment pipeline: images, registry, host deploy, Vercel, migrations, smoke tests | DA-INFRA | S5 | L |
| T-INF-008 | ML memory gate: re-run the hosting spike with the real ML libraries, no CodeBERT, in the Render-like profiles | DA-INFRA | S5 | M |

### EP-02: Identity & access

*Goal:* Google sign-in, sessions, Gateway JWTs, roles, bans

| Task | Title | Agent | Sprint | Size |
|---|---|---|---|---|
| T-AUTH-001 | Better Auth in Web: Google provider, MongoDB adapter, Redis secondary storage, session config | DA-BE | S2 | M |
| T-AUTH-002 | JWT plugin + JWKS; Gateway jose verification middleware; Redis denylist | DA-BE | S2 | M |
| T-AUTH-003 | Roles and bans: admin plugin, requireAdmin, disabled-user handling | DA-BE | S2 | S |
| T-AUTH-004 | Route protection (proxy.ts), login page, return-to, sign-out UI | DA-FE | S2 | S |
| T-AUTH-006 | admin:grant script (`pnpm --filter web admin:grant --email ...`) so the owner can grant the first admin without editing MongoDB by hand | DA-BE | S2 | S |
| T-DB-004 | Web migration for identity indexes: TTL on session.expiresAt and verification.expiresAt, unique {providerId, accountId} on account | DA-BE | S2 | S |
| T-DOC-003 | Auth doc refresh: AUTHENTICATION §3.1 as-built, AUTHENTICATION_FLOW §2 state cookie and §3.1 no JWT_ALG, web env file lib/auth-env.ts, Web needs Mongo and Redis, REDIS_DESIGN §4.4 source is user_limits.disabled, ENVIRONMENT_CONFIGURATION FLAGS row (SYSTEM_DESIGN §10 defaults everywhere, override locally with FLAGS), DATABASE_USERS cs_gateway user find also serves GET /me profile reads, AUTH-32 and AUTHORIZATION_RULES §3 (BFF answers 401 UNAUTHENTICATED for a known user route without a session, 403 FORBIDDEN for unknown paths and wrong roles), FRONTEND_API_INTEGRATION §2 (types come from packages/contracts, not lib/gateway/types.gen.ts), TECH_STACK §5 line 104 (py-tree-sitter + four pinned grammar wheels, not tree-sitter-language-pack); CONFIDENCE_SCORING: rule confidence wording says 'estimated (prior)' until measured values exist | DA-DOC | S2 | S |
| T-GW-002 | /me and /config endpoints; lazy preferences creation | DA-BE | S2 | S |
| T-AUTH-005 | dev:token script and local JWKS for Gateway-only development | DA-BE | S3 | S |
| T-AUTH-007 | Periodic denylist reconcile from user_limits.disabled (covers a runtime Redis flush) | DA-BE | S3 | S |

### EP-03: Detection models

*Goal:* Datasets, features, training, calibration, ONNX, benchmarks, model cards

| Task | Title | Agent | Sprint | Size |
|---|---|---|---|---|
| T-MLD-001 | Dataset acquisition scripts for Devign (CodeXGLUE) and Big-Vul; licence notes; checksums | DA-ML | S1 | M |
| T-MLD-002 | Dedup + split pipeline: normalization hash, MinHash near-dups, official Devign split, Big-Vul train-only | DA-ML | S2 | L |
| T-MLD-003 | Feature extractor v1 (FEATURE_SPEC) shared by training and service | DA-ML | S3 | L |
| T-MLD-004 | Train XGBoost and Gradient Boosting with Optuna; MLflow tracking | DA-ML | S3 | L |
| T-MLD-005 | CodeBERT fine-tuning script: resumable checkpoints, windowing, class weights, notebook wrapper | DA-ML | S3 | L |
| T-MLD-006 | Calibration, ensemble weights/thresholds and benchmark report (Devign test split) | DA-ML | S4 | L |
| T-MLD-007 | ONNX export + dynamic INT8 quantization; F1 and latency comparison | DA-ML | S4 | M |
| T-MLD-009 | DS-3/DS-4 known-bad / known-good suites (synthetic, own code, committed under ml-research/project/): ≥ 60 known-bad and ≥ 60 known-good units per DATASET_SPECIFICATION §3; measure rule hits per rule on known-good (≤ 1) and replace the 0.60 priors with measured values in a new pack version | DA-ML | S4 | M |
| T-MLD-008 | Model cards and final benchmark report | DA-ML | S10 | S |

### EP-04: Analysis engine

*Goal:* Parsing, rules, rule docs, inference runners, analyze and batch APIs, performance

| Task | Title | Agent | Sprint | Size |
|---|---|---|---|---|
| T-RUL-001 | Licence review of Semgrep rule sets and Bandit; recommend rule sources | DA-SEC | S1 | S |
| T-MLS-002 | Language detection, tree-sitter parsing and unit segmentation (functions/methods/module) | DA-ML | S2 | L |
| T-MLS-003 | Fast rules engine (tree-sitter queries) + top-20 rules per language with CWE/severity/remediation | DA-ML | S3 | L |
| T-MLS-009 | Detector: C code that uses C++ keywords as identifiers (new, class) is read as C++; add a keyword-as-identifier check on the C tree; held-out set must not drop | DA-ML | S3 | S |
| T-MLS-010 | segment.py: emit a unit for macro-wrapped C function headers (parenthesized_declarator, FUNC(name)(args)); re-run S-A and report the new UNSEGMENTED count; segmentation golden set and detection held-out set must not regress | DA-ML | S3 | S |
| T-MLS-011 | features: units from T-MLS-010 header pairs get n_params from the header's argument list and n_early_returns judged against their block; owner-approved v1 correction before any model is trained (record it in FEATURE_ENGINEERING §3.2); update golden digests with the reason in the commit | DA-ML | S3 | S |
| T-RUL-002 | Rule docs (overview, why, safe patterns, false positives) for every fast rule | DA-DOC | S3 | L |
| T-MLS-004 | Model registry/manifest loader + inference runners (ORT, XGBoost, sklearn) + calibrators | DA-ML | S4 | L |
| T-MLS-005 | /v1/analyze: full pipeline, ensemble, risk score (ADR-0016), fingerprints (ADR-0015), findings; quality pack (quality.high-complexity, deep-nesting, long-function, many-params) using UnitResult.metrics | DA-ML | S4 | L |
| T-MLS-006 | ML performance: window batching, warm-up, readiness, memory budget validation | DA-ML | S5 | M |
| T-RUL-003 | Rule backlog: c.signed-length, c.fopen-no-fclose, c.malloc-no-free, c.uninitialized-local, c.int-overflow-alloc, c.toctou-access, py.shadowed-builtin; each with fixtures; new pack version | DA-ML | S6 | M |
| T-MLS-007 | /v1/analyze/batch, /v1/segment and async deep-rules engine (Semgrep/Bandit, approved sources) | DA-ML | S7 | L |

### EP-05: Snippet analysis experience

*Goal:* Gateway orchestration, limits, results and model views, guest mode

| Task | Title | Agent | Sprint | Size |
|---|---|---|---|---|
| T-WEB-002 | App shell: sidebar, top bar (theme toggle, SignOutButton), responsive layout, error/not-found boundaries, L2 route guards | DA-FE | S2 | M |
| T-WEB-003 | Design-system components: SeverityBadge, RiskScore, ModelChip, AgreementBadge, KpiTile, EmptyState, Skeletons | DA-FE | S2 | L |
| T-WEB-004 | BFF proxy route with allow-list + typed Gateway client (openapi-typescript) | DA-FE | S2 | M |
| T-GW-003 | Rate limiting (sliding window Lua), daily quotas, idempotency middleware | DA-BE | S3 | M |
| T-GW-018 | Maintenance-mode middleware: writes return 503 DEPENDENCY_UNAVAILABLE while the maintenance flag is on | DA-BE | S3 | S |
| T-WEB-005 | Analyze page: Monaco (dynamic), language selector, example snippets, keyboard analyze | DA-FE | S3 | L |
| T-GW-004 | ML client: undici pool, service JWT, retries, circuit breaker, in-process fallback rules | DA-BE | S4 | M |
| T-GW-005 | Analysis orchestrator: normalize, hash, cache, personalize, persist; POST /analyze (sync + guest) | DA-BE | S4 | L |
| T-GW-006 | Scans list/detail/issues, reevaluate policy, delete scan endpoints | DA-BE | S5 | M |
| T-WEB-006 | Results panel: virtualized issue list, grouping/filters, Monaco markers + hover, issue detail drawer | DA-FE | S5 | L |
| T-WEB-007 | Models tab: model cards, agreement matrix, ensemble breakdown, policy switch | DA-FE | S5 | L |
| T-WEB-008 | Guest mode: demo page, guest limits UX, sign-in prompts | DA-FE | S5 | M |
| T-WEB-012 | Landing page with live demo entry and architecture overview | DA-FE | S6 | M |

### EP-06: History, memory & dashboard

*Goal:* Preferences, trends, unified dashboard, feedback, insights, diffs

| Task | Title | Agent | Sprint | Size |
|---|---|---|---|---|
| T-GW-007 | Preferences API with Redis write-through snapshot | DA-BE | S6 | S |
| T-GW-008 | Trends, dashboard summary aggregations, recent-scans cache | DA-BE | S6 | M |
| T-WEB-009 | Unified dashboard: KPI row, three linked views, URL-synced filters | DA-FE | S6 | L |
| T-WEB-010 | History page + trend charts (data-viz rules, table views) | DA-FE | S6 | M |
| T-WEB-011 | Settings page: preferences and theme | DA-FE | S6 | S |
| T-GW-013 | Feedback, suppression, weaknesses aggregation job, insights API | DA-BE | S8 | M |
| T-GW-014 | Re-scan diff endpoint + diff view | DA-BE | S8 | M |
| T-WEB-016 | Feedback bar (optimistic + undo) and Insights page | DA-FE | S8 | M |
| T-WEB-018 | Command palette and keyboard shortcuts | DA-FE | S9 | S |

### EP-07: Async scanning & GitHub

*Goal:* Queues, uploads, live progress, repo scans, heatmap, PR bot

| Task | Title | Agent | Sprint | Size |
|---|---|---|---|---|
| T-GW-010 | Uploads: upload token, multipart, ZIP safety checks, allow-listed extensions | DA-BE | S7 | L |
| T-GW-011 | SSE broker, stream tokens, job status polling endpoint | DA-BE | S7 | M |
| T-INT-001 | GitHub connect flow, installation linking, repos/branches endpoints | DA-BE | S7 | M |
| T-WEB-013 | Upload UI + JobProgress with SSE and polling fallback | DA-FE | S7 | M |
| T-WEB-014 | Repos page + repository risk heatmap (treemap) | DA-FE | S7 | M |
| T-WRK-001 | BullMQ queues, worker process, job state model, DLQ handling | DA-BE | S7 | M |
| T-WRK-002 | Upload/repo scan processor: batching, checkpoints, cancel, aggregation | DA-BE | S7 | L |
| T-WRK-003 | Repo scan source adapter: tree/tarball fetch, ignore globs, file cap, rate-limit handling | DA-BE | S7 | M |
| T-INT-002 | Webhook receiver, PR scan job, summary/inline PR comments | DA-BE | S9 | L |

### EP-08: Explainability & exports

*Goal:* SHAP and IG explanations, exports

| Task | Title | Agent | Sprint | Size |
|---|---|---|---|---|
| T-GW-012 | Explain endpoint with explanation cache and code availability rules | DA-BE | S8 | S |
| T-MLS-008 | Explainability: SHAP for tree models; IG in separate ml-explain image | DA-ML | S8 | L |
| T-WEB-015 | Explain tab: SHAP chart and token heatmap | DA-FE | S8 | M |
| T-GW-015 | Exports: JSON, SARIF 2.1.0 (schema-validated), PDF (PDFKit) + export menu | DA-BE | S9 | L |

### EP-09: AI assistance

*Goal:* KB, retrieval, LLM client, explain, guardrails, budgets, evals, agents, R3 AI features

| Task | Title | Agent | Sprint | Size |
|---|---|---|---|---|
| T-AI-002 | LLM client: provider adapter, models.yaml, prompt registry, structured outputs, caching, cost accounting | DA-AI | S7 | L |
| T-KB-002 | Atlas indexes kb_vec, kb_text, cu_vec via migrations; code_units collection | DA-AI | S7 | S |
| T-AI-001 | Retrieval service: query builder, hybrid search, RRF, rerank, MMR, packing, caches | DA-AI | S8 | L |
| T-AI-003 | Eval harness + EV-RAG suite + embedding bake-off (OQ-27) | DA-AI | S8 | L |
| T-AI-004 | AF-1 Explain workflow: P-EXPLAIN, SSE streaming, grounding checks, deterministic fallback | DA-AI | S8 | L |
| T-AI-005 | Guardrails: consent service, secret masking, injection screen, output checks O-1–O-12 | DA-AI | S8 | L |
| T-KB-001 | KB ingestion pipeline: source registry, licence gate, chunking, headers, dedupe, sanitize, embed, upsert | DA-AI | S8 | L |
| T-AI-006 | AI budgets, kill switch and assist rate limits | DA-AI | S9 | M |
| T-AI-007 | EV-EXPLAIN, EV-INJ, EV-POLICY, EV-SECRETS suites + judge calibration | DA-AI | S9 | L |
| T-AI-008 | AI observability: spans, metrics, ai_interactions, admin AI view | DA-AI | S9 | M |
| T-WEB-017 | AI UI: streaming explain panel, consent dialog, AI labels, 👍/👎, fallback labels | DA-FE | S9 | M |
| T-AI-009 | ML /v1/verify-patch (parse, same unit, target resolved, no new serious, banned constructs, diff size) | DA-ML | S11 | L |
| T-AI-010 | Agent runner + tool layer (scoped, strict schemas, caps, acceptance checks) | DA-AI | S11 | L |
| T-AI-011 | AF-2 Fix Agent with Sonnet escalation + EV-FIX suite | DA-AI | S11 | L |
| T-AI-012 | AF-3 Summary with number checks; PR comment integration | DA-AI | S11 | M |
| T-WEB-019 | Fix UI: diff view, verification badge, copy patch | DA-FE | S11 | M |
| T-AI-013 | AF-4 Triage Agent (assist queue) with deterministic fallback | DA-AI | S12 | L |
| T-AI-014 | AF-5 Ask CodeSentinel: router, chat agent, thread memory + chat UI | DA-AI | S12 | L |
| T-AI-015 | AF-6 Lessons batch generation + admin review UI | DA-AI | S12 | M |
| T-AI-016 | Similar-code search (FR-SRCH) on code_units with voyage-code-4 | DA-AI | S12 | M |

### EP-10: Admin & account

*Goal:* Admin console, account deletion

| Task | Title | Agent | Sprint | Size |
|---|---|---|---|---|
| T-GW-009 | Admin overview endpoint (health, RPM, error rate, active users) + admin page | DA-BE | S6 | S |
| T-GW-016 | Admin: queues/DLQ retry, users disable/quota, model metrics + pages | DA-BE | S9 | M |
| T-GW-017 | Account deletion purge job + danger-zone UI | DA-BE | S9 | M |

### EP-11: Quality, security & release

*Goal:* Tests, security reviews, observability, docs, releases, beta

| Task | Title | Agent | Sprint | Size |
|---|---|---|---|---|
| T-SEC-001 | Security baseline in CI: Gitleaks, pnpm audit, pip-audit, repo SECURITY.md | DA-SEC | S1 | S |
| T-DOC-002 | Align specs with ADR-0021 and D-012: public JWT-protected hosted ML, lite profile, two memory figures | DA-DOC | S2 | M |
| T-QA-002 | Contract tests gateway↔ML; E2E snippet flow (US-004–006, 011–014) | DA-QA | S5 | M |
| T-QA-003 | Accessibility (axe) and Lighthouse CI on landing, dashboard, analyze | DA-QA | S6 | M |
| T-REL-001 | R1 release: prod deploy, smoke tests, demo script, release notes | DA-INFRA | S6 | M |
| T-SEC-002 | R1 security review: ownership tests for every resource, headers/CSP, ZAP baseline on staging | DA-SEC | S6 | M |
| T-QA-004 | k6 load scenarios L1–L6 (initial) and resilience tests (worker kill, ML stop) | DA-QA | S7 | M |
| T-REL-002 | R2 release: deploy, smoke tests, release notes | DA-INFRA | S9 | M |
| T-DOC-001 | README, architecture overview, API docs, THIRD_PARTY_NOTICES, privacy page | DA-DOC | S10 | M |
| T-OBS-002 | Production dashboards and alerts (platform; AI panels deferred, D-010) | DA-INFRA | S10 | M |
| T-QA-005 | Full regression: E2E, cross-browser, final load tests vs. NFR targets | DA-QA | S10 | L |
| T-REL-003 | Beta launch: invite 10–20 users, feedback survey, monitoring plan | DA-LEAD | S10 | S |
| T-SEC-003 | Final security review: ZAP, Trivy, pip-audit, threat-model and AI guardrail review | DA-SEC | S10 | M |
| T-REL-004 | R3 release | DA-INFRA | S12 | S |

### EP-12: Owner decisions & accounts

*Goal:* Human-only steps: accounts, secrets, approvals, GPU runs, beta, reviews

| Task | Title | Agent | Sprint | Size |
|---|---|---|---|---|
| T-HUM-001 | Create accounts: GitHub repo, MongoDB Atlas, Redis provider, Vercel; invite agents' bot identity | HU-OWNER | S1 | H2 |
| T-HUM-002 | Decide monthly budget ceiling (OQ-01) and AI spend cap | HU-OWNER | S1 | H1 |
| T-HUM-003 | Choose container host from spike; accept or amend ADR-0021 | HU-OWNER | S1 | H1 |
| T-HUM-004 | Approve dataset and rule-source licences (A-12, C-BUS-04) | HU-OWNER | S1 | H1 |
| T-HUM-005 | Create Google OAuth clients (dev/staging/prod) and consent screen (testing mode) | HU-OWNER | S2 | H1 |
| T-HUM-006 | Confirm Better Auth spike (plugin options on pinned version); accept ADR-0006 | HU-OWNER | S2 | H1 |
| T-HUM-007 | Run CodeBERT training sessions on free GPU notebooks; upload checkpoints | HU-OWNER | S3 | H6 |
| T-HUM-008 | Review benchmark report; accept ensemble method (ADR-0010) and datasets (ADR-0011) | HU-OWNER | S4 | H2 |
| T-HUM-009 | Provision staging/prod secrets: Atlas per-service users, Redis, host, Vercel env | HU-OWNER | S5 | H2 |
| T-HUM-010 | Approve R1 release (go/no-go) | HU-OWNER | S6 | H1 |
| T-HUM-011 | Decide OQ-24 (promote AI explanations to R2): answered by D-010 (AI off); OQ-26 moved to T-HUM-013 | HU-OWNER | S7 | H1 |
| T-HUM-012 | Register GitHub App (permissions per INTEGRATIONS §3) and store keys | HU-OWNER | S7 | H1 |
| T-HUM-013 | Deferred (D-010). On AI re-enable: Anthropic API key with spend limits, OQ-26 KB licences; embeddings via local voyage-4-nano | HU-OWNER | S7 | H1 |
| T-HUM-014 | Privacy notice / terms review; move Google consent screen to production | HU-OWNER | S10 | H2 |
| T-HUM-015 | Recruit beta users; record demo video | HU-OWNER | S10 | H4 |
| T-HUM-016 | Review and publish lessons | HU-OWNER | S12 | H2 |
<!-- /GENERATED:epics -->

---

## 3. Epic ↔ Requirement Coverage

| Epic | Main requirements | User stories |
|---|---|---|
| EP-01 Platform foundations | FR-SYS-01–07, NFR-PORT-*, NFR-OBS-01–02, NFR-MNT-* | US-044 |
| EP-02 Identity & access | FR-AUTH-01–05, FR-AUTH-07 | US-001, US-002, US-040 |
| EP-03 Detection models | FR-ML-04–08, NFR-ML-*, SM-06–10 | US-019, US-020 |
| EP-04 Analysis engine | FR-ML-01–03, FR-ML-09–11, FR-ANL-08 | US-004–006, US-015 |
| EP-05 Snippet experience | FR-ANL-01–05, -11, -12, FR-RES-*, FR-MOD-01–04, FR-GST-* | US-004–006, US-011–015, US-019–021, US-041, US-042 |
| EP-06 History & dashboard | FR-HIST-*, FR-DASH-01–04, FR-PREF-*, FR-MEM-01–04 | US-023–029, US-036 |
| EP-07 Async & GitHub | FR-ANL-06–10, -13, FR-INT-*, FR-DASH-05 | US-007–010, US-030, US-031 |
| EP-08 Explainability & exports | FR-RES-05–06, FR-EXP-* | US-016, US-017, US-032–034 |
| EP-09 AI assistance | FR-AI-01–12, FR-SRCH-*, FR-ML-12, NFR-AI-* | US-035, US-043 |
| EP-10 Admin & account | FR-ADM-*, FR-AUTH-06 | US-003, US-038–040 |
| EP-11 Quality & release | NFR-SEC-*, NFR-A11Y-*, NFR-PERF-*, SM-01, SM-02, SM-16, SM-17 | — |
| EP-12 Owner decisions | OQ-01, OQ-09, OQ-17, OQ-24, OQ-26, A-05, A-06 | — |

---

## 4. Subtask Breakdowns (complex and critical-path tasks)

Each subtask is ≤ 2 h and ends with a verifiable check. Agents copy the relevant list into the task card.

### T-AUTH-002: JWT plugin + JWKS; Gateway verification; denylist (M)

| # | Subtask | Done when |
|---|---|---|
| a | Enable Better Auth JWT plugin (issuer, audience, 5-min expiry, `role` claim) | `/api/auth/jwks` serves a key; token decodes with expected claims |
| b | Server-side helper `mintGatewayToken(session)` with per-request memoization | Unit test: one mint per request |
| c | Gateway `authenticate` middleware with `createRemoteJWKSet` (cache 10 min, cooldown 30 s) | Valid token → `req.ctx.user` |
| d | Negative tests: bad signature, wrong `aud`/`iss`, expired, unknown `kid` refetch | 5 tests pass; refetch throttled |
| e | Redis denylist check + `ACCOUNT_DISABLED` error | Disabled user → 403 in one request |
| f | Docs: update AUTHENTICATION §4 if option names differ; handoff for T-WEB-004 | PR includes doc diff or "no change" |

### T-MLD-002: Dedup + split pipeline (L)

| # | Subtask | Done when |
|---|---|---|
| a | Load Devign with official split ids; load Big-Vul; unify schema (code, label, cwe, project, source) | Parquet files with row counts logged |
| b | Token normalization (tree-sitter tokens, identifiers/literals abstracted) shared with ADR-0015 code | Unit tests on 10 hand cases |
| c | Exact-duplicate removal by normalized hash across all sources | Report: duplicates removed per source |
| d | MinHash (5-gram, Jaccard ≥ 0.9) near-duplicate removal against Devign valid/test | No near-dups of test in train (assertion) |
| e | Big-Vul → train only; class balance report; class weights computed | `prepare_report.md` |
| f | Reproducibility: seed, versions, checksums recorded; MLflow dataset artefact | Re-run produces identical hashes |

### T-MLD-005: CodeBERT fine-tuning script (L)

| # | Subtask | Done when |
|---|---|---|
| a | Tokenization with 512 windows (stride 256) and window→function mapping | Unit test on long function |
| b | Training loop (Transformers Trainer or custom) with class weights, AdamW, warm-up, mixed precision | 50-step smoke run on CPU subset |
| c | Checkpoint every N steps to persistent storage; resume from latest | Kill/resume test |
| d | Validation F1 per epoch; early stopping; MLflow logging | Metrics visible in MLflow |
| e | Notebook wrapper for Colab/Kaggle with environment check and resume cell | Owner can run in one click (handoff to T-HUM-007) |
| f | Export best checkpoint + tokenizer for T-MLD-007 | Files + hashes in model store |

### T-MLS-005: `/v1/analyze` full pipeline (L)

| # | Subtask | Done when |
|---|---|---|
| a | Wire detect → parse → segment → fast rules → features | Units and rule findings for fixtures |
| b | Batch CodeBERT windows into one ORT call; max-over-windows per unit | Matches reference probabilities ±1e-4 |
| c | Tree models + calibrators + ensemble (manifest weights/thresholds) | Ensemble outputs on golden set |
| d | Risk score (ADR-0016) and fingerprints (ADR-0015) | Unit tests incl. rename/move stability |
| e | Findings builder + dedupe by range/category; response schema | Contract test vs. ml.yaml |
| f | Error mapping (`PARSE_ERROR`, `UNSUPPORTED_LANGUAGE`, size limits) | Tests per error |
| g | Timing breakdown + spans | `timings_ms` populated; trace shows stages |

### T-GW-005: Analysis orchestrator + `POST /analyze` (L)

| # | Subtask | Done when |
|---|---|---|
| a | `normalizeCode` + hash + cache key builder (SYSTEM_DESIGN §4.4) | Whitespace-only edits hit cache (test) |
| b | Cache get/set (gzip) with model-set version from `/v1/models` (60 s cache) | Version change misses cache |
| c | ML call through client; degraded fallback path | ML stopped → `degraded: true` |
| d | `personalize()` pure function (policy, min severity, suppression) | Property tests |
| e | Persist issues then scan (`completed`), transient code (24 h), opt-in sources | Crash-between-writes leaves no visible scan |
| f | Guest path: no persistence, guest limiter | E2E guest test |
| g | Route + validation + idempotency + error codes | Supertest suite green |

### T-WEB-006: Results panel (L)

| # | Subtask | Done when |
|---|---|---|
| a | Issue list with TanStack Virtual; sort by severity | 1,000 fixtures scroll at ≥ 50 fps (profile) |
| b | Group by file/severity/category/source; filters in URL | URL restores state |
| c | Monaco markers + gutter icons + hover provider | Hover shows message/confidence |
| d | Issue detail drawer (what/why/fix, CWE link, model scores) | Keyboard open/close; `Esc` closes |
| e | Raw JSON tab with copy | Copy works |
| f | Empty/loading/error states; a11y pass | axe: 0 serious issues |

### T-WRK-002: Upload/repo scan processor (L)

| # | Subtask | Done when |
|---|---|---|
| a | Job payload schema + job state hash + progress publisher | Events visible on Redis channel |
| b | File listing + filtering + batch planner (≤ 32 units / 512 KB) | Planner unit tests |
| c | Batch loop with checkpoint in job data; resume skips done batches | Kill worker → resumes without duplicates |
| d | Bulk upsert issues (unique index) + per-file summaries | Re-run batch = no new rows |
| e | Cancellation flag check between batches | Cancel ≤ 5 s (test) |
| f | Aggregation (file/scan risk, counts) + completion event + weakness job enqueue | Scan summary correct on fixture repo |

### T-GW-010: Uploads with ZIP safety (L)

| # | Subtask | Done when |
|---|---|---|
| a | Upload token issue/verify (single-use, 5 min) | Reuse → 401 |
| b | Multipart handling (memory, count/size limits) | Over-limit → 413 with code |
| c | Streaming ZIP reader (yauzl) with traversal/symlink/nested/ratio checks | Malicious fixture suite rejected |
| d | Allow-list extensions; UTF-8 decode; skipped-file report | Skipped list returned |
| e | Store upload (Redis ≤ 1 h) + enqueue job + 202 response | Job appears in queue |

### T-AI-001: Retrieval service (L)

| # | Subtask | Done when |
|---|---|---|
| a | Query builder from finding (dense text + lexical terms + filters) | Snapshot tests per language |
| b | Parallel `$vectorSearch` + `$search` with timeouts and branch fallback | One branch down → still returns |
| c | RRF fusion + mandatory rule-doc include | Unit tests |
| d | Rerank client (timeout 1 s, fallback to RRF) | Fault-injection test |
| e | Threshold + MMR + kind mix + packing to token budget | Budget never exceeded |
| f | Query-embedding and retrieval-result caches | Cache hit on repeat |

### T-AI-004: AF-1 Explain workflow (L)

| # | Subtask | Done when |
|---|---|---|
| a | Prompt rendering for P-EXPLAIN@1.0.0 with section budgets and cache breakpoints | Rendered prompt snapshot; cache prefix byte-stable |
| b | SSE streaming route `/assist/explain` | Tokens stream in UI stub |
| c | Post-checks: schema, lines, citations, identifiers, CWE, detector authority | Each check has a failing fixture |
| d | Repair-once flow (P-REPAIR) | Second failure → fallback |
| e | Deterministic explanation builder (FR-AI-11) | Works with LLM disabled |
| f | Response cache + ai_interactions logging (metadata only) | Capture test: no content logged |

### T-AI-005: Guardrails (L)

| # | Subtask | Done when |
|---|---|---|
| a | Consent model + API (`PUT /assist/consent`) + enforcement helper | Code-bearing call without consent → fallback |
| b | Secret detectors + consistent masking | EV-SECRETS fixtures 100% masked |
| c | Injection heuristics + P-GUARD-INJECTION classifier (skip when no comments/strings) | Fixtures flagged; skip rule works |
| d | Output checks O-1–O-12 as composable validators | Unit tests per check |
| e | Guardrail events → metrics/traces | Counters increment |

### T-AI-011: Fix Agent (L)

| # | Subtask | Done when |
|---|---|---|
| a | Agent spec (system, tools, limits) on top of T-AI-010 runner | Dry run with FakeProvider |
| b | `get_fix_examples` ranking by current unit | Returns 3 examples |
| c | Verification loop + attempt counting + progress events | 3-attempt cap enforced |
| d | Sonnet escalation (once/finding/day) | Escalation flag in interaction log |
| e | Acceptance: verification_id ↔ hash; guardrails | Forged id rejected |
| f | EV-FIX run + report | Verified rate measured |
