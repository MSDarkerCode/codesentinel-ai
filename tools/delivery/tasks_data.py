"""Single source of truth for CodeSentinel AI delivery tasks.

Edit THIS file, then run `python3 tools/delivery/build_delivery.py` to regenerate
TASKS.md, TASK_DEPENDENCIES.md, SPRINT_PLAN.md, AGENT_ASSIGNMENTS.md, PROGRESS.md
and tasks.json. Generated sections are between <!-- GENERATED:... --> markers.

Size → agent hours: S=2, M=4, L=8, XL=16. Human tasks use explicit hours ("H<n>").
Status: todo | in_progress | review | blocked | done
"""

SPRINTS = {
    "S0":  ("2026-12-14", "2026-12-20", "Planning: requirements, architecture, AI design, delivery plan", None),
    "S1":  ("2026-12-21", "2026-12-27", "Foundations: monorepo, skeletons, CI, spikes", "M0"),
    "S2":  ("2026-12-28", "2027-01-03", "Auth, app shell, parsing; data pipeline starts", None),
    "S3":  ("2027-01-04", "2027-01-10", "Training, fast rules, editor, platform middleware", None),
    "S4":  ("2027-01-11", "2027-01-17", "Benchmarks, ONNX, ML analyze, gateway orchestration", "M1"),
    "S5":  ("2027-01-18", "2027-01-24", "End-to-end snippet analysis with results and models views", "M2"),
    "S6":  ("2027-01-25", "2027-01-31", "History, memory, dashboard; R1 release", "M3"),
    "S7":  ("2027-02-01", "2027-02-07", "Async jobs, uploads, live progress, GitHub repos", None),
    "S8":  ("2027-02-08", "2027-02-14", "Explainability, feedback, KB + retrieval + AI explain", "M4"),
    "S9":  ("2027-02-15", "2027-02-21", "PR bot, exports, AI UI and evals, admin; R2 release", "M5"),
    "S10": ("2027-02-22", "2027-02-28", "Hardening, observability, docs; beta launch", "M6"),
    "S11": ("2027-03-01", "2027-03-07", "R3: verified fixes, summaries, agent runtime", None),
    "S12": ("2027-03-08", "2027-03-14", "R3: triage, chat, lessons, semantic search; R3 release", "M7"),
}

MILESTONES = {
    "M0": "Walking skeleton: all services start with one command; CI green",
    "M1": "Models benchmarked; ML /v1/analyze returns real predictions",
    "M2": "Snippet analysis end to end in staging (paste → results → model outputs)",
    "M3": "R1 (MVP) live: history, dashboard, guest mode (SM-01)",
    "M4": "AI explanations grounded by RAG behind flag; feedback and memory live",
    "M5": "R2 deployed: uploads, repos, PR bot, exports, AI safety (SM-02)",
    "M6": "Beta launched; release gates met (NFR, SM-16, SM-17)",
    "M7": "R3: verified fixes, triage, chat, lessons, semantic search",
}

AGENTS = {
    "DA-LEAD":  "Lead / integrator agent",
    "DA-INFRA": "DevOps & platform agent",
    "DA-FE":    "Frontend agent (Next.js)",
    "DA-BE":    "Backend agent (Express gateway, worker, data)",
    "DA-ML":    "ML engineer agent (training, FastAPI ML service)",
    "DA-AI":    "AI/LLM agent (assist layer, RAG, prompts, evals)",
    "DA-QA":    "QA & test automation agent",
    "DA-SEC":   "Security review agent",
    "DA-DOC":   "Documentation agent",
    "HU-OWNER": "Manav Sharma (human owner)",
}

WORKSTREAMS = {
    "PLN": "Planning & documentation",
    "INF": "Infrastructure, CI/CD, hosting",
    "CON": "API contracts & shared packages",
    "DB":  "Data layer (MongoDB, Redis)",
    "AUTH": "Authentication & authorization",
    "GW":  "Gateway API",
    "WRK": "Worker & async jobs",
    "INT": "GitHub integration",
    "WEB": "Web frontend",
    "MLD": "ML data, training & benchmarks",
    "MLS": "ML service",
    "RUL": "Static rules & rule docs",
    "KB":  "Knowledge base (RAG data)",
    "AI":  "AI assistance layer",
    "OBS": "Observability",
    "QA":  "Quality & testing",
    "SEC": "Security",
    "DOC": "Documentation & release content",
    "REL": "Releases",
    "HUM": "Human-owned tasks",
}

# (id, title, ws, agent, sprint, size, deps, refs, deliverable, acceptance, status)
T = []
def t(id, title, ws, agent, sprint, size, deps, refs, deliverable, acceptance, status="todo"):
    T.append(dict(id=id, title=title, ws=ws, agent=agent, sprint=sprint, size=size, deps=deps,
                  refs=refs, deliverable=deliverable, acceptance=acceptance, status=status))

# ───────────────────────── S0 Planning (done) ─────────────────────────
t("T-PLN-001", "Phase 1 requirements documents", "PLN", "DA-DOC", "S0", "L", [], ["OBJ-1"],
  "docs/requirements/* (12 files)", "IDs cross-validated", "done")
t("T-PLN-002", "Phase 2 architecture documents + ADRs 0001–0026", "PLN", "DA-DOC", "S0", "XL", ["T-PLN-001"], ["ADR-0001"],
  "docs/architecture/*", "Links and IDs validated", "done")
t("T-PLN-003", "Phase 3 AI/LLM documents + ADRs 0027–0035", "PLN", "DA-DOC", "S0", "XL", ["T-PLN-002"], ["ADR-0027"],
  "docs/ai/*", "Links and IDs validated", "done")
t("T-PLN-004", "Phase 4 delivery plan, task inventory and agent workflow", "PLN", "DA-LEAD", "S0", "L", ["T-PLN-003"], [],
  "docs/delivery/*, tools/delivery/*", "Generator validation passes", "done")

# ───────────────────────── S1 Foundations ─────────────────────────
t("T-HUM-001", "Create accounts: GitHub repo, MongoDB Atlas, Redis provider, Vercel; invite agents' bot identity", "HUM", "HU-OWNER", "S1", "H2", [],
  ["C-BUD-02", "ADR-0021"], "Accounts + repo with branch protection on main", "Repo exists; main protected; accounts recorded in a private vault", "done")
t("T-HUM-002", "Decide monthly budget ceiling (OQ-01) and AI spend cap", "HUM", "HU-OWNER", "S1", "H1", [],
  ["OQ-01", "C-BUD-01", "NFR-AI-03"], "Decision recorded in DECISIONS.md", "Budget figure and AI cap recorded", "done")
t("T-INF-001", "Monorepo scaffold: pnpm workspaces, Turborepo, shared tsconfig/eslint/prettier, folder layout", "INF", "DA-INFRA", "S1", "M", ["T-HUM-001"],
  ["ADR-0004", "ADR-0026", "SYSTEM_DESIGN"], "Root config, apps/*, packages/*", "`pnpm i && pnpm turbo lint` passes on empty apps", "done")
t("T-INF-002", "Python toolchain for apps/ml and ml-research: uv, ruff, mypy, pytest", "INF", "DA-INFRA", "S1", "S", ["T-INF-001"],
  ["ADR-0026", "TECH_STACK"], "pyproject + uv.lock", "`uv run pytest` and `ruff check` pass", "done")
t("T-CON-001", "OpenAPI contracts package: gateway.yaml, ml.yaml, error envelope, TS codegen, contract-test harness", "CON", "DA-BE", "S1", "M", ["T-INF-001"],
  ["FR-SYS-02", "FR-SYS-06", "FR-SYS-07", "ADR-0024", "API_SPECIFICATION", "API_CONTRACTS"], "packages/contracts", "Types generate; harness validates a sample response", "done")
t("T-GW-001", "Gateway skeleton: Express 5, middleware chain, error handler, /healthz, /readyz, config validation", "GW", "DA-BE", "S1", "M", ["T-INF-001", "T-CON-001"],
  ["FR-SYS-01", "FR-SYS-02", "FR-SYS-03", "SYSTEM_DESIGN", "BACKEND_ARCHITECTURE", "API_RESPONSE_FORMAT"], "apps/gateway", "Health endpoints respond; invalid env refuses to boot", "done")
t("T-MLS-001", "ML service skeleton: FastAPI lifespan, health/ready, error envelope, service-JWT verification, structlog", "MLS", "DA-ML", "S1", "M", ["T-INF-002", "T-CON-001"],
  ["FR-SYS-01", "NFR-SEC-03", "ERROR_HANDLING", "ML_ARCHITECTURE", "MODEL_SERVING"], "apps/ml", "Requests without a valid service JWT get 401; health OK", "done")
