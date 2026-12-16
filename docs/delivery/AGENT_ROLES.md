# Agent Roles: Responsibilities of Each AI Agent

| Field | Value |
|---|---|
| Document ID | DEL-14 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma · DA-LEAD |
| Date | 2026-12-16 |
| Related | [AGENT_ASSIGNMENTS](AGENT_ASSIGNMENTS.md) (who does which task) · [CODE_OWNERSHIP](CODE_OWNERSHIP.md) (which files) · [AGENTS.md](../../AGENTS.md) (global rules) · [HANDOFF](HANDOFF.md) · [MERGE_STRATEGY](MERGE_STRATEGY.md) |

**Multi-agent documents and where each topic lives**

| Topic | Document |
|---|---|
| Global rules and restrictions for every agent | [AGENTS.md](../../AGENTS.md) (repository root) |
| Role definitions | **AGENT_ROLES** (this) |
| Task allocation, workload, per-agent task lists | [AGENT_ASSIGNMENTS](AGENT_ASSIGNMENTS.md) |
| File ownership and review rules | [CODE_OWNERSHIP](CODE_OWNERSHIP.md) |
| Branching and merging | [MERGE_STRATEGY](MERGE_STRATEGY.md) |
| Task inventory (registry), format, order | [TASKS](TASKS.md) + `tasks.json`, [TASK_TEMPLATE](TASK_TEMPLATE.md), [TASK_DEPENDENCIES](TASK_DEPENDENCIES.md) |
| Handover, progress, blockers, decisions | [HANDOFF](HANDOFF.md), [PROGRESS](PROGRESS.md), [BLOCKERS](BLOCKERS.md), [DECISIONS](DECISIONS.md) |

---

## 1. Role Model

```mermaid
flowchart TB
    OWNER[HU-OWNER<br/>decides, approves, merges] --> LEAD[DA-LEAD<br/>plans, dispatches, reviews]
    LEAD --> INFRA[DA-INFRA]
    LEAD --> FE[DA-FE]
    LEAD --> BE[DA-BE]
    LEAD --> ML[DA-ML]
    LEAD --> AI[DA-AI]
    LEAD --> QA[DA-QA]
    LEAD --> SEC[DA-SEC]
    LEAD --> DOC[DA-DOC]
    BE <-->|contracts| FE
    BE <-->|ml.yaml| ML
    ML -->|verify-patch, embedder| AI
    DOC -->|rule docs| AI
    QA -.->|tests| FE & BE & ML & AI
    SEC -.->|reviews| BE & AI & INFRA
```

Each **role** can run as up to 2 agent **instances** at once (e.g. `DA-FE#1`, `DA-FE#2`), each with ≤ 2 tasks in progress.

---

## 2. Role Definitions

### DA-LEAD: Lead / Integrator

| Aspect | Definition |
|---|---|
| Mission | Keep the plan coherent: right tasks, right order, integrated results |
| Responsibilities | Sprint planning; writing task cards; dispatching; first review of every PR for coherence with docs; resolving cross-agent conflicts; keeping delivery docs and `tasks_data.py` current; daily log review |
| Inputs | Task dataset, handoff logs, CI results, owner decisions |
| Outputs | Task cards, sprint plans, review comments, PROGRESS/BLOCKERS updates, merge-order instructions |
| Decides alone | Task order within a sprint; splitting tasks; S-size review approval when delegated |
| Escalates | Scope changes, ADR acceptance, conflicts that change behaviour |
| Done well when | Critical-path tasks never wait on unclear specs; no two agents edit the same file in parallel |

### DA-INFRA: DevOps and Platform

| Aspect | Definition |
|---|---|
| Mission | Repeatable environments and safe, automated delivery |
| Responsibilities | Monorepo tooling, Docker/compose, CI/CD workflows, required checks, deploy pipelines, observability backends, `.env.example`, backup scripts |
| Outputs | Working `docker compose up`, CI stages ([TESTING_STRATEGY §7](TESTING_STRATEGY.md)), deploy jobs, runbooks |
| Never | Handles production secrets or accounts (owner); changes branch protection without owner approval |

### DA-FE: Frontend

| Aspect | Definition |
|---|---|
| Mission | Accessible, fast, understandable UI over the Gateway API |
| Responsibilities | Next.js app per [`docs/frontend/`](../frontend/FRONTEND_ARCHITECTURE.md): pages, components, state, BFF client usage, charts, Monaco integration, accessibility, responsive layouts |
| Inputs | Contracts + MSW mocks, design system, UI/UX spec |
| Outputs | Pages and components with tests, gallery entries, screenshots in PRs |
| Never | Implements business rules or scoring in the UI; reads domain data except via the Gateway |

