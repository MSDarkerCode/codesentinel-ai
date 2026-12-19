# Decisions Log: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DEL-12 |
| Owner | Manav Sharma (decides) · DA-LEAD (records) |
| Last updated | 2026-12-17 |
| Related | [ADR index](../architecture/ADR/README.md) · [OPEN_QUESTIONS](../requirements/OPEN_QUESTIONS.md) · [BLOCKERS](BLOCKERS.md) · [CHANGELOG](CHANGELOG.md) |

---

## 1. What Goes Where

| Kind of decision | Record in | Examples |
|---|---|---|
| **Architecture**: hard to reverse, affects structure or several services | **ADR** (`docs/architecture/ADR/`) | Auth library, queue technology, embedding model |
| **Requirement answers**: resolves an open question about scope or behaviour | `OPEN_QUESTIONS` decision log **and** a D-entry here | OQ-24 AI scope, OQ-01 budget |
| **Project / process**: how we work, planning, releases, go/no-go | **D-entry here** | Sprint length, WIP limits, release approvals |
| **Small implementation choices** inside one task | Handoff note of that task | Naming, helper structure |

Anything an agent decides that changes a documented behaviour must become a *Proposed* ADR or a D-entry for the owner to accept. Agents never self-approve.

---

## 2. Decision Entry Template

```markdown
### D-0xx: <decision title>
- **Date:** YYYY-MM-DD · **Decider:** HU-OWNER · **Status:** Proposed | Accepted | Superseded by D-0yy
- **Context:** <1–3 sentences>
- **Decision:** <what we will do>
- **Alternatives:** <options considered>
- **Consequences:** <impact on tasks, schedule, cost, docs>
- **Links:** <ADR / OQ / task IDs / PR>
```

---

## 3. Project Decisions

### D-001: Documentation-first delivery in four phases
- **Date:** 2026-12-16 · **Decider:** HU-OWNER · **Status:** Accepted
- **Context:** A solo owner directing multiple AI coding agents needs a shared, written specification.
- **Decision:** Complete requirements (Phase 1), architecture (Phase 2), AI design (Phase 3) and delivery plan (Phase 4) before implementation; docs are the spec (IP-9).
- **Consequences:** Implementation starts S1 (2026-12-21); behaviour changes must update docs in the same PR.
- **Links:** T-PLN-001–004

### D-002: One-week sprints, S1–S12, with milestones M0–M7
- **Date:** 2026-12-16 · **Decider:** HU-OWNER · **Status:** Accepted
- **Context:** Agents work fast; short feedback loops catch drift early.
- **Decision:** Monday–Sunday sprints from 2026-12-21; releases R1 (S6), R2 (S9), beta (S10), R3 (S12).
- **Alternatives:** Two-week sprints (slower feedback).
- **Consequences:** Weekly planning/review overhead (~1 h) for the owner.
- **Links:** [SPRINT_PLAN](SPRINT_PLAN.md)

### D-003: Agent roster of nine development roles plus the human owner
- **Date:** 2026-12-16 · **Decider:** HU-OWNER · **Status:** Accepted
- **Decision:** Roles DA-LEAD, DA-INFRA, DA-FE, DA-BE, DA-ML, DA-AI, DA-QA, DA-SEC, DA-DOC with path ownership and permissions in [AGENT_ASSIGNMENTS](AGENT_ASSIGNMENTS.md); ≤ 2 instances per role, WIP ≤ 2 per instance.
- **Consequences:** Owner review time is the bottleneck (≤ 20 h/week, A-21); generator warns on overload.

### D-004: Single source of truth for tasks with generated docs
- **Date:** 2026-12-16 · **Decider:** HU-OWNER · **Status:** Accepted
- **Decision:** Tasks live in `tools/delivery/tasks_data.py`; `build_delivery.py` validates and regenerates TASKS, TASK_DEPENDENCIES, SPRINT_PLAN, AGENT_ASSIGNMENTS, PROGRESS, TASK_BREAKDOWN (epics) and `tasks.json`; CI runs `--check`.
- **Alternatives:** GitHub Projects only (no validation of dependencies/capacity); hand-maintained tables (drift).
- **Consequences:** Task changes are code-reviewed like code.