t("T-WEB-001", "Web skeleton: Next.js 16 App Router, Tailwind 4, shadcn init, ui-tokens package, theme provider", "WEB", "DA-FE", "S1", "M", ["T-INF-001"],
  ["DESIGN_SYSTEM", "ADR-0022", "FRONTEND_ARCHITECTURE"], "apps/web, packages/ui-tokens", "Builds; light/dark tokens render", "done")
t("T-INF-003", "Docker Compose local stack (web, gateway, worker, ml, mongo, redis, otel collector)", "INF", "DA-INFRA", "S1", "M", ["T-GW-001", "T-MLS-001", "T-WEB-001"],
  ["NFR-PORT-01", "NFR-PORT-02", "US-044", "DOCKER_ARCHITECTURE", "ENVIRONMENT_CONFIGURATION"], "infra/docker-compose.yml, Dockerfiles", "Fresh clone → all healthy in ≤ 3 min", "done")
t("T-INF-004", "CI pipeline: lint, typecheck, test per app with Turborepo affected graph", "INF", "DA-INFRA", "S1", "M", ["T-INF-001", "T-INF-002"],
  ["NFR-PORT-03", "NFR-MNT-01", "NFR-MNT-03", "CI_CD_PIPELINE"], ".github/workflows/ci.yml", "PRs show required checks", "done")
t("T-SEC-001", "Security baseline in CI: Gitleaks, pnpm audit, pip-audit, repo SECURITY.md", "SEC", "DA-SEC", "S1", "S", ["T-INF-004"],
  ["NFR-SEC-08", "NFR-SEC-10", "SECURITY", "SECRET_DETECTION", "DEPENDENCY_SECURITY"], "CI jobs + SECURITY.md", "A planted fake secret fails CI", "done")
t("T-INF-005", "Hosting spike: deploy ML hello-container with a dummy 150 MB model to 2 candidate hosts; measure RAM, cold start, sleep", "INF", "DA-INFRA", "S1", "M", ["T-MLS-001", "T-HUM-001"],
  ["OQ-09", "ADR-0021", "A-13", "A-14", "DEPLOYMENT"], "Spike report in docs/delivery/spikes/", "Report compares hosts on the ADR-0021 criteria", "done")
t("T-HUM-003", "Choose container host from spike; accept or amend ADR-0021", "HUM", "HU-OWNER", "S1", "H1", ["T-INF-005"],
  ["ADR-0021", "OQ-09"], "ADR-0021 status updated", "Host chosen; DECISIONS.md entry", "done")
t("T-INF-009", "Worker hosting on Render free: options and a Proposed ADR (no background workers on free instances)", "INF", "DA-INFRA", "S2", "S", ["T-HUM-003"],
  ["ADR-0021", "ADR-0007", "OQ-09", "D-012", "DEPLOYMENT", "DOCKER_ARCHITECTURE"], "Proposed ADR + options note (in-Gateway loop, second free web service, short jobs only)", "Each option is checked against the Render docs, AGENTS §4 (Worker is a separate process) and the NFR-AVL-04 job-resume test; owner decides; ADR left Proposed")
t("T-DOC-002", "Align specs with ADR-0021 and D-012: public JWT-protected hosted ML, lite profile, two memory figures", "DOC", "DA-DOC", "S2", "M", ["T-HUM-003"],
  ["ADR-0021", "D-012", "SECURITY", "ARCHITECTURE", "API_CONTRACTS", "SERVICE_COMMUNICATION", "MODEL_SERVING", "THREAT_MODEL"], "Edits to the docs that still say ML is private-only; a PRD / ML docs note that the hosted version has two models", "No spec outside ADR-0021 says hosted ML is private or quotes a different memory figure; ADR-0003 and requirement-doc changes are proposed to the owner, not edited")
t("T-INF-010", "Free-hours and sleep policy on Render free: chained wake-up, allowed uptime probes, health-check behaviour", "INF", "DA-INFRA", "S3", "S", ["T-HUM-003", "T-INF-009"],
  ["ADR-0021", "D-012", "A-13", "A-14", "SCALABILITY", "DEPLOYMENT", "NFR-AVL-01"], "Policy section in DEPLOYMENT / SCALABILITY §7 and a measured note in docs/delivery/spikes/", "Written policy: 750 shared hours budget, no scheduled pings, which probes are allowed, chained Gateway + ML wake-up time measured or marked unmeasured, UX warm-up requirement handed to Web")
t("T-INF-008", "ML memory gate: re-run the hosting spike with the real ML libraries, no CodeBERT, in the Render-like profiles", "INF", "DA-INFRA", "S5", "M", ["T-HUM-003", "T-MLS-003", "T-MLS-004"],
  ["ADR-0021", "D-012", "A-10", "OQ-09", "T-INF-005"], "Gate report in docs/delivery/spikes/ and result files in infra/spikes/ml-host/results/", "Pass: container peak ≤ 450 MiB at start and after the warm run, oom_kill = 0 in render-like-512m-0.15cpu-1w and free-512m-0.1cpu-1w, 1 worker; also records whether a Dockerfile deploy works on a Render free web service (owner checks the dashboard). Pass → ADR-0021 accepted; fail → fall back to option B for R1")
t("T-RUL-001", "Licence review of Semgrep rule sets and Bandit; recommend rule sources", "RUL", "DA-SEC", "S1", "S", [],
  ["A-12", "ADR-0012", "C-BUS-05", "DATASET_LICENSES"], "Licence memo", "Each candidate rule source has licence + allowed/not allowed", "done")
t("T-MLD-001", "Dataset acquisition scripts for Devign (CodeXGLUE) and Big-Vul; licence notes; checksums", "MLD", "DA-ML", "S1", "M", ["T-INF-002"],
  ["ADR-0011", "C-BUS-04", "A-07", "DATASET_SPECIFICATION", "DATA_PREPROCESSING", "DATASET_LICENSES"], "ml-research/data/download_*.py", "Scripts reproduce files with matching checksums", "done")
t("T-HUM-004", "Approve dataset and rule-source licences (A-12, C-BUS-04)", "HUM", "HU-OWNER", "S1", "H1", ["T-RUL-001", "T-MLD-001"],
  ["A-12", "C-BUS-04", "ADR-0012", "DATASET_LICENSES"], "Approval in DECISIONS.md", "Approved list recorded", "done")

# ───────────────────────── S2 ─────────────────────────
t("T-HUM-005", "Create Google OAuth clients (dev/staging/prod) and consent screen (testing mode)", "HUM", "HU-OWNER", "S2", "H1", ["T-HUM-001"],
  ["C-BUS-02", "A-16", "AUTHENTICATION"], "Client IDs/secrets in secret stores", "Dev sign-in possible", "done")
t("T-DB-001", "MongoDB connection, migration runner, per-service DB users doc, base models (preferences, user_limits)", "DB", "DA-BE", "S2", "M", ["T-GW-001"],
  ["DATABASE_SCHEMA", "ADR-0005"], "data/mongo.ts, migrations/", "`pnpm migrate` idempotent; indexes created", "done")
t("T-DB-002", "Redis clients (cmd/pub/sub), key builders with cs: prefix, TTL policy helper", "DB", "DA-BE", "S2", "S", ["T-GW-001"],
  ["REDIS_DESIGN", "DATABASE_SCHEMA", "ADR-0005"], "data/redis.ts", "Unit tests: every non-queue key gets a TTL", "done")
t("T-AUTH-001", "Better Auth in Web: Google provider, MongoDB adapter, Redis secondary storage, session config", "AUTH", "DA-BE", "S2", "M", ["T-WEB-001", "T-HUM-005", "T-DB-002"],
  ["FR-AUTH-01", "FR-AUTH-02", "FR-AUTH-03", "ADR-0006", "US-001", "US-002", "AUTHENTICATION_FLOW"], "apps/web/lib/auth.ts", "Sign-in/out works locally; cookie flags correct", "done")
t("T-AUTH-002", "JWT plugin + JWKS; Gateway jose verification middleware; Redis denylist", "AUTH", "DA-BE", "S2", "M", ["T-AUTH-001", "T-GW-001"],
  ["ADR-0006", "NFR-SEC-02", "AUTHENTICATION", "AUTHENTICATION_FLOW"], "auth middleware + tests", "Tampered/expired/wrong-aud tokens rejected (tests)", "done")
t("T-AUTH-003", "Roles and bans: admin plugin, requireAdmin, disabled-user handling", "AUTH", "DA-BE", "S2", "S", ["T-AUTH-002"],
  ["FR-AUTH-05", "FR-AUTH-07", "US-040", "AUTHORIZATION_RULES"], "Middleware + tests", "Non-admin 403; disabled user 403 within one request", "done")
t("T-AUTH-004", "Route protection (proxy.ts), login page, return-to, sign-out UI", "AUTH", "DA-FE", "S2", "S", ["T-AUTH-001"],
  ["FR-AUTH-04", "US-001"], "app/(auth)/login, proxy.ts", "Protected pages redirect and return correctly", "done")
