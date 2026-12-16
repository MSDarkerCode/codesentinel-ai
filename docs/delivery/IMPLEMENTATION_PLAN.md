# Implementation Plan: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DEL-01 |
| Version | 1.0 |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Status | Baseline for execution |
| Inputs | [Requirements](../requirements/PROJECT_BRIEF.md) · [Architecture](../architecture/ARCHITECTURE.md) · [AI design](../ai/AI_SYSTEM_DESIGN.md) |
| Related | [TASKS](TASKS.md) · [SPRINT_PLAN](SPRINT_PLAN.md) · [TASK_DEPENDENCIES](TASK_DEPENDENCIES.md) · [AGENT_ASSIGNMENTS](AGENT_ASSIGNMENTS.md) |

---

## 1. Summary

CodeSentinel AI is built by **AI coding agents** working in parallel under one human owner. The plan runs **12 one-week sprints** (S1–S12, 2026-12-21 → 2027-03-14), after a planning sprint (S0) that produced the documentation set.

| Item | Value |
|---|---|
| Tasks | 127 (4 done in S0) across 20 workstreams and 13 epics |
| Agent roles | 9 development agents (`DA-*`) + the human owner (`HU-OWNER`) |
| Releases | **R1** end of S6 (2027-01-31) · **R2** end of S9 (2027-02-21) · **beta** S10 · **R3** end of S12 (2027-03-14) |
| Critical path | 24 tasks ≈ 117 effort-hours (see [TASK_DEPENDENCIES](TASK_DEPENDENCIES.md)) |
| Owner time | ≤ 20 h/week including reviews (A-21); highest planned week ≈ 14 h (S3) |

The task data lives in one file, `tools/delivery/tasks_data.py`. `tools/delivery/build_delivery.py` validates it (unknown IDs, cycles, out-of-order sprints, epic coverage, owner capacity) and regenerates the task tables in this folder plus `tasks.json` for agents.

---

## 2. Delivery Principles

| # | Principle | In practice |
|---|---|---|
| IP-1 | **Walking skeleton first** | By M0 (end of S1) all services start with one command and CI is green before any feature work |
| IP-2 | **Contracts before code** | OpenAPI contracts (T-CON-001) are written first; agents on both sides of an API build against them in parallel |
| IP-3 | **Vertical slices** | Each sprint ends with something demonstrable end to end (paste → results → models → history) rather than finished layers |
| IP-4 | **Risk first** | Spikes for hosting (T-INF-005), SSE (T-INF-006), Better Auth (T-HUM-006), licences (T-RUL-001) and GPU training (T-MLD-005/T-HUM-007) run in S1–S3 |
| IP-5 | **ML on a parallel track** | Data, training and benchmarking (EP-03) run alongside platform work, joining at M1 (S4) |
| IP-6 | **Small tasks, clear owners** | Every task has one agent, a size ≤ XL (16 h), dependencies, requirement references and acceptance criteria ([TASK_TEMPLATE](TASK_TEMPLATE.md)) |
| IP-7 | **Human decides, agents build** | Accounts, secrets, money, licences, releases and ADR acceptance are owner tasks (`T-HUM-*`); agents never take them |
| IP-8 | **Everything leaves a trail** | PR per task, handoff notes ([HANDOFF](HANDOFF.md)), blockers ([BLOCKERS](BLOCKERS.md)), decisions ([DECISIONS](DECISIONS.md)), [CHANGELOG](CHANGELOG.md) |
| IP-9 | **Docs are the spec** | Agents implement what the requirements/architecture/AI docs say; changing behaviour means changing the doc in the same PR (or an ADR) |
| IP-10 | **Measured claims only** | Benchmarks, load tests and evals fill result tables from real runs (C-BUS-07) |

---

## 3. Phases and Milestones

The phases from the project brief (P0–P8) map onto sprints, with the Phase 3 AI work added in S7–S12.

| Phase | Sprints | Focus | Exit milestone |
|---|---|---|---|
| P0 Foundations | S1 | Monorepo, skeletons, contracts, CI, spikes, accounts | **M0** walking skeleton |
| P1 Auth & shell | S2 | Better Auth, Gateway JWTs, app shell, design system, BFF | — |
| P2 ML baselines | S2–S4 | Datasets, features, trees, CodeBERT, calibration, ONNX, benchmark | **M1** models benchmarked; `/v1/analyze` real |
| P3 Core analysis | S4–S5 | Orchestrator, limits, results + models views, guest mode, staging | **M2** snippet E2E in staging |
| P4 Memory & dashboard | S6 | Preferences, trends, unified dashboard, history; R1 release | **M3** R1 live (SM-01) |
| P5 Async & realtime | S7 | BullMQ, uploads, SSE, GitHub repos, heatmap, load tests | — |
| P6 Explainability & AI explain | S8 | SHAP/IG, feedback, insights, diffs; KB, retrieval, LLM client, AF-1, guardrails | **M4** grounded AI explanations behind flag |
| P7 Integrations & R2 | S9 | PR bot, exports, AI UI, evals, budgets, admin, deletion; R2 release | **M5** R2 deployed (SM-02) |
| P8 Hardening & beta | S10 | Dashboards/alerts, regression, security, docs, privacy, beta | **M6** beta launched |
| P9 R3 AI | S11–S12 | Verified fixes, summaries, agent runtime, triage, chat, lessons, semantic search | **M7** R3 released |