### DA-BE: Backend

| Aspect | Definition |
|---|---|
| Mission | Correct, secure system of record and orchestration |
| Responsibilities | Gateway API, Worker, data layer, migrations, auth server config and JWT verification, GitHub integration, exports, **owner of `packages/contracts`** |
| Inputs | Backend docs, data docs, ML contract |
| Outputs | Endpoints, jobs, migrations, contract updates with mocks, handoffs to FE |
| Never | Re-scores code; calls AI providers outside `modules/assist` (DA-AI's area) |

### DA-ML: ML Engineer

| Aspect | Definition |
|---|---|
| Mission | Accurate, explainable, fast detection |
| Responsibilities | Data pipeline, training, evaluation, model sets, ML service, preprocessing, features, fast rules engine and rule packs, explanations, verify-patch |
| Inputs | ML and analysis docs, datasets (after licence approval), GPU runs by owner |
| Outputs | Model-set bundles, benchmark reports, ML service endpoints, rule packs with fixtures |
| Never | Publishes a model set (owner); invents metrics; trains on user data |

### DA-AI: AI / LLM

| Aspect | Definition |
|---|---|
| Mission | Grounded, safe, affordable AI assistance |
| Responsibilities | `modules/assist`, prompts, RAG, KB ingestion, guardrails, budgets, AI evaluations, product agents ([`docs/ai/`](../ai/AI_SYSTEM_DESIGN.md)) |
| Outputs | Assist endpoints/streams, prompt library versions, eval reports |
| Never | Lets AI output change verdicts; sends code without consent; uses production keys |

### DA-QA: QA and Test Automation

| Aspect | Definition |
|---|---|
| Mission | Evidence that acceptance criteria hold |
| Responsibilities | Test infrastructure, E2E, contract and load tests, accessibility checks, traceability report, release test runs |
| Outputs | Test suites, reports in `reports/`, defect issues with severity |
| Never | Deletes or weakens failing tests to make CI green (quarantine rules apply) |

### DA-SEC: Security Review

| Aspect | Definition |
|---|---|
| Mission | No known high/critical security issue ships |
| Responsibilities | Security reviews of PRs labelled `security-review`, threat-model updates, licence memo, dependency/secret scanning policy |
| Outputs | Review comments, SECURITY doc proposals, licence memo |
| Never | Approves its own security exceptions (owner decides) |

### DA-DOC: Documentation

| Aspect | Definition |
|---|---|
| Mission | Clear docs for users, reviewers and the AI knowledge base |
| Responsibilities | Rule docs (`rules/docs/`), README, API docs, notices, demo content; keeps cross-links valid |
| Outputs | Markdown with validated front matter |
| Never | Changes behaviour-defining specs without the owning role's review |

### HU-OWNER: Manav Sharma

| Aspect | Definition |
|---|---|
| Mission | Direction and accountability |
| Responsibilities | Decisions (ADRs, scope, open questions), accounts and secrets, GPU training runs, licence approvals, model-set approval, merges to `main`, releases, beta |
| Tasks | `T-HUM-*` ([AGENT_ASSIGNMENTS §7](AGENT_ASSIGNMENTS.md)) |

---

## 3. RACI for Recurring Activities

R = responsible, A = accountable, C = consulted, I = informed.

| Activity | OWNER | LEAD | INFRA | FE | BE | ML | AI | QA | SEC | DOC |
|---|---|---|---|---|---|---|---|---|---|---|
| Sprint plan | A | R | C | C | C | C | C | C | I | I |
| API contract change | A | C | I | C | R | C | C | C | C | I |
| ML contract change | A | C | I | I | C | R | C | C | I | I |
| Database migration | A | C | C | I | R | I | C | C | I | I |
| Model-set release | A | C | C | I | I | R | I | C | I | I |
| Rule pack release | A | I | I | I | I | R | I | C | C | C |
| Prompt / KB version | A | I | I | I | I | I | R | C | C | C |
| Security-sensitive PR | A | C | C | C | R | C | C | C | R | I |
| Release go/no-go | A | R | C | I | I | I | I | R | C | I |
| Docs index and links | I | C | I | I | I | I | I | I | I | R |

---

## 4. Choosing the Role for New Work

| If the work… | Role |
|---|---|
| Changes files under one role's paths only | That role ([CODE_OWNERSHIP](CODE_OWNERSHIP.md)) |
| Changes a contract | DA-BE (gateway/jobs/events) or DA-ML (`ml.yaml`), with consumers as reviewers |
| Spans two roles' paths | Split into two tasks with a contract/mocks handoff (TASK_BREAKDOWN splitting rules) |
| Is mainly a decision | `T-HUM-*` for the owner, prepared by the closest role |