t("T-HUM-006", "Confirm Better Auth spike (plugin options on pinned version); accept ADR-0006", "HUM", "HU-OWNER", "S2", "H1", ["T-AUTH-002"],
  ["ADR-0006", "OQ-04"], "ADR-0006 → Accepted", "DECISIONS.md entry", "done")
t("T-DB-004", "Web migration for identity indexes: TTL on session.expiresAt and verification.expiresAt, unique {providerId, accountId} on account", "DB", "DA-BE", "S2", "S", ["T-AUTH-001", "T-DB-001"],
  ["ADR-0006", "DATABASE_SCHEMA", "T-AUTH-001 handoff"], "apps/web/migrations", "Migration idempotent; indexes present after `pnpm migrate`; duplicate account link rejected (test)", "in_progress")
t("T-DOC-003", "Auth doc refresh: AUTHENTICATION §3.1 as-built, AUTHENTICATION_FLOW §2 state cookie and §3.1 no JWT_ALG, web env file lib/auth-env.ts, Web needs Mongo and Redis, REDIS_DESIGN §4.4 source is user_limits.disabled, ENVIRONMENT_CONFIGURATION FLAGS row (SYSTEM_DESIGN §10 defaults everywhere, override locally with FLAGS), DATABASE_USERS cs_gateway user find also serves GET /me profile reads, AUTH-32 and AUTHORIZATION_RULES §3 (BFF answers 401 UNAUTHENTICATED for a known user route without a session, 403 FORBIDDEN for unknown paths and wrong roles), FRONTEND_API_INTEGRATION §2 (types come from packages/contracts, not lib/gateway/types.gen.ts), TECH_STACK §5 line 104 (py-tree-sitter + four pinned grammar wheels, not tree-sitter-language-pack); CONFIDENCE_SCORING: rule confidence wording says 'estimated (prior)' until measured values exist", "DOC", "DA-DOC", "S2", "S", ["T-HUM-006"],
  ["ADR-0006", "AUTHENTICATION", "AUTHENTICATION_FLOW", "ENVIRONMENT_CONFIGURATION", "DOCKER_ARCHITECTURE"], "docs/architecture/AUTHENTICATION*.md, docs/operations/*", "Docs match as-built config of T-AUTH-001 and T-AUTH-002; links validated")
t("T-AUTH-005", "dev:token script and local JWKS for Gateway-only development", "AUTH", "DA-BE", "S3", "S", ["T-AUTH-002"],
  ["ADR-0006", "T-AUTH-002 handoff"], "apps/gateway/scripts/dev-token, README note", "Gateway runs and accepts a locally minted token without Web; refuses it outside local/test (test)")
t("T-AUTH-006", "admin:grant script (`pnpm --filter web admin:grant --email ...`) so the owner can grant the first admin without editing MongoDB by hand", "AUTH", "DA-BE", "S2", "S", ["T-AUTH-003"],
  ["AUTHORIZATION_RULES", "ADR-0006", "T-AUTH-003 handoff"], "apps/web/scripts/admin-grant, README note", "Grants and revokes admin by email; refuses an unknown email; never prints secrets; role shows in the next minted JWT (test)", "done")
t("T-AUTH-007", "Periodic denylist reconcile from user_limits.disabled (covers a runtime Redis flush)", "AUTH", "DA-BE", "S3", "S", ["T-AUTH-003"],
  ["REDIS_DESIGN", "T-AUTH-003 handoff"], "apps/gateway/src/modules/auth + worker or timer wiring", "After a Redis flush the denylist is restored within the interval (test with an injected clock, no sleeps)")
t("T-GW-018", "Maintenance-mode middleware: writes return 503 DEPENDENCY_UNAVAILABLE while the maintenance flag is on", "GW", "DA-BE", "S3", "S", ["T-GW-002"],
  ["BACKUP_AND_RECOVERY", "SYSTEM_DESIGN", "T-GW-002 handoff"], "apps/gateway/src/http/middleware/maintenance.ts + registry hook", "With the flag on every write route answers 503 and reads still work; with it off nothing changes (tests)")
t("T-INF-011", "Turbo cache inputs: web#typecheck and web#test:int also depend on the apps/gateway files the Web tests import (cache gap found in T-GW-002)", "INF", "DA-INFRA", "S3", "S", ["T-INF-004"],
  ["T-GW-002 handoff", "CI_CD_PIPELINE"], "turbo.json", "Changing an imported Gateway file invalidates the web typecheck and integration cache (test or documented turbo --dry run)")
t("T-WEB-002", "App shell: sidebar, top bar (theme toggle, SignOutButton), responsive layout, error/not-found boundaries, L2 route guards", "WEB", "DA-FE", "S2", "M", ["T-WEB-001", "T-AUTH-004"],
  ["DESIGN_SYSTEM", "NFR-USE-06", "NFR-A11Y-02", "ROUTING_SPECIFICATION", "RESPONSIVE_DESIGN", "AUTHORIZATION_RULES", "T-AUTH-004 handoff"], "app/(app)/layout.tsx, app/(app)/admin/layout.tsx, app/forbidden.tsx, lib/auth-guards.ts", "Keyboard navigable; collapses below lg; requireSession() on the (app) layout sends no or an invalid session to /login?next=… and a disabled user to /login?error=account_disabled; a forged session cookie is rejected by the layout (test); requireAdmin() on the admin layout renders the 403 forbidden page; SignOutButton sits in the top bar and signs out")
t("T-WEB-003", "Design-system components: SeverityBadge, RiskScore, ModelChip, AgreementBadge, KpiTile, EmptyState, Skeletons", "WEB", "DA-FE", "S2", "L", ["T-WEB-001"],
  ["DESIGN_SYSTEM", "NFR-A11Y-03", "COMPONENT_ARCHITECTURE"], "components/* + stories/tests", "Contrast tokens used; icon+label for severity")
t("T-WEB-004", "BFF proxy route with allow-list + typed Gateway client (openapi-typescript)", "WEB", "DA-FE", "S2", "M", ["T-CON-001", "T-AUTH-002"],
  ["SYSTEM_DESIGN", "ADR-0003", "FRONTEND_API_INTEGRATION"], "app/api/bff/[...path]/route.ts, lib/gateway.ts", "JWT never reaches the browser (test)", "done")
t("T-GW-002", "/me and /config endpoints; lazy preferences creation", "GW", "DA-BE", "S2", "S", ["T-AUTH-002", "T-DB-001"],
  ["FR-AUTH-03", "FR-PREF-01", "API_SPECIFICATION"], "routes/v1/me, config", "First call creates default preferences", "done")
t("T-INF-006", "SSE spike: 5-minute stream through Vercel and the chosen host; buffering/timeouts", "INF", "DA-INFRA", "S2", "S", ["T-HUM-003"],
  ["A-18", "ADR-0008", "OQ-07"], "Spike report", "Recommendation to accept/amend ADR-0008")
t("T-MLS-002", "Language detection, tree-sitter parsing and unit segmentation (functions/methods/module)", "MLS", "DA-ML", "S2", "L", ["T-MLS-001"],
  ["FR-ML-01", "FR-ANL-02", "A-11", "DATA_PREPROCESSING"], "pipeline/detect.py, parse.py, segment.py", "Golden tests for C, C++, Python, JS incl. macros", "done")
t("T-MLD-002", "Dedup + split pipeline: normalization hash, MinHash near-dups, official Devign split, Big-Vul train-only", "MLD", "DA-ML", "S2", "L", ["T-MLD-001", "T-HUM-004"],
  ["ADR-0011", "NFR-ML-01", "DATASET_SPECIFICATION"], "ml-research/data/prepare.py + report", "No Big-Vul training unit duplicates a Devign valid/test unit (asserted, MLT-22); Devign official train-vs-test overlap reported", "done")

# ───────────────────────── S3 ─────────────────────────
t("T-MLD-003", "Feature extractor v1 (FEATURE_SPEC) shared by training and service", "MLD", "DA-ML", "S3", "L", ["T-MLS-002"],
  ["FR-ML-03", "SYSTEM_DESIGN", "ML_MODEL_SPECIFICATION", "FEATURE_ENGINEERING"], "pipeline/features.py + features/v1.json", "Deterministic; unit tests per feature group", "done")
t("T-MLD-004", "Train XGBoost and Gradient Boosting with Optuna; MLflow tracking", "MLD", "DA-ML", "S3", "L", ["T-MLD-002", "T-MLD-003", "T-MLS-003", "T-MLS-010", "T-MLS-011"],
  ["FR-ML-05", "FR-ML-06", "NFR-ML-05", "SM-06", "ML_MODEL_SPECIFICATION", "XGBOOST_SPECIFICATION", "GRADIENT_BOOSTING_SPECIFICATION", "MODEL_TRAINING"], "training/train_trees.py + MLflow runs", "Runs reproducible from seed + commit; first step: write processed/{setup}/{split}.features.parquet via extract() and add the MLT-07 training/serving parity test; feature-extraction failures (TIMEOUT, PAYLOAD_TOO_LARGE, PARSE_ERROR) are counted per split and source in the data report; no row is dropped silently; features and rule hits use the serving prepare() path (same limits as /v1/analyze); rows it rejects (SYNTAX, LINES, MINIFIED; 626 of 20,556 train rows in T-MLS-003's measurement) are excluded and counted per split in the data report", "done")