```mermaid
gantt
    title CodeSentinel AI delivery (one-week sprints)
    dateFormat  YYYY-MM-DD
    axisFormat  %d %b
    section Platform
    Foundations (P0)          :p0, 2026-12-21, 7d
    Auth & shell (P1)         :p1, after p0, 7d
    section ML track
    Data & training (P2)      :p2, 2026-12-28, 21d
    section Product
    Core analysis (P3)        :p3, 2027-01-11, 14d
    Memory & dashboard (P4)   :p4, after p3, 7d
    R1 release                :milestone, m3, 2027-01-31, 0d
    Async & realtime (P5)     :p5, 2027-02-01, 7d
    Explainability + AI (P6)  :p6, after p5, 7d
    Integrations + R2 (P7)    :p7, after p6, 7d
    R2 release                :milestone, m5, 2027-02-21, 0d
    Hardening + beta (P8)     :p8, after p7, 7d
    section AI R3
    R3 AI features (P9)       :p9, 2027-03-01, 14d
    R3 release                :milestone, m7, 2027-03-14, 0d
```

### 3.1 Milestone exit criteria

| Milestone | Exit criteria (all must hold) |
|---|---|
| **M0** (S1) | `docker compose up` healthy ≤ 3 min (NFR-PORT-01); CI required checks on PRs; contracts package generates types; hosting spike report reviewed |
| **M1** (S4) | Benchmark table filled from real runs for 3 models + ensemble (SM-06); INT8 report (SM-10); `/v1/analyze` contract test passes |
| **M2** (S5) | Paste → results → model outputs works in staging; E2E test green; cached p95 ≤ 150 ms locally |
| **M3** (S6) | R1 Must FRs verified (SM-03 for R1); a11y ≥ 90; 0 high security findings; prod smoke tests; owner go/no-go |
| **M4** (S8) | AF-1 behind flag with deterministic fallback; EV-RAG recall@5 measured; consent enforced (test) |
| **M5** (S9) | R2 scope deployed; AI evals gates evaluated; budgets and kill switch live; smoke tests |
| **M6** (S10) | Release gates: NFR load targets evaluated, SM-16 security, SM-17 Lighthouse; privacy page published; beta users invited |
| **M7** (S12) | R3 AI features behind flags with EV-FIX/EV-CHAT/EV-INJ gates; R3 smoke tests |

---

## 4. Workstreams and Parallelism

| Lane | Agents | Runs in parallel with | Joins at |
|---|---|---|---|
| Platform (INF, CON, DB, OBS) | DA-INFRA, DA-BE | Everything | M0 |
| Identity (AUTH) | DA-BE, DA-FE | ML track | S2 |
| ML track (MLD, MLS, RUL) | DA-ML, DA-DOC | Platform, Identity, Web | M1 (S4) |
| Product backend (GW, WRK, INT) | DA-BE | Web, ML | M2, M3, M5 |
| Product frontend (WEB) | DA-FE | Backend (against contracts + mocks) | M2, M3 |
| AI (KB, AI) | DA-AI, DA-ML | Product work in S7–S9 | M4, M5, M7 |
| Quality & security (QA, SEC) | DA-QA, DA-SEC | All lanes | Each milestone |
| Owner (HUM) | HU-OWNER | All lanes (decisions, accounts, reviews) | Gates |

**Mocks unblock parallel work.** Frontend agents build against MSW mocks generated from the OpenAPI contract; backend agents use a fake ML client until `/v1/analyze` is real (S4). Integration happens when the real dependency lands.

---

## 5. Critical Path and Schedule Risk

The longest dependency chain (computed) runs through identity → BFF → analyze page → results/models views → dashboard → R1 → AI scope decision → KB → retrieval → AI explain → evals → R2 → regression → beta ([TASK_DEPENDENCIES](TASK_DEPENDENCIES.md)). Implications:

1. **Frontend is on the critical path through S6.** DA-FE work must not wait on backend endpoints: build against mocks.
2. **Owner decisions sit on the path** (T-HUM-001, T-HUM-010, T-HUM-011, T-HUM-013). A late decision delays the AI track one-for-one. These are scheduled early in their sprints.
3. **The ML track has slack** until S4 but depends on GPU access (A-06). If training slips, M1 slips. Fallback: ship R1 with tree models + rules and add CodeBERT when ready (ADR-0009 fallback; models are versioned).

