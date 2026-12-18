# Progress: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DEL-08 |
| Owner | DA-LEAD (updates) · Manav Sharma (accountable) |
| Last updated | 2026-12-16 (end of S0 planning) |
| Current sprint | **S0 Planning** → next: **S1 Foundations** starts 2026-12-21 |
| Related | [SPRINT_PLAN](SPRINT_PLAN.md) · [BLOCKERS](BLOCKERS.md) · [CHANGELOG](CHANGELOG.md) |

---

## 1. Status at a Glance

| Area | Status | Note |
|---|---|---|
| Requirements (Phase 1) | ✅ Done | 12 documents; IDs validated |
| Architecture (Phase 2) | ✅ Done | 14 documents + ADR-0001–0026 |
| AI design (Phase 3) | ✅ Done | 20 documents + ADR-0027–0035 |
| Delivery plan (Phase 4) | ✅ Done | This folder + generator |
| Implementation | ⬜ Not started | Starts S1 (2026-12-21) |
| Milestones | M0 due 2026-12-27 | — |
| Open decisions blocking S1 | 1 | T-HUM-001 accounts ([BLOCKERS](BLOCKERS.md) B-001) |

**Health:** 🟢 On track. Planning complete; no implementation risks realized yet.

---

## 2. Generated Progress

<!-- GENERATED:progress -->
**Overall:** 37/143 tasks done · 158/655 effort-hours (24%)

| Sprint | Dates | Tasks | Done | In progress | Blocked | Effort done | Milestone |
|---|---|---|---|---|---|---|---|
| S0 | 2026-12-14 → 2026-12-20 | 4 | 4 | 0 | 0 | 100% | — |
| S1 | 2026-12-21 → 2026-12-27 | 16 | 16 | 0 | 0 | 100% | M0 |
| S2 | 2026-12-28 → 2027-01-03 | 20 | 12 | 0 | 0 | 62% | — |
| S3 | 2027-01-04 → 2027-01-10 | 19 | 4 | 0 | 0 | 23% | — |
| S4 | 2027-01-11 → 2027-01-17 | 8 | 0 | 0 | 0 | 0% | M1 |
| S5 | 2027-01-18 → 2027-01-24 | 9 | 0 | 0 | 0 | 0% | M2 |
| S6 | 2027-01-25 → 2027-01-31 | 12 | 0 | 0 | 0 | 0% | M3 |
| S7 | 2027-02-01 → 2027-02-07 | 15 | 1 | 0 | 3 | 2% | — |
| S8 | 2027-02-08 → 2027-02-14 | 11 | 0 | 0 | 5 | 0% | M4 |
| S9 | 2027-02-15 → 2027-02-21 | 10 | 0 | 0 | 4 | 0% | M5 |
| S10 | 2027-02-22 → 2027-02-28 | 8 | 0 | 0 | 0 | 0% | M6 |
| S11 | 2027-03-01 → 2027-03-07 | 5 | 0 | 0 | 5 | 0% | — |
| S12 | 2027-03-08 → 2027-03-14 | 6 | 0 | 0 | 5 | 0% | M7 |

| Workstream | Tasks | Done | % effort |
|---|---|---|---|
| PLN Planning & documentation | 4 | 4 | 100% |
| INF Infrastructure, CI/CD, hosting | 11 | 5 | 47% |
| CON API contracts & shared packages | 1 | 1 | 100% |
| DB Data layer (MongoDB, Redis) | 4 | 2 | 50% |
| AUTH Authentication & authorization | 7 | 4 | 67% |
| GW Gateway API | 18 | 2 | 8% |
| WRK Worker & async jobs | 3 | 0 | 0% |
| INT GitHub integration | 2 | 0 | 0% |
| WEB Web frontend | 19 | 2 | 9% |
| MLD ML data, training & benchmarks | 9 | 3 | 37% |
| MLS ML service | 11 | 5 | 39% |
| RUL Static rules & rule docs | 3 | 1 | 14% |
| KB Knowledge base (RAG data) | 2 | 0 | 0% |
| AI AI assistance layer | 16 | 0 | 0% |
| OBS Observability | 2 | 0 | 0% |
| QA Quality & testing | 5 | 0 | 0% |
| SEC Security | 3 | 1 | 20% |
| DOC Documentation & release content | 3 | 0 | 0% |
| REL Releases | 4 | 0 | 0% |
| HUM Human-owned tasks | 16 | 7 | 28% |