### D-005: Human-only actions are explicit owner tasks
- **Date:** 2026-12-16 · **Decider:** HU-OWNER · **Status:** Accepted
- **Decision:** Accounts, secrets, payments/credits, licence approvals, GPU training runs, ADR acceptance, scope changes and release go/no-go are `T-HUM-*` tasks; agents never perform them.
- **Consequences:** 16 owner tasks (≈ 29 h) scheduled; several on the critical path, so they are done early in their sprint.

### D-006: Contract-first parallel development with mocks
- **Date:** 2026-12-16 · **Decider:** HU-OWNER · **Status:** Accepted
- **Decision:** API contracts (OpenAPI) merge before implementations; consumers build against MSW mocks / fake ML client.
- **Consequences:** T-CON-001 sits early on the critical path; contract changes need multi-role review.

### D-007: Plan assumes OQ-24 accepted (AI explanations in R2)
- **Date:** 2026-12-16 · **Decider:** HU-OWNER · **Status:** Proposed (confirm at T-HUM-011, start of S7)
- **Context:** Phase 3 recommends promoting FR-AI-01 and FR-AI-07–11 to R2, moving semantic search to R3.
- **Decision:** S8–S9 schedule AI explain, guardrails, budgets and evals; semantic search (T-AI-016) in S12.
- **Consequences if rejected:** AI tasks move to S11–S12; S8–S9 used for hardening ([IMPLEMENTATION_PLAN §9](IMPLEMENTATION_PLAN.md)).
- **Links:** OQ-24, ADR-0027

### D-008: Branching, commits and merge policy
- **Date:** 2026-12-16 · **Decider:** HU-OWNER · **Status:** Accepted
- **Decision:** `task/<ID>-<slug>` branches; Conventional Commits with task IDs; squash-merge after CI + DA-LEAD review + owner approval (owner may delegate S-size reviews to DA-LEAD); `main` protected.
- **Links:** [IMPLEMENTATION_PLAN §6](IMPLEMENTATION_PLAN.md)

### D-009: Single GitHub identity, branch protection and initial accounts
- **Date:** 2026-12-17 · **Decider:** HU-OWNER · **Status:** Accepted
- **Context:** T-HUM-001 planned a separate bot identity for agents. GitHub does not let a PR's author approve it, so the required approval in MERGE_STRATEGY §8 only works with two identities.
- **Decision:** No bot account; the owner (`MSDarkerCode`) is the only committer and agents act through the owner's `gh` login. Branch protection on `main` (classic rule, verified with `gh` 2026-12-17): PR required with **0** approvals, status checks required and up to date (list empty until T-INF-004), linear history, admin bypass disallowed, no force pushes or deletions. Repo is public; squash merge only; head branches auto-deleted. Accounts created and recorded in the owner's vault: MongoDB Atlas (org `Manav`, project `codesentinel`, no cluster), Vercel Hobby (repo not imported). Redis provider deferred to T-HUM-003.
- **Alternatives:** Machine-user bot with Write role and 1 required owner approval (rejected: extra account and token to manage for a sole developer).
- **Consequences:** "Agents never merge" and "never push to `main`" are enforced by agent rules plus the no-bypass protection, not by a separate identity; owner review = owner merge. Atlas cluster and Redis database are created once the host region is chosen (T-HUM-003, T-INF-007). Required checks must be added to the rule after T-INF-004 lands.
- **Links:** T-HUM-001 · [MERGE_STRATEGY §8](MERGE_STRATEGY.md) · ADR-0021 · T-HUM-003 · T-INF-004