| Schedule risk | Trigger | Response |
|---|---|---|
| GPU sessions unavailable | T-HUM-007 not done by S3 end | Subset fine-tuning / freeze layers (A-06 fallback) |
| Auth spike fails | T-HUM-006 rejects Better Auth | Revert to NextAuth v5 beta behind the same wrapper module; +1 week on AUTH |
| Hosting limits | T-INF-005 shows no host fits ML in budget | Split CodeBERT container or tree-only R1 |
| Agent throughput below plan | Sprint velocity < 70% two sprints running | Cut scope in SCOPE §7 order: semantic search → PDF export → PR bot → heatmap |
| Owner time short | Owner load > 20 h | Move reviews to "batch review" days; defer `C`-priority tasks |

---

## 6. Development Workflow (agents)

```mermaid
flowchart LR
    Q[Ready queue<br/>PROGRESS.md] --> C[Claim task<br/>status → in_progress]
    C --> B[Branch<br/>task/T-XXX-nnn-slug]
    B --> I[Implement + tests<br/>per TASK_TEMPLATE]
    I --> S[Self-check<br/>lint · types · tests · DoD]
    S --> PR[PR with task ID,<br/>evidence, handoff note]
    PR --> R{Review<br/>DA-LEAD + owner}
    R -- changes --> I
    R -- approve --> M[Squash-merge to main<br/>status → done]
    M --> U[Update PROGRESS,<br/>CHANGELOG, HANDOFF]
    U --> Q
```

Full branching, PR, merge-order and conflict rules: [MERGE_STRATEGY](MERGE_STRATEGY.md); file ownership: [CODE_OWNERSHIP](CODE_OWNERSHIP.md).

| Rule | Detail |
|---|---|
| Branches | `task/<TASK-ID>-<slug>`; one task per branch; rebased on `main` before review |
| Commits | Conventional Commits with the task ID: `feat(gateway): add idempotency middleware [T-GW-003]` |
| PRs | Template: task ID, summary, acceptance checklist with evidence (test output, screenshots, metrics), docs updated, handoff note |
| Merge | Squash-merge after CI green + DA-LEAD review + owner approval (owner may delegate S-size reviews to DA-LEAD) |
| WIP limits | ≤ 2 tasks `in_progress` per agent instance; ≤ 2 instances per role |
| Definition of Done | [TASK_TEMPLATE §4](TASK_TEMPLATE.md) |
| Status updates | Task status in `tasks_data.py` changes in the same PR; the generator refreshes PROGRESS |

---

## 7. Quality Gates by Stage

| Gate | When | Checks |
|---|---|---|
| PR gate | Every PR | Lint, types, unit/integration tests, contract tests, secret scan, dependency audit, generator `--check` |
| Sprint gate | End of each sprint | Sprint goal demo, PROGRESS updated, blockers triaged, CHANGELOG entry |
| Milestone gate | M0–M7 | Exit criteria in §3.1 |
| Release gate | R1, R2, R3 | Smoke tests, security review, a11y/Lighthouse, release notes, owner go/no-go |
| AI gate | Any prompt/model/retrieval change | Eval suites per [EVALUATION §6](../ai/EVALUATION.md) |
| ML gate | Any model change | Regression gate NFR-ML-06 |

---

## 8. Environments and Deployment Sequence

| Sprint | Environment milestone |
|---|---|
| S1 | Local Compose stack; hosting spike on 2 candidates |
| S5 | Staging on the chosen host + Vercel preview; auto-deploy from `main` (T-INF-007) |
| S6 | Production for R1 (manual promotion after go/no-go) |
| S9 | Production R2 |
| S10 | Dashboards and alerts in production; beta |
| S12 | R3 |

---

## 9. Scope Control

The plan assumes **OQ-24 accepted** (AI explanations + AI safety in R2, semantic search moved to R3). If the owner rejects OQ-24 at T-HUM-011, tasks T-KB-001, T-AI-001–T-AI-008 and T-WEB-017 move to S11–S12 and S8–S9 absorb hardening work instead. Scope changes follow [SCOPE §7](../requirements/SCOPE.md) and are logged in [DECISIONS](DECISIONS.md).

---

## 10. How to Use the Phase 4 Documents

| Need | Document |
|---|---|
| What to build, in what order | This plan + [SPRINT_PLAN](SPRINT_PLAN.md) |
| The full list of tasks | [TASKS](TASKS.md) (generated) |
| How epics split into tasks and subtasks | [TASK_BREAKDOWN](TASK_BREAKDOWN.md) |
| What blocks what | [TASK_DEPENDENCIES](TASK_DEPENDENCIES.md) (generated) |
| Who does what, with which permissions | [AGENT_ASSIGNMENTS](AGENT_ASSIGNMENTS.md) |
| How to write and dispatch a task | [TASK_TEMPLATE](TASK_TEMPLATE.md) |
| Where we are | [PROGRESS](PROGRESS.md) |
| What's stuck | [BLOCKERS](BLOCKERS.md) |
| How agents pass work on | [HANDOFF](HANDOFF.md) |
| What changed | [CHANGELOG](CHANGELOG.md) |
| What was decided | [DECISIONS](DECISIONS.md) |
| Machine-readable tasks | [`tasks.json`](tasks.json) |