t("T-MLD-005", "CodeBERT fine-tuning script: resumable checkpoints, windowing, class weights, notebook wrapper", "MLD", "DA-ML", "S3", "L", ["T-MLD-002"],
  ["FR-ML-04", "A-06", "C-TEC-07", "ML_MODEL_SPECIFICATION", "CODEBERT_SPECIFICATION", "MODEL_TRAINING"], "training/train_codebert.py + notebook", "1-epoch dry run on a subset completes; resume works", "done")
t("T-HUM-007", "Run CodeBERT training sessions on free GPU notebooks; upload checkpoints", "HUM", "HU-OWNER", "S3", "H6", ["T-MLD-005"],
  ["A-06", "C-TEC-07"], "Checkpoints in model storage", "Best checkpoint + training log available")
t("T-MLS-003", "Fast rules engine (tree-sitter queries) + top-20 rules per language with CWE/severity/remediation", "MLS", "DA-ML", "S3", "L", ["T-MLS-002", "T-HUM-004"],
  ["FR-ML-02", "ADR-0012", "ADR-0025"], "pipeline/rules/ + rule metadata", "Positive/negative fixtures per rule pass", "done")
t("T-MLS-009", "Detector: C code that uses C++ keywords as identifiers (new, class) is read as C++; add a keyword-as-identifier check on the C tree; held-out set must not drop", "MLS", "DA-ML", "S3", "S", ["T-MLS-002"],
  ["FR-ML-01", "DATA_PREPROCESSING"], "pipeline/detect.py + tests", "Held-out detection accuracy does not drop; the held-out C miss is fixed without tuning to a new set", "done")
t("T-MLS-010", "segment.py: emit a unit for macro-wrapped C function headers (parenthesized_declarator, FUNC(name)(args)); re-run S-A and report the new UNSEGMENTED count; segmentation golden set and detection held-out set must not regress", "MLS", "DA-ML", "S3", "S", ["T-MLS-002", "T-MLD-002"],
  ["FR-ML-01", "DATA_PREPROCESSING"], "pipeline/segment.py + tests + new S-A report", "Macro-wrapped headers give a unit; new UNSEGMENTED count reported (was 1,439 of 27,318 rows in data-2026.12.1); segmentation golden and held-out detection do not regress", "done")
t("T-MLS-011", "features: units from T-MLS-010 header pairs get n_params from the header's argument list and n_early_returns judged against their block; owner-approved v1 correction before any model is trained (record it in FEATURE_ENGINEERING §3.2); update golden digests with the reason in the commit", "MLS", "DA-ML", "S3", "S", ["T-MLD-003", "T-MLS-010"],
  ["FR-ML-03", "FEATURE_ENGINEERING"], "pipeline/features/ + tests + FEATURE_ENGINEERING §3.2", "Header-pair units have n_params and n_early_returns like ordinary functions; golden digests updated with the reason in the commit; correction recorded in §3.2", "done")
t("T-RUL-002", "Rule docs (overview, why, safe patterns, false positives) for every fast rule", "RUL", "DA-DOC", "S3", "L", ["T-MLS-003"],
  ["RAG_ARCHITECTURE", "CHUNKING_STRATEGY", "FR-RES-04"], "rules/docs/*.md", "One doc per rule; schema-validated front matter")
t("T-RUL-003", "Rule backlog: c.signed-length, c.fopen-no-fclose, c.malloc-no-free, c.uninitialized-local, c.int-overflow-alloc, c.toctou-access, py.shadowed-builtin; each with fixtures; new pack version", "RUL", "DA-ML", "S6", "M", ["T-MLS-003"],
  ["FR-ML-02", "VULNERABILITY_DETECTION", "BUG_DETECTION", "STATIC_ANALYSIS_DESIGN"], "pipeline/rules/packs/ + fixtures", "Each rule has ≥ 2 positive and ≥ 2 negative fixtures that pass; pack version bumped; rule-signal features and model set versioned accordingly")
t("T-GW-003", "Rate limiting (sliding window Lua), daily quotas, idempotency middleware", "GW", "DA-BE", "S3", "M", ["T-DB-002", "T-AUTH-002"],
  ["FR-SYS-04", "FR-SYS-05", "FR-GST-01", "NFR-SEC-11", "BUSINESS_LOGIC", "REQUEST_VALIDATION"], "middleware/rateLimit, quota, idempotency", "429 + Retry-After; replay returns same response")
t("T-DB-003", "Scans, issues, feedback, suppressions, scan_sources models + index migrations", "DB", "DA-BE", "S3", "M", ["T-DB-001"],
  ["DATABASE_SCHEMA", "FR-HIST-01", "NFR-DATA-02"], "data/models/*", "Indexes match DATABASE_SCHEMA §6")
t("T-WEB-005", "Analyze page: Monaco (dynamic), language selector, example snippets, keyboard analyze", "WEB", "DA-FE", "S3", "L", ["T-WEB-003", "T-WEB-004"],
  ["FR-ANL-01", "FR-ANL-02", "FR-GST-03", "US-004", "US-005", "US-042", "UI_UX_SPECIFICATION", "RESPONSIVE_DESIGN"], "app/(app)/analyze", "Editor loads client-side only; examples load")
t("T-QA-001", "Test infrastructure: Vitest, Supertest, Testcontainers, pytest fixtures, Playwright with seeded session", "QA", "DA-QA", "S3", "M", ["T-GW-001", "T-MLS-001", "T-AUTH-001"],
  ["NFR-MNT-02", "SYSTEM_DESIGN", "TESTING_STRATEGY", "UNIT_TEST_PLAN", "INTEGRATION_TEST_PLAN"], "test configs + sample tests", "CI runs all suites; coverage reported")
t("T-OBS-001", "Observability baseline: OTel in all services, pino/structlog with trace IDs, redaction tests", "OBS", "DA-INFRA", "S3", "M", ["T-GW-001", "T-MLS-001", "T-WEB-001"],
  ["NFR-OBS-01", "NFR-OBS-02", "NFR-PRIV-03", "ADR-0023", "SECRET_DETECTION"], "otel setup + redaction test", "One trace spans web→gateway→ml locally")

# ───────────────────────── S4 ─────────────────────────
t("T-MLD-009", "DS-3/DS-4 known-bad / known-good suites (synthetic, own code, committed under ml-research/project/): ≥ 60 known-bad and ≥ 60 known-good units per DATASET_SPECIFICATION §3; measure rule hits per rule on known-good (≤ 1) and replace the 0.60 priors with measured values in a new pack version", "MLD", "DA-ML", "S4", "M", ["T-MLS-003"],
  ["NFR-ML-06", "MLT-31", "AC-F03-7", "DATASET_SPECIFICATION", "STATIC_ANALYSIS_DESIGN"], "ml-research/project/ (DS-3, DS-4) + new rule pack version", "≥ 60 known-bad and ≥ 60 known-good units committed; rule hits per rule on known-good measured (≤ 1 each); rule confidence values measured and confidence_basis updated; numbers reported with the command")
t("T-MLD-006", "Calibration, ensemble weights/thresholds and benchmark report (Devign test split)", "MLD", "DA-ML", "S4", "L", ["T-MLD-004", "T-HUM-007", "T-MLD-009"],
  ["FR-ML-07", "FR-ML-08", "ADR-0010", "SM-06", "SM-07", "SM-08", "SM-09", "MODEL_EVALUATION", "MODEL_COMPARISON"], "reports/benchmark-*.md + manifest thresholds", "Table filled from real runs; ECE reported; also test accuracy/F1 on the clean test subset (test rows with no exact or near copy in train), next to the official full-test numbers; report metrics on the common scoreable row set (all models) and on the full official test split with a documented fallback for rows the service can't score (comparability with published Devign numbers)")
t("T-MLD-007", "ONNX export + dynamic INT8 quantization; F1 and latency comparison", "MLD", "DA-ML", "S4", "M", ["T-HUM-007"],
  ["ADR-0009", "NFR-ML-04", "NFR-PERF-03", "SM-10", "A-09", "MODEL_EVALUATION", "CODEBERT_SPECIFICATION"], "model.int8.onnx + report", "F1 drop and p95 per-window latency recorded")
t("T-HUM-008", "Review benchmark report; accept ensemble method (ADR-0010) and datasets (ADR-0011)", "HUM", "HU-OWNER", "S4", "H2", ["T-MLD-006", "T-MLD-007"],
  ["ADR-0010", "ADR-0011", "SM-07", "MODEL_EVALUATION"], "ADR statuses updated", "DECISIONS.md entries")