### D-010: ₹0 budget, no card on any provider, AI spend cap USD 0
- **Date:** 2026-12-17 · **Decider:** HU-OWNER · **Status:** Accepted
- **Context:** OQ-01 left the monthly ceiling open (₹0 target, ₹1,000 planning ceiling); NFR-AI-03 planned ≤ USD 8/month for LLM features.
- **Decision:** Budget is **₹0 per month**: free tiers only, no paid upgrades, no card saved on any provider. A provider that asks for a card, even for its free tier, is **not allowed**. AI spend cap is **USD 0**: LLM features (AI explanations, fix agent, chat, summaries) stay switched off and the app uses the deterministic fallbacks already specified. T-HUM-013 (Anthropic API key) is skipped unless this decision is revisited.
- **Alternatives:** ₹1,000/month ceiling with a USD 8 AI cap (OQ-01 option b, the earlier recommendation); a higher ceiling for a launch window (option c).
- **Consequences:** "Requires no card" becomes a hard criterion for the hosting spike (T-INF-005) and host choice (T-HUM-003), and for the Redis provider; the ML service's RAM needs must fit a no-card free tier. Free-tier exhaustion is handled by reducing usage (TTLs, retention, quotas), never by paying (SCALABILITY §7 step 1 and A-13's fallback no longer apply). The AI track (T-HUM-013 and its 28 downstream tasks) is paused; how the task graph is re-planned is open. Requirement docs (OQ-01, C-BUD-01, NFR-AI-03, PRD, A-13) and SCALABILITY / ADR-0021 still quote ₹1,000 or USD 8 and need owner edits (drafts in the T-HUM-002 handoff note).
- **Plan change (same date, owner):** The AI track is **deferred, not dropped**: T-KB-*, T-AI-*, T-WEB-017, T-WEB-019, T-HUM-013 and T-HUM-016 are `blocked` under [B-008](BLOCKERS.md). Embeddings and similar-code search are deferred with them; if re-enabled, embeddings use the local voyage-4-nano model (no account, no card). Non-AI tasks no longer wait on the AI track: T-REL-002 dropped T-WEB-017, T-AI-006, T-AI-007; T-OBS-002 dropped T-AI-008 (AI panels deferred); T-REL-004 (R3) now depends on T-REL-003 only, so R3 ships the post-beta state without AI features. T-HUM-011 is answered by this decision (OQ-24: AI off) and marked done; its OQ-26 (KB licences) moves to T-HUM-013. Milestones M4 and M7 still describe AI features and are not reachable until D-010 changes.
- **Links:** T-HUM-002 · OQ-01 · C-BUD-01 · NFR-AI-03 · FR-AI-10 · [AI_COST_OPTIMIZATION §1](../ai/AI_COST_OPTIMIZATION.md) · T-HUM-013


### D-011: Google OAuth: one Cloud project, three clients, consent screen in Testing
- **Date:** 2026-12-17 · **Decider:** HU-OWNER · **Status:** Accepted
- **Context:** AUTHENTICATION §2 requires one OAuth client per environment; staging and prod have no web addresses yet, and D-010 rules out paid domains and card-gated providers.
- **Decision:** Google Cloud project `codesentinelai` (no billing account, no card). Consent screen: status Testing, user type External, 1 test user (owner), scopes `openid`, `userinfo.email`, `userinfo.profile` only. Web application clients `codesentinel-dev` (origin `http://localhost:3000`, redirect `http://localhost:3000/api/auth/callback/google`), `codesentinel-staging` and `codesentinel-prod` (no URIs yet). Credentials in the owner's vault; dev values in the git-ignored `apps/web/.env.local`.
- **Alternatives:** Separate Cloud projects for prod and non-prod (independent consent-screen status; more setup for no benefit with basic scopes).
- **Consequences:** Staging/prod redirect URIs and JavaScript origins are added once their addresses exist (T-INF-007, R1); with D-010 these are likely free platform subdomains, which also host the homepage and privacy page required for Production status (OQ-17, T-HUM-014). While in Testing, only listed test users can sign in, so beta users must be added (T-HUM-015). "Dev sign-in possible" is demonstrated in T-AUTH-001, the first task with sign-in code.
- **Links:** T-HUM-005 · AUTHENTICATION §2 · C-BUS-02 · A-16 · B-002 · T-AUTH-001

