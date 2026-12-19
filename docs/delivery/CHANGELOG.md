# Changelog: CodeSentinel AI

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and releases use [Semantic Versioning](https://semver.org/) (`0.x` until the beta is complete).

| Field | Value |
|---|---|
| Document ID | DEL-11 |
| Owner | DA-LEAD (entries) · Manav Sharma (release approval) |
| Related | [PROGRESS](PROGRESS.md) · [DECISIONS](DECISIONS.md) · [IMPLEMENTATION_PLAN §6](IMPLEMENTATION_PLAN.md) |

**Rules**
- Every PR with a user-visible, API, data-model or configuration change adds a line under **Unreleased** in the right group, ending with the task ID.
- Groups: **Added**, **Changed**, **Deprecated**, **Removed**, **Fixed**, **Security**, plus **Docs** and **Models/AI** for this project.
- At each release, DA-LEAD moves *Unreleased* into a versioned section with the date and release tag.
- No secrets, user data or internal URLs in entries.

Planned versions: `0.1.0` R1 (S6) · `0.2.0` R2 (S9) · `0.2.x` beta fixes (S10) · `0.3.0` R3 (S12).

---

## [Unreleased]

### Added
- Monorepo scaffold: pnpm workspaces with a version catalog, Turborepo, shared ESLint/TypeScript/Prettier config (`packages/config`), and root scripts `lint`, `typecheck`, `test`, `test:int`, `test:contract`, `e2e`, `e2e:smoke`, `format` (T-INF-001)
- Python 3.13 toolchain for `apps/ml` and `ml-research` with uv lockfiles, Ruff, strict mypy and pytest; `ml-research` uses `apps/ml` as an editable path dependency (T-INF-002)
- Dataset acquisition scripts for Devign and Big-Vul (`ml-research/data/download_*.py`): licence gate, sha256 verification, 1 GiB size guard; both sources stay unapproved until T-HUM-004 (T-MLD-001)
- API contracts package `contracts`: OpenAPI 3.1 `gateway.yaml` (error envelope, `/me`, `/config`, health, version) and `ml.yaml` (health, `/v1/models`, `/v1/analyze`), generated TypeScript types and a response-validation harness for contract tests (T-CON-001)
- ML service skeleton (`apps/ml`): FastAPI app with `/healthz`, `/readyz` (503 `no_model_set` until a model set loads), service-JWT verification on every `/v1` route (401 `UNAUTHENTICATED` on any failure, key rotation supported), the shared error envelope, request IDs and structured JSON logs with redaction; `ml.yaml` gains `NOT_FOUND` and the JWT-protected `GET /v1/openapi.json` (T-MLS-001)
- Gateway skeleton (`apps/gateway`, Express 5): validated configuration that refuses to boot on invalid env, `GET /healthz`, `/readyz` (Mongo/Redis/ML status) and `/version`, request IDs, the shared error envelope and catalogue, security headers and Web-only CORS, structured JSON logs with redaction, graceful shutdown; `gateway.yaml` documents `X-Request-Id` and `Cache-Control: no-store` response headers (T-GW-001)
- CI workflow (`.github/workflows/ci.yml`) with the checks `static`, `contracts`, `unit`, `integration`, `golden-ml` and `ownership` on every pull request and push to `main`: `turbo --affected` and path filters on PRs, OpenAPI breaking-change gate (oasdiff), task-lane ownership check, actions pinned by SHA with read-only permissions (T-INF-004)
- Web skeleton (`apps/web`): Next.js 16 App Router, Tailwind 4, shadcn-style Button, theme provider and toggle (`data-theme`, System/Light/Dark), placeholder token showcase; `packages/ui-tokens` with light and dark CSS tokens and contrast tests (T-WEB-001)
- Local Docker Compose stack (`infra/docker-compose.yml`): web, gateway, ml, mongo (replica set), redis, optional otel-collector; Dockerfiles for gateway, ml and web (non-root, health checks, pinned versions); `infra/scripts/init-env.sh` and `infra/scripts/smoke.sh` (fresh-clone check) (T-INF-003)

- Web: Better Auth 1.7.30 sign-in with Google (`/api/auth/*`): sessions in MongoDB and Redis (7 days idle, refreshed daily), `cs` session cookie (HttpOnly, SameSite=Lax, Secure over HTTPS), Google tokens not stored, relative-path return-to only; new Web variables `PUBLIC_WEB_URL`, `BETTER_AUTH_SECRET`, `MONGODB_URI`, `MONGODB_DB`, `REDIS_URL`, `REDIS_KEY_ENV`, `AUTH_TEST_MODE`, `AUTH_TEST_IDP_URL` (T-AUTH-001)
- Gateway: route registry (`src/http/routes/registry.ts`) with access classes, feature flags, strict query validation and a rate-limit hook; `GET /api/v1/me` (profile, role, limits, preferences; the first call creates default preferences) and `GET /api/v1/config` (flags, limits, languages; open to guests); new variables `FLAGS`, `SNIPPET_MAX_LINES`, `SNIPPET_MAX_BYTES`, `UPLOAD_MAX_FILES`, `UPLOAD_MAX_ZIP_BYTES` (T-GW-002)
- Web: BFF proxy `/api/bff/*` with a strict allow-list, server-side Gateway JWT (never sent to the browser), Origin check on unsafe methods, 256 KB body cap, timeouts and one `TOKEN_EXPIRED` retry; typed Gateway client (`lib/gateway.ts`, types from `contracts`) and server transport; new variable `GATEWAY_URL` (T-WEB-004)
- Web: sign-in pages and route protection: `proxy.ts` sends app pages without a session cookie to `/login?next=…`, `/login` page (Google sign-in, readable `?error=` messages, safe return-to, signed-in users redirected), sign-in and sign-out buttons (T-AUTH-004)
- ML preprocessing pipeline (`apps/ml/app/pipeline`): sanitize, language detection (hint, extension, byte-coverage score with marker tie-break), tree-sitter parsing with a 2 s cancel budget, and iterative unit segmentation for C, C++, Python and JavaScript; grammars are four pinned PyPI wheels, no runtime download (T-MLS-002)
- Dataset dedup and split pipeline (`ml-research/data/prepare.py`): checksum and licence gate, exact and MinHash near-duplicate removal, label-conflict drop, leakage assertion (no Big-Vul training unit duplicates a Devign valid/test unit), Devign official-split overlap reported not removed; token normalization and `unit_hash` in `apps/ml/app/pipeline/normalize.py`; Devign approved at a pinned revision with recorded checksums; first report `data-2026.12.1` (S-A); Big-Vul stays deferred (D-013) (T-MLD-002)
- Feature extractor FEATURE_SPEC v1 (`apps/ml/app/pipeline/features/`): the 49 tree-model features in one frozen order (`v1.json`, `api_lists.v1.json`), shared by training and serving, deterministic float32 rows with a digest, tree-sitter-only complexity and nesting, per-language masks, deadline and no-code-in-errors guarantees; `numpy` added to the ML runtime (T-MLD-003)
- Unit segmentation reads macro-wrapped (`MACRO(name) { ... }`) and type-less (`name(args) { ... }`) C/C++ headers as units; Devign UNSEGMENTED rows 1,439 → 782 of 27,318 (new report `data-2026.12.2`) (T-MLS-010)
- Feature extraction: C/C++ header-pair units (`name(args) { ... }`, T-MLS-010) now get `n_params` from the header's argument list and `n_early_returns` judged against their block, as for ordinary functions; owner-approved v1 correction before any model is trained (T-MLS-011)
- Fast rules engine (`apps/ml/app/pipeline/rules/`, pack `2026.12`): tree-sitter queries plus small named predicates, 60 own rules (C 20, C++ 1, Python 20, JavaScript 19) with CWE, severity and remediation, `unit_id` attachment, hit caps, a typed `TIMEOUT` error and no code in logs; rule confidence is an unmeasured prior (0.60) until T-MLD-009 (T-MLS-003)
- Web: `pnpm --filter web admin:grant --email ... [--revoke]` grants or revokes the admin role from the command line (unknown email refused, last admin protected, `--yes` for preview, staging and prod); the role shows in the user's next Gateway JWT (T-AUTH-006).
- Web: migration `0001_identity_indexes` (`pnpm --filter web migrate`, also run by `pnpm migrate`) adds the TTL indexes on `session.expiresAt` and `verification.expiresAt` and the unique `{providerId, accountId}` on `account`; expired sessions and OAuth state are now removed by MongoDB, and a duplicate account link is rejected (T-DB-004).
- Language detection: C code that uses C++ keywords as names (`int new = 1;`, `return delete(p);`) is no longer read as C++ (T-MLS-009).
- CodeBERT fine-tuning (`ml-research`): `data/tokens.py` writes the train and valid token files from the serving model text (`app/pipeline/tokenize.py`, data version 2026.12.5), `train/codebert.py` fine-tunes with exact resume and safetensors outputs, and `notebooks/codebert_finetune.ipynb` runs it on a free GPU (T-MLD-005)
- Tree-model training (`ml-research`): `data/features.py` writes the FEATURE_SPEC v1 feature matrices through the serving path with counted exclusions (data version 2026.12.3), and `train/trees.py` tunes XGBoost and Gradient Boosting with Optuna and grouped cross-validation, tracked in a local MLflow store (T-MLD-004)

### Changed
- Gateway: MongoDB connection (Mongoose 9, fail fast at boot, reconnects while running), `mongo` readiness check, Mongo errors map to `DEPENDENCY_UNAVAILABLE`; migration runner with checksums and a lock (`pnpm migrate`, `migrate:status`, `migrate:new`, `migrate:down`); migration 0001 creates `preferences` and `user_limits` with validators and unique `userId` indexes; new variables `MONGODB_URI` (required, no database name), `MONGODB_DB`, `MONGODB_SERVER_SELECTION_TIMEOUT_MS`, `MONGODB_MIGRATE_URI`; Compose `MONGODB_URI` no longer names a database; new `docs/data/DATABASE_USERS.md` and the `cs_migrate` user (T-DB-001)
- Gateway: Redis connections (ioredis 6: `cmd`, `pub`, `sub`; fail fast at boot, reconnect while running), `redis` readiness check, typed key builders for the whole REDIS_DESIGN §4 catalogue with a TTL on every non-queue key, `SET … EX` and `MULTI … EXPIRE` helpers, a lint rule against `cs:` literals; `/readyz` is 200 once Mongo and Redis answer; new variables `REDIS_URL` (required, `rediss://` in staging and prod), `REDIS_KEY_ENV`, `REDIS_CONNECT_TIMEOUT_MS`; a deliberate shutdown is no longer logged as `mongo_disconnected` (T-DB-002)
- Gateway: user-JWT verification (`jose`, EdDSA pinned, issuer, audience, lifetime ≤ 5 min), `requireUser` middleware and a Redis denylist for disabled users; Web: Better Auth JWT plugin publishing `/api/auth/jwks` with server-side minting only (`/api/auth/token` is disabled); new variables `JWKS_URL`, `JWT_AUDIENCE_GATEWAY` (T-AUTH-002)
- Gateway: `requireAdmin` (403 `FORBIDDEN` for a non-admin), the disabled-user denylist rebuilt from `user_limits.disabled` before the API listens, and `disable` and `enable` services that keep MongoDB and Redis in step, so a disabled user gets 403 on the very next request; Web: Better Auth admin plugin for the `role` and `banned` user fields, a banned user is sent to `/login?error=account_disabled` and gets no session (T-AUTH-003)

### Security
- CI job `security-fast`: Gitleaks 8.30.1 over the full git history, `pnpm audit` and `pip-audit` (apps/ml, ml-research) gated on high or critical advisories through `tools/security/audit_gate.py`, time-limited ignores in `security/exceptions.yaml`; root `SECURITY.md` with private vulnerability reporting (T-SEC-001)
- Web: every HTTP endpoint of the Better Auth admin plugin is switched off (role grants and impersonation are not reachable from a browser, even for an admin) and a test fails if an upgrade adds an endpoint that is not on the list (T-AUTH-003)

### Docs
- Licence decisions (D-013): own rules, Bandit and the Semgrep engine for the deep tier; Semgrep registry rules not allowed; Devign approved for computational use; Big-Vul deferred (Devign-only); ADR-0012 accepted (T-HUM-004)
- Licence memo `ml-research/LICENCE_MEMO.md` (Proposed): Semgrep registry rules not allowed in the hosted tool, Bandit and the Semgrep engine allowed, own rules as the rule source; Devign (C-UDA) and Big-Vul terms with allowed use and residual risk, for owner approval in T-HUM-004 (T-RUL-001)
- Hosting decided: Render free (Singapore) with a lite hosted ML profile and the full ensemble local; ADR-0021 *Accepted, pending the memory gate*, D-012, OQ-09 decided; ML memory figures unified across ADR-0021, INTEGRATIONS §6, DOCKER_ARCHITECTURE and ML_ARCHITECTURE; SECURITY §6 records the public, JWT-protected hosted ML endpoint (T-HUM-003)
- PRD with feature catalogue F-01 – F-20 and acceptance criteria per feature and release (`docs/requirements/PRD.md`, `ACCEPTANCE_CRITERIA.md`).
- Service boundaries, inter-service API contracts and Redis design (`docs/architecture/`).
- ML specifications: models and FEATURE_SPEC v1, datasets, training and evaluation methodology (`docs/ml/`).
- Testing strategy (`docs/delivery/TESTING_STRATEGY.md`) and global agent rules (`AGENTS.md`).
- New open question OQ-29 (Python/JS model findings).
- Frontend specifications (`docs/frontend/`): architecture, UI/UX, components, state, API integration, routing, responsive design; open question OQ-30 (AI stream transport).
- Database and memory documentation (`docs/data/`), code-analysis module (`docs/analysis/`), and multi-agent files AGENT_ROLES, CODE_OWNERSHIP, MERGE_STRATEGY; `tools/delivery/ownership.yaml` + `check_ownership.py`.
- ML service specifications (`docs/ml/`): architecture, model registry, CodeBERT/XGBoost/Gradient Boosting specifications, feature engineering, data preprocessing, training pipeline, serving, versioning, inference pipeline, model comparison framework. `ML_MODEL_SPECIFICATION` slimmed to an overview with pointers.
- Backend specifications (`docs/backend/`): architecture, endpoint implementation map, business rules, authentication flow, authorization rules, service communication, request validation, response format.
- Testing plans (`docs/testing/`): unit, integration, E2E, API, auth, security, performance, ML and model-regression testing.
- Security documents (`docs/security/`): threat model T1–T32, untrusted-code handling, code-execution sandbox (execution not supported), rate limiting (now authoritative), secret detection catalogue, dependency security, audit logging, privacy policy requirements.
- Operations documents (`docs/operations/`): deployment, Docker architecture, CI/CD pipeline (now authoritative for required checks), environment configuration, failure-handling runbooks, backup and recovery, rollback plan.
- ML: model card for the deployed ensemble, drift monitoring, dataset/model licence register.
- Claude Code kit: `CLAUDE.md`, `.claude/` (settings with permissions and format hook, path-scoped rules, skills `/next-task` `/start-task` `/verify` `/review` `/finish-task` `/pause-task` `/owner-task`, code and security reviewer subagents), `tools/delivery/next_task.py`, `tools/delivery/task_status.py`, `tools/dev/verify.sh`, `.gitignore`.
- Hosting spike report (`docs/delivery/spikes/T-INF-005-hosting.md`): ML container with a dummy 150 MB model measured under constrained local Docker profiles, on Render free and on Railway's trial, compared on the ADR-0021 criteria, with options for T-HUM-003; spike-only tooling in `infra/spikes/ml-host/` (T-INF-005)

### Changed
- Data: new `scan_units` collection (per-unit model outputs and metrics); `scans.ensembleConfig`; `issues.minPolicy`, `kind`, `engine`; new endpoint `DELETE /account/stored-code` (#45).
- Analysis: quality findings (`kind: quality`) are excluded from risk scores and rule-signal features.
- ML: new error code `ML_OVERLOADED` (503); ML emits candidate model findings down to the Recall threshold with `min_policy`; `/v1/embed` deprecated in favour of `/v1/embed/text` + voyage-code-4; model-finding fingerprints use a fixed category.
- Non-admins opening `/admin/**` now get a 403 page (was 404) to match FR-AUTH-05.
- Rate limits split into tiers (reads 120/min, writes 30/min); proposed under OQ-08.
- Audit log actions extended (stored-code deletion, GitHub install/uninstall, AI consent, role change, model-set deploy/rollback, flag change); `targetType` adds `installation`.
- New operational endpoint `GET /version`; new ops flags `maintenance`, `statusBanner`; new metrics `ml_agreement_total`, `ml_model_skipped_total`, `drift_psi`, `feedback_fp_share`, `ip_blocks_active`; new alert row `JwksFetchFailing`.
- Beacon limit unified at 20/min per IP (SECURITY said 10/min); backup retention stated as 28 days everywhere (SECURITY said 30).

### Added
- *(no code yet; implementation starts in S1 on 2026-12-21)*

---

## [0.0.0] Planning baseline (2026-12-16)

### Docs
- **Phase 1 requirements** (`docs/requirements/`): project brief, scope (R1/R2/R3, out-of-scope list), 5 personas + 2 anti-personas, 45 user stories with acceptance criteria, 16 use cases, 89 functional and 89 non-functional requirements, constraints, glossary, success metrics, assumptions, open questions. [T-PLN-001]
- **Phase 2 architecture** (`docs/architecture/`): architecture, tech stack with versions checked against npm/PyPI, system design, database schema, API specification, data flow, authentication, security (STRIDE), error handling, logging/monitoring, scalability, integrations, dependencies, design system (contrast- and CVD-validated colours), ADR-0001–0026. [T-PLN-002]
- **Phase 3 AI design** (`docs/ai/`): 20 documents covering the LLM assistance layer: model choice, prompts, RAG, embeddings, vector search, chunking, retrieval, agents, tools, workflows, memory, guardrails, evaluation, hallucination control, cost, fallback, AI observability. ADR-0027–0035. [T-PLN-003]
- **Phase 4 delivery** (`docs/delivery/`, `tools/delivery/`): implementation plan, 127-task inventory, epics and subtask breakdowns, dependency graphs with computed critical path, 12-sprint plan, agent roster and permissions, task template and dispatch prompt, progress, blockers, handoff protocol, decisions log, `tasks.json`. [T-PLN-004]

### Changed
- Auth library: **Better Auth** replaces the Auth.js plan (ADR-0006); `POST /auth/sync` removed. [T-PLN-002]
- TypeScript pinned to 6.0.x until lint tooling supports 7.x (ADR-0026). [T-PLN-002]
- Similar-code search uses Voyage `voyage-code-4` embeddings instead of CodeBERT vectors; corpus and user embeddings merged into `code_units` to fit the free-tier 3-index limit (ADR-0029, ADR-0030). [T-PLN-003]
- FR-OPT-01 superseded by FR-AI-02 (verified fixes). [T-PLN-003]
- Proposed: AI explanations + AI safety requirements move to R2; semantic search moves to R3 (OQ-24, pending owner decision T-HUM-011). [T-PLN-003]

---

## Release Section Template

```markdown
## [0.1.0] R1 MVP (2027-01-31)

### Added
- Snippet analysis with rules + CodeBERT/XGBoost/Gradient Boosting ensemble (FR-ANL-05) [T-GW-005, T-MLS-005]
### Models/AI
- Model set 2027.01.0: … (benchmark report link)
### Security
- …
### Known issues
- …
```