t("T-MLS-004", "Model registry/manifest loader + inference runners (ORT, XGBoost, sklearn) + calibrators", "MLS", "DA-ML", "S4", "L", ["T-MLD-006", "T-MLD-007"],
  ["FR-ML-04", "FR-ML-05", "FR-ML-06", "FR-ML-10", "FR-ML-11", "MODEL_REGISTRY", "MODEL_VERSIONING"], "models/*.py, /v1/models", "Loads manifest; versions exposed")
t("T-MLS-005", "/v1/analyze: full pipeline, ensemble, risk score (ADR-0016), fingerprints (ADR-0015), findings; quality pack (quality.high-complexity, deep-nesting, long-function, many-params) using UnitResult.metrics", "MLS", "DA-ML", "S4", "L", ["T-MLS-003", "T-MLS-004"],
  ["FR-ANL-05", "FR-ML-07", "FR-ML-09", "ADR-0015", "ADR-0016", "ML_MODEL_SPECIFICATION", "INFERENCE_PIPELINE"], "api/v1/analyze.py", "Contract test passes; golden outputs stable")
t("T-GW-004", "ML client: undici pool, service JWT, retries, circuit breaker, in-process fallback rules", "GW", "DA-BE", "S4", "M", ["T-CON-001", "T-MLS-001"],
  ["FR-ANL-12", "NFR-AVL-03", "NFR-AVL-05", "ERROR_HANDLING", "SERVICE_COMMUNICATION"], "modules/ml/*", "Breaker opens/closes per spec (fake clock tests)")
t("T-GW-005", "Analysis orchestrator: normalize, hash, cache, personalize, persist; POST /analyze (sync + guest)", "GW", "DA-BE", "S4", "L", ["T-GW-004", "T-GW-003", "T-DB-003"],
  ["FR-ANL-03", "FR-ANL-04", "FR-ANL-05", "FR-ANL-11", "FR-HIST-01", "FR-GST-02", "US-011", "US-012", "BUSINESS_LOGIC", "REQUEST_VALIDATION"], "modules/analysis/*, routes/v1/analyze", "Cached p95 ≤ 150 ms locally; degraded path works")

# ───────────────────────── S5 ─────────────────────────
t("T-MLS-006", "ML performance: window batching, warm-up, readiness, memory budget validation", "MLS", "DA-ML", "S5", "M", ["T-MLS-005"],
  ["NFR-PERF-01", "NFR-PERF-03", "A-10", "MODEL_SERVING"], "Benchmark script + settings", "p95 per window and RSS per worker reported")
t("T-GW-006", "Scans list/detail/issues, reevaluate policy, delete scan endpoints", "GW", "DA-BE", "S5", "M", ["T-GW-005"],
  ["FR-HIST-02", "FR-HIST-06", "FR-ML-08", "FR-RES-03", "US-021", "US-023", "US-028", "AUTHORIZATION_RULES"], "routes/v1/scans*", "Ownership: foreign IDs return 404")
t("T-WEB-006", "Results panel: virtualized issue list, grouping/filters, Monaco markers + hover, issue detail drawer", "WEB", "DA-FE", "S5", "L", ["T-WEB-005", "T-GW-005"],
  ["FR-RES-01", "FR-RES-02", "FR-RES-03", "FR-RES-04", "FR-RES-07", "US-013", "US-014", "US-015", "COMPONENT_ARCHITECTURE", "STATE_MANAGEMENT"], "components/issues/*, editor markers", "1,000 issues scroll smoothly")
t("T-WEB-007", "Models tab: model cards, agreement matrix, ensemble breakdown, policy switch", "WEB", "DA-FE", "S5", "L", ["T-WEB-006", "T-GW-006"],
  ["FR-MOD-01", "FR-MOD-02", "FR-MOD-03", "FR-MOD-04", "US-019", "US-020", "US-021", "UI_UX_SPECIFICATION", "STATE_MANAGEMENT"], "components/models/*", "Direct labels + table view (DESIGN_SYSTEM §2.5)")
t("T-WEB-008", "Guest mode: demo page, guest limits UX, sign-in prompts", "WEB", "DA-FE", "S5", "M", ["T-WEB-005", "T-GW-005"],
  ["FR-GST-01", "FR-GST-02", "FR-GST-03", "US-041", "ROUTING_SPECIFICATION"], "app/(marketing)/demo", "6th guest scan shows the limit message")
t("T-QA-002", "Contract tests gateway↔ML; E2E snippet flow (US-004–006, 011–014)", "QA", "DA-QA", "S5", "M", ["T-QA-001", "T-GW-005", "T-WEB-006"],
  ["NFR-MNT-04", "US-004", "US-006", "TESTING_STRATEGY", "API_TEST_PLAN", "E2E_TEST_PLAN"], "e2e/analyze.spec.ts, contract tests", "Green in CI")
t("T-HUM-009", "Provision staging/prod secrets: Atlas per-service users, Redis, host, Vercel env", "HUM", "HU-OWNER", "S5", "H2", ["T-HUM-003"],
  ["SECURITY", "NFR-SEC-08"], "Secrets in stores", "Staging deploy can start")
t("T-INF-007", "Staging/prod deployment pipeline: images, registry, host deploy, Vercel, migrations, smoke tests", "INF", "DA-INFRA", "S5", "L", ["T-INF-003", "T-HUM-009", "T-INF-008", "T-INF-009"],
  ["NFR-PORT-03", "NFR-PORT-04", "ADR-0021", "DEPLOYMENT", "CI_CD_PIPELINE", "ENVIRONMENT_CONFIGURATION", "ROLLBACK_PLAN"], ".github/workflows/deploy.yml", "Main → staging automatically; smoke tests pass")

# ───────────────────────── S6 (R1) ─────────────────────────
t("T-GW-007", "Preferences API with Redis write-through snapshot", "GW", "DA-BE", "S6", "S", ["T-GW-002"],
  ["FR-PREF-01", "FR-PREF-02", "US-036", "BUSINESS_LOGIC"], "routes/v1/preferences", "Changes apply to next scan")
t("T-GW-008", "Trends, dashboard summary aggregations, recent-scans cache", "GW", "DA-BE", "S6", "M", ["T-GW-006"],
  ["FR-HIST-03", "FR-HIST-04", "FR-DASH-03", "US-024", "BUSINESS_LOGIC"], "routes/v1/dashboard, history", "Aggregations use indexes (explain)")
t("T-WEB-009", "Unified dashboard: KPI row, three linked views, URL-synced filters", "WEB", "DA-FE", "S6", "L", ["T-WEB-007", "T-GW-008"],
  ["FR-DASH-01", "FR-DASH-02", "FR-DASH-03", "FR-DASH-04", "US-029", "ADR-0022", "UI_UX_SPECIFICATION", "STATE_MANAGEMENT"], "app/(app)/dashboard", "Cross-filter + URL restore E2E")
t("T-WEB-010", "History page + trend charts (data-viz rules, table views)", "WEB", "DA-FE", "S6", "M", ["T-GW-008"],
  ["FR-HIST-02", "FR-HIST-03", "US-023", "US-024", "UI_UX_SPECIFICATION"], "app/(app)/history", "Empty states; 7/30/90 d ranges")
t("T-WEB-011", "Settings page: preferences and theme", "WEB", "DA-FE", "S6", "S", ["T-GW-007"],
  ["FR-PREF-01", "FR-PREF-03", "US-036", "UI_UX_SPECIFICATION"], "app/(app)/settings", "Save code with history defaults to off")
t("T-WEB-012", "Landing page with live demo entry and architecture overview", "WEB", "DA-FE", "S6", "M", ["T-WEB-008"],
  ["NFR-USE-01", "US-041", "UI_UX_SPECIFICATION"], "app/(marketing)/page.tsx", "First result ≤ 60 s for a new visitor (manual)")
t("T-GW-009", "Admin overview endpoint (health, RPM, error rate, active users) + admin page", "GW", "DA-BE", "S6", "S", ["T-AUTH-003", "T-OBS-001"],
  ["FR-ADM-01", "US-038", "AUTHORIZATION_RULES"], "routes/v1/admin/overview + page", "Non-admin gets 403")
t("T-QA-003", "Accessibility (axe) and Lighthouse CI on landing, dashboard, analyze", "QA", "DA-QA", "S6", "M", ["T-WEB-009", "T-WEB-012"],
  ["NFR-A11Y-01", "NFR-A11Y-05", "SM-17", "E2E_TEST_PLAN", "PERFORMANCE_TEST_PLAN"], "CI job", "A11y ≥ 90; no critical axe issues")