**Ready to start now (25):** all dependencies done

| ID | Task | Agent | Sprint |
|---|---|---|---|
| T-INF-009 | Worker hosting on Render free: options and a Proposed ADR (no background workers on free instances) | DA-INFRA | S2 |
| T-DOC-002 | Align specs with ADR-0021 and D-012: public JWT-protected hosted ML, lite profile, two memory figures | DA-DOC | S2 |
| T-DB-004 | Web migration for identity indexes: TTL on session.expiresAt and verification.expiresAt, unique {providerId, accountId} on account | DA-BE | S2 |
| T-DOC-003 | Auth doc refresh: AUTHENTICATION §3.1 as-built, AUTHENTICATION_FLOW §2 state cookie and §3.1 no JWT_ALG, web env file lib/auth-env.ts, Web needs Mongo and Redis, REDIS_DESIGN §4.4 source is user_limits.disabled, ENVIRONMENT_CONFIGURATION FLAGS row (SYSTEM_DESIGN §10 defaults everywhere, override locally with FLAGS), DATABASE_USERS cs_gateway user find also serves GET /me profile reads, AUTH-32 and AUTHORIZATION_RULES §3 (BFF answers 401 UNAUTHENTICATED for a known user route without a session, 403 FORBIDDEN for unknown paths and wrong roles), FRONTEND_API_INTEGRATION §2 (types come from packages/contracts, not lib/gateway/types.gen.ts), TECH_STACK §5 line 104 (py-tree-sitter + four pinned grammar wheels, not tree-sitter-language-pack); CONFIDENCE_SCORING: rule confidence wording says 'estimated (prior)' until measured values exist | DA-DOC | S2 |
| T-AUTH-005 | dev:token script and local JWKS for Gateway-only development | DA-BE | S3 |
| T-AUTH-006 | admin:grant script (`pnpm --filter web admin:grant --email ...`) so the owner can grant the first admin without editing MongoDB by hand | DA-BE | S2 |
| T-AUTH-007 | Periodic denylist reconcile from user_limits.disabled (covers a runtime Redis flush) | DA-BE | S3 |
| T-GW-018 | Maintenance-mode middleware: writes return 503 DEPENDENCY_UNAVAILABLE while the maintenance flag is on | DA-BE | S3 |
| T-INF-011 | Turbo cache inputs: web#typecheck and web#test:int also depend on the apps/gateway files the Web tests import (cache gap found in T-GW-002) | DA-INFRA | S3 |
| T-WEB-002 | App shell: sidebar, top bar (theme toggle, SignOutButton), responsive layout, error/not-found boundaries, L2 route guards | DA-FE | S2 |
| T-WEB-003 | Design-system components: SeverityBadge, RiskScore, ModelChip, AgreementBadge, KpiTile, EmptyState, Skeletons | DA-FE | S2 |
| T-INF-006 | SSE spike: 5-minute stream through Vercel and the chosen host; buffering/timeouts | DA-INFRA | S2 |
| T-MLD-004 | Train XGBoost and Gradient Boosting with Optuna; MLflow tracking | DA-ML | S3 |
| T-MLD-005 | CodeBERT fine-tuning script: resumable checkpoints, windowing, class weights, notebook wrapper | DA-ML | S3 |
| T-MLS-009 | Detector: C code that uses C++ keywords as identifiers (new, class) is read as C++; add a keyword-as-identifier check on the C tree; held-out set must not drop | DA-ML | S3 |
| T-RUL-002 | Rule docs (overview, why, safe patterns, false positives) for every fast rule | DA-DOC | S3 |
| T-RUL-003 | Rule backlog: c.signed-length, c.fopen-no-fclose, c.malloc-no-free, c.uninitialized-local, c.int-overflow-alloc, c.toctou-access, py.shadowed-builtin; each with fixtures; new pack version | DA-ML | S6 |
| T-GW-003 | Rate limiting (sliding window Lua), daily quotas, idempotency middleware | DA-BE | S3 |
| T-DB-003 | Scans, issues, feedback, suppressions, scan_sources models + index migrations | DA-BE | S3 |
| T-QA-001 | Test infrastructure: Vitest, Supertest, Testcontainers, pytest fixtures, Playwright with seeded session | DA-QA | S3 |
| T-OBS-001 | Observability baseline: OTel in all services, pino/structlog with trace IDs, redaction tests | DA-INFRA | S3 |
| T-MLD-009 | DS-3/DS-4 known-bad / known-good suites (synthetic, own code, committed under ml-research/project/): ≥ 60 known-bad and ≥ 60 known-good units per DATASET_SPECIFICATION §3; measure rule hits per rule on known-good (≤ 1) and replace the 0.60 priors with measured values in a new pack version | DA-ML | S4 |
| T-GW-004 | ML client: undici pool, service JWT, retries, circuit breaker, in-process fallback rules | DA-BE | S4 |
| T-HUM-009 | Provision staging/prod secrets: Atlas per-service users, Redis, host, Vercel env | HU-OWNER | S5 |
| T-GW-007 | Preferences API with Redis write-through snapshot | DA-BE | S6 |
<!-- /GENERATED:progress -->