### D-012: Host: Render free (Singapore); hosted ML runs a lite profile, full ensemble runs locally
- **Date:** 2026-12-17 · **Decider:** HU-OWNER · **Status:** Accepted (ADR-0021 is *Accepted, pending the memory gate*)
- **Context:** Spike T-INF-005 found no ₹0, no-card host with ≥ 2–4 GB RAM or inbound private networking. Render free offers 0.1 CPU / 512 MiB and cannot receive private-network traffic.
- **Decision:** Option A. Gateway and ML run as Render free web services in Singapore; Web stays on Vercel. Hosted ML is a **lite** profile (XGBoost + Gradient Boosting + rules, CodeBERT off, 1 worker, `WEB_CONCURRENCY=1`, container peak ≤ 450 MiB in 512 MiB). The **full** three-model ensemble runs locally via Docker Compose for demos and benchmarks (≤ 2 GB). CodeBERT is also off on the host because 0.15 CPU cannot meet the latency budget. Exposure gate accepted: hosted ML is public, protected by the short-lived service JWT (`aud`/`iss` checked); only `/healthz` and `/readyz` are unauthenticated. The two memory figures replace the earlier ≥ 4 GB / ≥ 2 GB / 3 GB / < 2 GB figures. D-010 is unchanged.
- **Alternatives:** B: ML local only (this is the fallback if the memory gate fails, for R1). C: allow a card for one provider (rejected, breaks D-010).
- **Consequences:** ADR-0021, INTEGRATIONS §6, OQ-09, DOCKER_ARCHITECTURE, SECURITY §6 and ML_ARCHITECTURE amended. The hosted version has two models; PRD and ML docs need a "lite on host" note (proposed task). Render facts checked against provider docs on 2026-12-17: (a) free instances are web services, static sites, Postgres and Key Value only, so background workers are not free and the Worker's hosting is open; (b) 750 free hours a month per workspace are shared by all free services, spun-down services use none, services spin down after 15 minutes without inbound traffic, so services must sleep when idle and no constant uptime pings are allowed. Neither is decided here; follow-up tasks are proposed in the T-HUM-003 handoff. A Dockerfile deploy on a free web service is not stated in the docs and must be checked in the dashboard.
- **Links:** T-HUM-003 · T-INF-005 · ADR-0021 · OQ-09 · D-010 · A-13 · A-14