t("T-SEC-002", "R1 security review: ownership tests for every resource, headers/CSP, ZAP baseline on staging", "SEC", "DA-SEC", "S6", "M", ["T-GW-006", "T-INF-007"],
  ["NFR-SEC-04", "NFR-SEC-09", "NFR-SEC-13", "SECURITY", "THREAT_MODEL", "SECURITY_TEST_PLAN", "AUTH_TESTING"], "Review report + tests", "0 high findings open")
t("T-REL-001", "R1 release: prod deploy, smoke tests, demo script, release notes", "REL", "DA-INFRA", "S6", "M", ["T-WEB-009", "T-WEB-010", "T-WEB-011", "T-QA-002", "T-QA-003", "T-SEC-002"],
  ["SM-01", "SCOPE", "DEPLOYMENT", "ROLLBACK_PLAN", "BACKUP_AND_RECOVERY"], "Tag v0.1.0 + CHANGELOG entry", "Smoke tests pass in prod")
t("T-HUM-010", "Approve R1 release (go/no-go)", "HUM", "HU-OWNER", "S6", "H1", ["T-REL-001"],
  ["SM-01", "ACCEPTANCE_CRITERIA"], "Go/no-go note", "Decision recorded")

# ───────────────────────── S7 ─────────────────────────
t("T-HUM-011", "Decide OQ-24 (promote AI explanations to R2): answered by D-010 (AI off); OQ-26 moved to T-HUM-013", "HUM", "HU-OWNER", "S7", "H1", [],
  ["OQ-24", "OQ-26", "ADR-0027"], "DECISIONS.md entries", "Scope confirmed for S8–S9", "done")
t("T-WRK-001", "BullMQ queues, worker process, job state model, DLQ handling", "WRK", "DA-BE", "S7", "M", ["T-DB-002", "T-DB-003", "T-INF-009"],
  ["FR-ANL-08", "ADR-0007", "NFR-AVL-04", "API_CONTRACTS", "SERVICE_COMMUNICATION"], "queues/*, worker.ts", "Killed worker resumes job (test)")
t("T-GW-010", "Uploads: upload token, multipart, ZIP safety checks, allow-listed extensions", "GW", "DA-BE", "S7", "L", ["T-WRK-001", "T-GW-003"],
  ["FR-ANL-06", "FR-ANL-07", "US-007", "SECURITY", "REQUEST_VALIDATION", "BUSINESS_LOGIC"], "routes/v1/uploads", "Zip-bomb/traversal/symlink fixtures rejected")
t("T-MLS-007", "/v1/analyze/batch, /v1/segment and async deep-rules engine (Semgrep/Bandit, approved sources)", "MLS", "DA-ML", "S7", "L", ["T-MLS-005", "T-HUM-004"],
  ["FR-ANL-08", "FR-ML-02", "ADR-0012", "INFERENCE_PIPELINE", "CODE_EXECUTION_SANDBOX"], "api/v1/batch.py, segment.py", "Per-file errors don't fail the batch")
t("T-WRK-002", "Upload/repo scan processor: batching, checkpoints, cancel, aggregation", "WRK", "DA-BE", "S7", "L", ["T-WRK-001", "T-MLS-007"],
  ["FR-ANL-08", "FR-ANL-13", "US-008", "US-010", "BUSINESS_LOGIC"], "workers/analysisWorker.ts", "No duplicate issues after retry")
t("T-GW-011", "SSE broker, stream tokens, job status polling endpoint", "GW", "DA-BE", "S7", "M", ["T-WRK-001", "T-INF-006"],
  ["FR-ANL-09", "ADR-0008", "AUTHENTICATION", "SERVICE_COMMUNICATION", "AUTHENTICATION_FLOW", "RATE_LIMITING"], "modules/sse, routes/v1/jobs", "Reconnect resumes; token single-use")
t("T-WEB-013", "Upload UI + JobProgress with SSE and polling fallback", "WEB", "DA-FE", "S7", "M", ["T-GW-010", "T-GW-011"],
  ["US-007", "US-008", "US-010", "FR-ANL-09", "FRONTEND_API_INTEGRATION"], "components/jobs/*", "Fallback to polling when stream blocked")
t("T-HUM-012", "Register GitHub App (permissions per INTEGRATIONS §3) and store keys", "HUM", "HU-OWNER", "S7", "H1", ["T-HUM-009"],
  ["ADR-0013", "C-BUS-03"], "App ID, private key, webhook secret", "Test installation on a sandbox repo")
t("T-INT-001", "GitHub connect flow, installation linking, repos/branches endpoints", "INT", "DA-BE", "S7", "M", ["T-HUM-012", "T-DB-003"],
  ["FR-INT-01", "US-009", "ADR-0013", "AUTHENTICATION_FLOW"], "modules/github/*", "Installed repos listed for the right user only")
t("T-WRK-003", "Repo scan source adapter: tree/tarball fetch, ignore globs, file cap, rate-limit handling", "WRK", "DA-BE", "S7", "M", ["T-INT-001", "T-WRK-002"],
  ["FR-ANL-10", "US-009", "C-BUS-03"], "sources/github.ts", "500-file cap and plan preview work")
t("T-WEB-014", "Repos page + repository risk heatmap (treemap)", "WEB", "DA-FE", "S7", "M", ["T-WRK-003"],
  ["FR-DASH-05", "US-030", "RESPONSIVE_DESIGN"], "app/(app)/repos", "Treemap has legend + table view")
t("T-QA-004", "k6 load scenarios L1–L6 (initial) and resilience tests (worker kill, ML stop)", "QA", "DA-QA", "S7", "M", ["T-WRK-002", "T-INF-007"],
  ["NFR-PERF-01", "NFR-SCAL-01", "NFR-AVL-02", "SCALABILITY", "PERFORMANCE_TEST_PLAN", "FAILURE_HANDLING"], "infra/k6/*, reports/load/", "Report with measured numbers")

# ───────────────────────── S8 ─────────────────────────
t("T-MLS-008", "Explainability: SHAP for tree models; IG in separate ml-explain image", "MLS", "DA-ML", "S8", "L", ["T-MLS-005"],
  ["FR-RES-05", "FR-RES-06", "ADR-0017", "NFR-PERF-08", "MODEL_SERVING", "CODEBERT_SPECIFICATION"], "explain/*, Dockerfile.explain", "Latency targets measured")
t("T-GW-012", "Explain endpoint with explanation cache and code availability rules", "GW", "DA-BE", "S8", "S", ["T-MLS-008", "T-GW-006"],
  ["US-016", "US-017", "ADR-0014", "BUSINESS_LOGIC"], "routes/v1/issues/explain", "EXPLAIN_UNAVAILABLE when code expired")
t("T-WEB-015", "Explain tab: SHAP chart and token heatmap", "WEB", "DA-FE", "S8", "M", ["T-GW-012", "T-WEB-006"],
  ["US-016", "US-017", "FR-RES-05", "FR-RES-06"], "components/explain/*", "Legend + accessible table view")
t("T-GW-013", "Feedback, suppression, weaknesses aggregation job, insights API", "GW", "DA-BE", "S8", "M", ["T-WRK-001", "T-GW-006"],
  ["FR-MEM-01", "FR-MEM-02", "FR-MEM-03", "FR-MEM-04", "US-025", "US-026", "BUSINESS_LOGIC"], "modules/feedback, memory, insights", "Suppressed fingerprints hidden in next scan")
t("T-WEB-016", "Feedback bar (optimistic + undo) and Insights page", "WEB", "DA-FE", "S8", "M", ["T-GW-013"],
  ["US-025", "US-026", "STATE_MANAGEMENT"], "components/feedback, app/(app)/insights", "Undo restores state")
t("T-GW-014", "Re-scan diff endpoint + diff view", "GW", "DA-BE", "S8", "M", ["T-GW-006"],
  ["FR-HIST-05", "US-027", "BUSINESS_LOGIC"], "routes/v1/scans/diff + DiffSummary", "Fixed/New/Persisting correct on fixtures")
t("T-HUM-013", "Deferred (D-010). On AI re-enable: Anthropic API key with spend limits, OQ-26 KB licences; embeddings via local voyage-4-nano", "HUM", "HU-OWNER", "S7", "H1", ["T-HUM-011"],
  ["NFR-AI-03", "LLM_SPECIFICATION", "EMBEDDING_STRATEGY"], "Keys in secret stores", "Console spend limit set", "blocked")
t("T-KB-001", "KB ingestion pipeline: source registry, licence gate, chunking, headers, dedupe, sanitize, embed, upsert", "KB", "DA-AI", "S8", "L", ["T-RUL-002", "T-HUM-013", "T-HUM-011"],
  ["RAG_ARCHITECTURE", "CHUNKING_STRATEGY", "OQ-26", "A-29"], "ml-research/kb/*", "Ingest report; kbVersion activated", "blocked")