---

## 3. Milestones

| Milestone | Target | Status | Evidence |
|---|---|---|---|
| M0 Walking skeleton | 2026-12-27 (S1) | ⬜ | — |
| M1 Models benchmarked | 2027-01-17 (S4) | ⬜ | — |
| M2 Snippet E2E in staging | 2027-01-24 (S5) | ⬜ | — |
| M3 R1 live | 2027-01-31 (S6) | ⬜ | — |
| M4 AI explanations behind flag | 2027-02-14 (S8) | ⬜ | — |
| M5 R2 deployed | 2027-02-21 (S9) | ⬜ | — |
| M6 Beta launched | 2027-02-28 (S10) | ⬜ | — |
| M7 R3 released | 2027-03-14 (S12) | ⬜ | — |

---

## 4. Key Metrics (filled as work lands)

| Metric | Target | Current | Source |
|---|---|---|---|
| Must FRs implemented & verified (SM-03) | 100% by release | 0% | FR traceability |
| CI on main | Green | — | GitHub Actions |
| Snippet p95 uncached (NFR-PERF-01) | ≤ 3 s | — | k6 / traces |
| Benchmark table filled (SM-06) | Complete | — | reports/benchmark |
| Coverage gateway/ML/web (SM-15) | 80/80/70% | — | CI |
| Open high/critical security findings (SM-16) | 0 | — | Security CI |
| Monthly AI spend (NFR-AI-03) | USD 0 (D-010) | USD 0 | AI cost dashboard |

---

## 5. Sprint Log

| Sprint | Planned | Done | Carried over | Notes |
|---|---|---|---|---|
| S0 | 4 | 4 | 0 | Requirements, architecture, AI design, delivery plan completed |

---

## 6. How This File Is Updated

1. Agents change task status in `tools/delivery/tasks_data.py` within their PRs.
2. After merges (daily) DA-LEAD runs `python3 tools/delivery/build_delivery.py` and commits the regenerated §2.
3. At sprint end DA-LEAD updates §1 (health), §3 (milestones), §4 (metrics) and adds a §5 row.
4. Health colours: 🟢 on track · 🟡 critical-path task late ≤ 2 days or a milestone criterion at risk · 🔴 milestone will slip.