### D-013: Licences: own rules + Bandit + Semgrep engine; Devign allowed; Big-Vul deferred
- **Date:** 2026-12-17 · **Decider:** HU-OWNER · **Status:** Accepted (L-02 deferred)
- **Context:** A-12 and C-BUS-04 needed a licence decision before rule sources are chosen and datasets are downloaded. The memo `ml-research/LICENCE_MEMO.md` (T-RUL-001) proposed a verdict per source. It is a technical reading, not legal advice.
- **Decision:** R-1 (Semgrep registry / `semgrep-rules`), R-2 (Semgrep Pro) and R-6 (other vendors' packs): **not allowed**; own rules only. The owner has not asked Semgrep for a grant and will not for now. R-3 Bandit: allowed (Apache-2.0), with notices. R-4 Semgrep engine: allowed as a separate executable, run with our own rules directory and `--metrics=off` only, never a registry config. R-5 own rules: allowed. L-01 Devign (CodeXGLUE copy, C-UDA): allowed for computational use only (training, validation, calibration, aggregate metrics); no redistribution of raw or processed data. **L-02 Big-Vul: deferred.** No decision on the residual risk (memo §6.2) now; it is treated as not approved (`bigvul` stays `approved: false`) and training is Devign-only (LIC-6) until the owner decides. ADR-0012 is accepted with this scope.
- **Alternatives:** Ask Semgrep for written permission to use registry rules (not pursued now); accept Big-Vul for training only after dedup against all Devign splits, never in validation or test (not chosen now).
- **Consequences:** A-12 is validated with the own-rules fallback. OQ-12 is decided (option c with own rules only). T-MLD-002, T-MLS-003 and T-MLS-007 are unblocked, with Devign as the only dataset. DA-ML follow-up (not in this task): fill `ml-research/data/sources.yaml` (Devign file list and 40-character revision), set `devign` to `approved: true`, run `download_devign.py --record`, commit `checksums.json`. DA-SEC follow-up: `THIRD_PARTY_NOTICES.md`. T-MLS-007 should enforce the rule-source allow-list (proposed in the memo). If Big-Vul is accepted later, record a new decision.
- **Links:** T-HUM-004 · T-RUL-001 · T-MLD-001 · A-12 · C-BUS-04 · C-BUS-05 · OQ-12 · ADR-0012 · LIC-6

### D-014: Better Auth accepted with amendments (ADR-0006)
- **Date:** 2026-12-18 · **Decider:** HU-OWNER · **Status:** Accepted
- **Context:** ADR-0006 was Proposed until the spike confirmed plugin options on the pinned version. T-AUTH-001 and T-AUTH-002 built and verified them on Better Auth 1.7.30, and real Google sign-in and sign-out worked locally.
- **Decision:** ADR-0006 is **Accepted with amendments**. Better Auth is pinned at 1.7.30. Sessions are stored in MongoDB and Redis (`session.storeSessionInDatabase: true`), and sign-out removes both. Google tokens are not kept: they are nulled in the account create and update hooks, with `encryptOAuthTokens: true` as a backstop. The Gateway JWT is EdDSA/Ed25519, lasts 5 minutes, and carries `iss`, `aud`, `sub`, `role`, `jti`, `iat` and `exp` (`jti` set in `definePayload`). It is minted server-side only: `/api/auth/token` is disabled and `disableSettingJwtHeader: true`. Keys rotate every 90 days with a 1-hour grace period. The Gateway verifies against `/api/auth/jwks`, fails closed, and keeps a Redis denylist for disabled users. Origin and CSRF checks are pinned on, because Better Auth disables them when `NODE_ENV=test`. The OAuth state is a cookie, not a `verification` row.
- **Alternatives:** Keep ADR-0006 Proposed (fallback plan: Auth.js v4); not chosen.
- **Consequences:** OQ-04 is Decided. Three follow-up tasks are logged: T-DB-004 (identity index migration), T-DOC-003 (auth doc refresh), T-AUTH-005 (`dev:token` and local JWKS).
- **Links:** T-HUM-006 · OQ-04 · ADR-0006 · T-AUTH-001 · T-AUTH-002

### D-015: CodeBERT base weights (L-03) accepted for use under MIT
- **Date:** 2026-12-19 · **Decider:** HU-OWNER · **Status:** Accepted
- **Context:** The Hugging Face model card for `microsoft/codebert-base` states no licence. The `microsoft/CodeBERT` GitHub repository, from the same authors, is MIT. T-MLD-005 fine-tunes the model and the derivative ships in the ML image.
- **Decision:** L-03 is used under MIT, the licence of the `microsoft/CodeBERT` repository. The owner accepts the residual risk that the model card is silent. The pinned revision is `3b0952fe…` (`ml-research/data/sources.yaml`).
- **Alternatives:** Ask the authors for written confirmation (not pursued now); drop CodeBERT (rejected, it is one of the three models).
- **Consequences:** `DATASET_LICENSES.md` L-03 is updated. The MIT notice for CodeBERT goes into `THIRD_PARTY_NOTICES.md` (LIC-5, DA-SEC follow-up).
- **Links:** T-MLD-005 · L-03 · LIC-5

---

## 4. Architecture Decisions (summary)

Full records: [ADR index](../architecture/ADR/README.md). Status as of 2026-12-16:

| Status | ADRs |
|---|---|
| **Accepted** (21) | 0001, 0002, 0003, 0004, 0005, 0006 (amended, D-014), 0007, 0009, 0013, 0019, 0020, 0022, 0023, 0024, 0025, 0026, 0031, 0032, 0033, 0034, 0012 |
| **Proposed** (14): awaiting owner confirmation / spike | 0008 SSE (T-INF-006) · 0010 ensemble (T-HUM-008) · 0011 datasets (T-HUM-008) · 0014 code retention · 0015 fingerprints · 0016 risk score · 0017 IG explanations · 0018 vector search (amended) · 0021 hosting (Accepted, pending the memory gate; D-012) · 0027 LLM layer (T-HUM-011) · 0028 primary LLM · 0029 embeddings (T-AI-003 bake-off) · 0030 knowledge store · 0035 consent policy |

*(The generated ADR index is authoritative; this table is a convenience snapshot.)*

---

## 5. Pending Owner Decisions

| Decision | Task | Sprint | Blocks |
|---|---|---|---|
| Container host (OQ-09, ADR-0021) | T-HUM-003 | S1 | Deploy pipeline (T-INF-007), SSE spike |
| Ensemble + datasets acceptance (ADR-0010/0011) | T-HUM-008 | S4 | Model cards, R1 claims |
| Python/JS model-finding policy (OQ-29) | T-HUM-008 | S4 | AC-F05-4, model findings for non-C languages |
| AI stream transport (OQ-30) | T-HUM-011 | S7 | T-AI-004, T-WEB-017 |
| R1 go/no-go | T-HUM-010 | S6 | R1 |
| AI scope + KB licences (OQ-24, OQ-26) | T-HUM-011 | S7 | AI track S7–S9 |
| Privacy notice, consent screen production (OQ-17) | T-HUM-014 | S10 | Beta |

---

## 6. Decision Review

At each sprint retro, DA-LEAD lists decisions that are *Proposed* for more than two sprints and asks the owner to accept, amend or drop them.