t("T-KB-002", "Atlas indexes kb_vec, kb_text, cu_vec via migrations; code_units collection", "KB", "DA-AI", "S7", "S", ["T-DB-001"],
  ["ADR-0030", "VECTOR_DATABASE"], "migrations/00xx_search_indexes.ts", "Indexes READY; owner filter test", "blocked")
t("T-AI-001", "Retrieval service: query builder, hybrid search, RRF, rerank, MMR, packing, caches", "AI", "DA-AI", "S8", "L", ["T-KB-001", "T-KB-002"],
  ["RETRIEVAL_STRATEGY", "NFR-AI-07"], "modules/assist/retrieval/*", "Rule doc always included; unit tests", "blocked")
t("T-AI-002", "LLM client: provider adapter, models.yaml, prompt registry, structured outputs, caching, cost accounting", "AI", "DA-AI", "S7", "L", ["T-GW-001", "T-HUM-013"],
  ["LLM_SPECIFICATION", "MODEL_CONFIG", "ADR-0028", "ADR-0034"], "modules/assist/llm/*, packages/prompts", "FakeProvider tests for F1–F11", "blocked")
t("T-AI-003", "Eval harness + EV-RAG suite + embedding bake-off (OQ-27)", "AI", "DA-AI", "S8", "L", ["T-AI-001"],
  ["EVALUATION", "OQ-27", "ADR-0029", "NFR-AI-07"], "ml-research/evals/*, report", "Bake-off table filled; decision proposed", "blocked")
t("T-AI-004", "AF-1 Explain workflow: P-EXPLAIN, SSE streaming, grounding checks, deterministic fallback", "AI", "DA-AI", "S8", "L", ["T-AI-001", "T-AI-002"],
  ["FR-AI-01", "FR-AI-11", "NFR-AI-01", "NFR-AI-09", "HALLUCINATION_CONTROL"], "modules/assist/workflows/explain.ts", "Fallback on every failure path (tests)", "blocked")
t("T-AI-005", "Guardrails: consent service, secret masking, injection screen, output checks O-1–O-12", "AI", "DA-AI", "S8", "L", ["T-AI-002"],
  ["FR-AI-07", "FR-AI-08", "NFR-AI-06", "NFR-AI-08", "GUARDRAILS", "ADR-0035"], "modules/assist/guardrails/*", "Code never sent without consent (test)", "blocked")
t("T-AI-006", "AI budgets, kill switch and assist rate limits", "AI", "DA-AI", "S9", "M", ["T-AI-002", "T-DB-002"],
  ["FR-AI-10", "NFR-AI-03", "AI_COST_OPTIMIZATION"], "modules/assist/budget.ts", "Concurrent reservations never overshoot cap", "blocked")

# ───────────────────────── S9 (R2) ─────────────────────────
t("T-INT-002", "Webhook receiver, PR scan job, summary/inline PR comments", "INT", "DA-BE", "S9", "L", ["T-INT-001", "T-WRK-002"],
  ["FR-INT-02", "FR-INT-03", "FR-INT-04", "US-031", "BUSINESS_LOGIC"], "routes/webhooks/github, workers/pr.ts", "Duplicate delivery processed once; comment updated not duplicated")
t("T-GW-015", "Exports: JSON, SARIF 2.1.0 (schema-validated), PDF (PDFKit) + export menu", "GW", "DA-BE", "S9", "L", ["T-GW-006"],
  ["FR-EXP-01", "FR-EXP-02", "FR-EXP-03", "US-032", "US-033", "US-034", "ADR-0019", "BUSINESS_LOGIC", "API_RESPONSE_FORMAT"], "modules/exports/*", "SARIF validates; PDF renders")
t("T-WEB-017", "AI UI: streaming explain panel, consent dialog, AI labels, 👍/👎, fallback labels", "WEB", "DA-FE", "S9", "M", ["T-AI-004", "T-AI-005"],
  ["FR-AI-07", "FR-AI-08", "FR-AI-09", "GUARDRAILS", "FRONTEND_API_INTEGRATION"], "components/assist/*", "Labels on every AI and fallback output", "blocked")
t("T-AI-007", "EV-EXPLAIN, EV-INJ, EV-POLICY, EV-SECRETS suites + judge calibration", "AI", "DA-AI", "S9", "L", ["T-AI-004", "T-AI-005"],
  ["EVALUATION", "NFR-AI-04", "NFR-AI-06", "A-24"], "evals suites + report", "Gates evaluated; baselines recorded", "blocked")
t("T-AI-008", "AI observability: spans, metrics, ai_interactions, admin AI view", "AI", "DA-AI", "S9", "M", ["T-AI-004", "T-OBS-001"],
  ["FR-AI-12", "AI_OBSERVABILITY", "NFR-AI-08"], "assist telemetry + admin page", "No content in logs (capture test)", "blocked")
t("T-WEB-018", "Command palette and keyboard shortcuts", "WEB", "DA-FE", "S9", "S", ["T-WEB-009"],
  ["FR-UX-01", "FR-UX-02", "US-018", "US-037", "UI_UX_SPECIFICATION"], "components/command/*", "Shortcuts documented under ?")
t("T-GW-016", "Admin: queues/DLQ retry, users disable/quota, model metrics + pages", "GW", "DA-BE", "S9", "M", ["T-WRK-001", "T-GW-009"],
  ["FR-ADM-02", "FR-ADM-03", "FR-ADM-04", "US-039", "US-040", "AUTHORIZATION_RULES"], "routes/v1/admin/*", "Actions audited")
t("T-GW-017", "Account deletion purge job + danger-zone UI", "GW", "DA-BE", "S9", "M", ["T-WRK-001", "T-AUTH-001"],
  ["FR-AUTH-06", "NFR-PRIV-02", "US-003", "BUSINESS_LOGIC"], "workers/purge.ts + settings UI", "All data removed in test")
t("T-REL-002", "R2 release: deploy, smoke tests, release notes", "REL", "DA-INFRA", "S9", "M", ["T-INT-002", "T-GW-015", "T-GW-016", "T-GW-017", "T-WEB-013", "T-WEB-014", "T-WEB-015", "T-WEB-016"],
  ["SM-02", "SCOPE", "DEPLOYMENT", "ROLLBACK_PLAN"], "Tag v0.2.0", "Smoke tests pass in prod")

# ───────────────────────── S10 (hardening, beta) ─────────────────────────
t("T-OBS-002", "Production dashboards and alerts (platform; AI panels deferred, D-010)", "OBS", "DA-INFRA", "S10", "M", ["T-OBS-001"],
  ["NFR-OBS-03", "NFR-OBS-04", "LOGGING_MONITORING", "AI_OBSERVABILITY", "MODEL_DRIFT_MONITORING", "FAILURE_HANDLING"], "Dashboards + alert rules", "Test alert fires")
t("T-QA-005", "Full regression: E2E, cross-browser, final load tests vs. NFR targets", "QA", "DA-QA", "S10", "L", ["T-REL-002", "T-QA-004"],
  ["NFR-CMP-01", "NFR-PERF-01", "NFR-PERF-02", "SM-12", "ACCEPTANCE_CRITERIA", "E2E_TEST_PLAN", "PERFORMANCE_TEST_PLAN"], "Test report", "All release gates evaluated")
t("T-SEC-003", "Final security review: ZAP, Trivy, pip-audit, threat-model and AI guardrail review", "SEC", "DA-SEC", "S10", "M", ["T-REL-002"],
  ["SM-16", "NFR-SEC-13", "GUARDRAILS", "THREAT_MODEL", "SECURITY_TEST_PLAN", "PRIVACY_POLICY_REQUIREMENTS"], "Security report", "0 high/critical open")
t("T-DOC-001", "README, architecture overview, API docs, THIRD_PARTY_NOTICES, privacy page", "DOC", "DA-DOC", "S10", "M", ["T-REL-002"],
  ["NFR-MNT-05", "NFR-PRIV-05", "OQ-17", "SM-26", "PRIVACY_POLICY_REQUIREMENTS", "DATASET_LICENSES"], "README.md, docs site pages", "Reviewer can run demo in ≤ 5 min (SM-28)")
t("T-HUM-014", "Privacy notice / terms review; move Google consent screen to production", "HUM", "HU-OWNER", "S10", "H2", ["T-DOC-001"],
  ["OQ-17", "C-BUS-02", "C-BUS-06"], "Published privacy page", "Consent screen approved for production use")
t("T-MLD-008", "Model cards and final benchmark report", "MLD", "DA-ML", "S10", "S", ["T-HUM-008"],
  ["NFR-ML-07", "SM-06", "MODEL_EVALUATION", "MODEL_COMPARISON", "MODEL_REGISTRY", "MODEL_CARD", "MODEL_REGRESSION_TESTING"], "models/*/card.md", "Cards list data, metrics, limits")
t("T-REL-003", "Beta launch: invite 10–20 users, feedback survey, monitoring plan", "REL", "DA-LEAD", "S10", "S", ["T-QA-005", "T-SEC-003", "T-HUM-014"],
  ["A-05", "OQ-20", "SM-18"], "Beta plan + survey", "Beta live; survey link active")
t("T-HUM-015", "Recruit beta users; record demo video", "HUM", "HU-OWNER", "S10", "H4", ["T-REL-002"],
  ["A-05", "OQ-20", "SM-26"], "User list + video", "≥ 10 confirmed users; video published")

# ───────────────────────── S11–S12 (R3 AI) ─────────────────────────
t("T-AI-009", "ML /v1/verify-patch (parse, same unit, target resolved, no new serious, banned constructs, diff size)", "AI", "DA-ML", "S11", "L", ["T-MLS-005"],
  ["ADR-0031", "NFR-AI-05", "TOOL_DEFINITIONS"], "api/v1/verify_patch.py", "Banned-construct fixtures rejected", "blocked")
t("T-AI-010", "Agent runner + tool layer (scoped, strict schemas, caps, acceptance checks)", "AI", "DA-AI", "S11", "L", ["T-AI-002", "T-AI-005"],
  ["ADR-0032", "AGENT_DESIGN", "TOOL_DEFINITIONS"], "modules/assist/agents/*, tools/*", "Out-of-scope IDs blocked; caps enforced", "blocked")
t("T-AI-011", "AF-2 Fix Agent with Sonnet escalation + EV-FIX suite", "AI", "DA-AI", "S11", "L", ["T-AI-009", "T-AI-010"],
  ["FR-AI-02", "A-25", "AGENT_WORKFLOWS"], "agents/fix.ts + eval report", "Verified rate measured; forged verification rejected", "blocked")
t("T-WEB-019", "Fix UI: diff view, verification badge, copy patch", "WEB", "DA-FE", "S11", "M", ["T-AI-011", "T-WEB-017"],
  ["FR-AI-02", "FR-AI-08"], "components/assist/fix/*", "Never auto-applies", "blocked")
t("T-AI-012", "AF-3 Summary with number checks; PR comment integration", "AI", "DA-AI", "S11", "M", ["T-AI-002", "T-INT-002"],
  ["FR-AI-03", "HALLUCINATION_CONTROL"], "workflows/summary.ts", "0 unsupported numbers on EV-SUMMARY", "blocked")
t("T-AI-013", "AF-4 Triage Agent (assist queue) with deterministic fallback", "AI", "DA-AI", "S12", "L", ["T-AI-010", "T-WRK-001"],
  ["FR-AI-04", "AGENT_WORKFLOWS"], "agents/triage.ts", "Acceptance checks on cluster IDs/counts", "blocked")
t("T-AI-014", "AF-5 Ask CodeSentinel: router, chat agent, thread memory + chat UI", "AI", "DA-AI", "S12", "L", ["T-AI-010"],
  ["FR-AI-05", "MEMORY_DESIGN", "EVALUATION"], "agents/chat.ts + UI", "EV-CHAT and EV-INJ gates", "blocked")
t("T-AI-015", "AF-6 Lessons batch generation + admin review UI", "AI", "DA-AI", "S12", "M", ["T-AI-002", "T-KB-001"],
  ["FR-AI-06", "GUARDRAILS"], "jobs/lessons.ts + admin review", "Unreviewed lessons never shown", "blocked")
t("T-HUM-016", "Review and publish lessons", "HUM", "HU-OWNER", "S12", "H2", ["T-AI-015"],
  ["FR-AI-06"], "Published lessons", "Each lesson approved", "blocked")
t("T-AI-016", "Similar-code search (FR-SRCH) on code_units with voyage-code-4", "AI", "DA-AI", "S12", "M", ["T-KB-002", "T-AI-003"],
  ["FR-SRCH-01", "FR-SRCH-02", "FR-ML-12", "ADR-0029"], "routes/v1/search/similar + UI", "Never returns other users' units (test)", "blocked")
t("T-REL-004", "R3 release", "REL", "DA-INFRA", "S12", "S", ["T-REL-003"],
  ["SCOPE", "DEPLOYMENT"], "Tag v0.3.0", "Smoke passes (AI gates deferred with the AI track, D-010)")

# Epic → (name, goal, task ids). Every task must belong to exactly one epic (validated).
EPICS = {
    "EP-00": ("Planning", "Requirements, architecture, AI design and delivery plan",
              ["T-PLN-001", "T-PLN-002", "T-PLN-003", "T-PLN-004"]),
    "EP-01": ("Platform foundations", "Monorepo, skeletons, contracts, data access, CI/CD, observability, hosting",
              ["T-INF-001", "T-INF-002", "T-CON-001", "T-GW-001", "T-MLS-001", "T-WEB-001", "T-INF-003", "T-INF-004",
               "T-INF-005", "T-INF-006", "T-INF-007", "T-INF-008", "T-INF-009", "T-INF-010", "T-INF-011", "T-DB-001", "T-DB-002", "T-DB-003", "T-OBS-001", "T-QA-001"]),
    "EP-02": ("Identity & access", "Google sign-in, sessions, Gateway JWTs, roles, bans",
              ["T-AUTH-001", "T-AUTH-002", "T-AUTH-003", "T-AUTH-004", "T-AUTH-005", "T-AUTH-006", "T-AUTH-007", "T-DB-004", "T-DOC-003", "T-GW-002"]),
    "EP-03": ("Detection models", "Datasets, features, training, calibration, ONNX, benchmarks, model cards",
              ["T-MLD-001", "T-MLD-002", "T-MLD-003", "T-MLD-004", "T-MLD-005", "T-MLD-006", "T-MLD-007", "T-MLD-008", "T-MLD-009"]),
    "EP-04": ("Analysis engine", "Parsing, rules, rule docs, inference runners, analyze and batch APIs, performance",
              ["T-MLS-002", "T-MLS-003", "T-RUL-001", "T-RUL-002", "T-MLS-004", "T-MLS-005", "T-MLS-006", "T-MLS-007", "T-MLS-009", "T-MLS-010", "T-MLS-011", "T-RUL-003"]),
    "EP-05": ("Snippet analysis experience", "Gateway orchestration, limits, results and model views, guest mode",
              ["T-GW-003", "T-GW-004", "T-GW-005", "T-GW-006", "T-GW-018", "T-WEB-002", "T-WEB-003", "T-WEB-004", "T-WEB-005",
               "T-WEB-006", "T-WEB-007", "T-WEB-008", "T-WEB-012"]),
    "EP-06": ("History, memory & dashboard", "Preferences, trends, unified dashboard, feedback, insights, diffs",
              ["T-GW-007", "T-GW-008", "T-WEB-009", "T-WEB-010", "T-WEB-011", "T-GW-013", "T-WEB-016", "T-GW-014", "T-WEB-018"]),
    "EP-07": ("Async scanning & GitHub", "Queues, uploads, live progress, repo scans, heatmap, PR bot",
              ["T-WRK-001", "T-GW-010", "T-WRK-002", "T-GW-011", "T-WEB-013", "T-INT-001", "T-WRK-003", "T-WEB-014", "T-INT-002"]),
    "EP-08": ("Explainability & exports", "SHAP and IG explanations, exports",
              ["T-MLS-008", "T-GW-012", "T-WEB-015", "T-GW-015"]),
    "EP-09": ("AI assistance", "KB, retrieval, LLM client, explain, guardrails, budgets, evals, agents, R3 AI features",
              ["T-KB-001", "T-KB-002", "T-AI-001", "T-AI-002", "T-AI-003", "T-AI-004", "T-AI-005", "T-AI-006", "T-AI-007",
               "T-AI-008", "T-WEB-017", "T-AI-009", "T-AI-010", "T-AI-011", "T-WEB-019", "T-AI-012", "T-AI-013",
               "T-AI-014", "T-AI-015", "T-AI-016"]),
    "EP-10": ("Admin & account", "Admin console, account deletion",
              ["T-GW-009", "T-GW-016", "T-GW-017"]),
    "EP-11": ("Quality, security & release", "Tests, security reviews, observability, docs, releases, beta",
              ["T-SEC-001", "T-QA-002", "T-QA-003", "T-SEC-002", "T-REL-001", "T-QA-004", "T-REL-002", "T-OBS-002",
               "T-QA-005", "T-SEC-003", "T-DOC-001", "T-DOC-002", "T-REL-003", "T-REL-004"]),
    "EP-12": ("Owner decisions & accounts", "Human-only steps: accounts, secrets, approvals, GPU runs, beta, reviews",
              ["T-HUM-001", "T-HUM-002", "T-HUM-003", "T-HUM-004", "T-HUM-005", "T-HUM-006", "T-HUM-007", "T-HUM-008",
               "T-HUM-009", "T-HUM-010", "T-HUM-011", "T-HUM-012", "T-HUM-013", "T-HUM-014", "T-HUM-015", "T-HUM-016"]),
}
