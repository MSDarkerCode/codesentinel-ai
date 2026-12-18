# Task Dependencies: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DEL-04 |
| Owner | Manav Sharma |
| Source of truth | `tools/delivery/tasks_data.py` → generated sections below |
| Related | [TASKS](TASKS.md) · [SPRINT_PLAN](SPRINT_PLAN.md) · [IMPLEMENTATION_PLAN §5](IMPLEMENTATION_PLAN.md) |

---

## 1. Dependency Rules

| Rule | Enforcement |
|---|---|
| A task starts only when all its dependencies are `done` | Ready queue in [PROGRESS](PROGRESS.md) lists only such tasks |
| A dependency may not be scheduled in a later sprint than its dependent | Generator error |
| No cycles | Generator error |
| Cross-agent dependencies are bridged by **contracts and mocks** where possible | Frontend uses MSW mocks from OpenAPI; backend uses a fake ML client |
| Owner tasks (`T-HUM-*`) that sit on the critical path are done in the **first two days** of their sprint | Sprint planning |
| A blocked task is recorded in [BLOCKERS](BLOCKERS.md) within the same day | Process |

### 1.1 Dependency types used

| Type | Example | Notes |
|---|---|---|
| **Build** | T-GW-005 needs T-GW-004 (ML client) | Code-level |
| **Contract** | T-WEB-004 needs T-CON-001 | Can be satisfied by the contract alone (mock first) |
| **Data/model** | T-MLS-004 needs T-MLD-006/007 artefacts | Artefacts versioned in the model registry |
| **Decision** | T-KB-001 needs T-HUM-011 (OQ-24, OQ-26) | Owner decision |
| **Access** | T-AUTH-001 needs T-HUM-005 (OAuth clients) | Accounts/secrets |
| **Gate** | T-REL-001 needs QA/SEC tasks | Release readiness |

---

## 2. Milestone Chain

<!-- GENERATED:milestones -->
```mermaid
flowchart LR
    M0["M0 · S1<br/>Walking skeleton: all services start with one co…"] --> M1["M1 · S4<br/>Models benchmarked; ML /v1/analyze returns real …"]
    M1["M1 · S4<br/>Models benchmarked; ML /v1/analyze returns real …"] --> M2["M2 · S5<br/>Snippet analysis end to end in staging (paste → …"]
    M2["M2 · S5<br/>Snippet analysis end to end in staging (paste → …"] --> M3["M3 · S6<br/>R1 (MVP) live: history, dashboard, guest mode (S…"]
    M3["M3 · S6<br/>R1 (MVP) live: history, dashboard, guest mode (S…"] --> M4["M4 · S8<br/>AI explanations grounded by RAG behind flag; fee…"]
    M4["M4 · S8<br/>AI explanations grounded by RAG behind flag; fee…"] --> M5["M5 · S9<br/>R2 deployed: uploads, repos, PR bot, exports, AI…"]
    M5["M5 · S9<br/>R2 deployed: uploads, repos, PR bot, exports, AI…"] --> M6["M6 · S10<br/>Beta launched; release gates met (NFR, SM-16, SM…"]
    M6["M6 · S10<br/>Beta launched; release gates met (NFR, SM-16, SM…"] --> M7["M7 · S12<br/>R3: verified fixes, triage, chat, lessons, seman…"]
```
<!-- /GENERATED:milestones -->

---

## 3. Critical Path

<!-- GENERATED:critical-path -->
Longest dependency chain among open tasks: **18 tasks, ≈ 104 effort-hours** (sequential, assuming unlimited parallelism elsewhere).

| # | Task | Sprint | Agent | Hours |
|---|---|---|---|---|
| 1 | T-HUM-001: Create accounts: GitHub repo, MongoDB Atlas, Redis provider, Vercel; invite agents' bot identity | S1 | HU-OWNER | 2 |
| 2 | T-INF-001: Monorepo scaffold: pnpm workspaces, Turborepo, shared tsconfig/eslint/prettier, folder layout | S1 | DA-INFRA | 4 |
| 3 | T-CON-001: OpenAPI contracts package: gateway.yaml, ml.yaml, error envelope, TS codegen, contract-test harness | S1 | DA-BE | 4 |
| 4 | T-MLS-001: ML service skeleton: FastAPI lifespan, health/ready, error envelope, service-JWT verification, structlog | S1 | DA-ML | 4 |
| 5 | T-MLS-002: Language detection, tree-sitter parsing and unit segmentation (functions/methods/module) | S2 | DA-ML | 8 |
| 6 | T-MLD-003: Feature extractor v1 (FEATURE_SPEC) shared by training and service | S3 | DA-ML | 8 |
| 7 | T-MLS-011: features: units from T-MLS-010 header pairs get n_params from the header's argument list and n_early_returns judged against their block; owner-approved v1 correction before any model is trained (record it in FEATURE_ENGINEERING §3.2); update golden digests with the reason in the commit | S3 | DA-ML | 2 |
| 8 | T-MLD-004: Train XGBoost and Gradient Boosting with Optuna; MLflow tracking | S3 | DA-ML | 8 |
| 9 | T-MLD-006: Calibration, ensemble weights/thresholds and benchmark report (Devign test split) | S4 | DA-ML | 8 |
| 10 | T-MLS-004: Model registry/manifest loader + inference runners (ORT, XGBoost, sklearn) + calibrators | S4 | DA-ML | 8 |
| 11 | T-MLS-005: /v1/analyze: full pipeline, ensemble, risk score (ADR-0016), fingerprints (ADR-0015), findings; quality pack (quality.high-complexity, deep-nesting, long-function, many-params) using UnitResult.metrics | S4 | DA-ML | 8 |
| 12 | T-MLS-007: /v1/analyze/batch, /v1/segment and async deep-rules engine (Semgrep/Bandit, approved sources) | S7 | DA-ML | 8 |
| 13 | T-WRK-002: Upload/repo scan processor: batching, checkpoints, cancel, aggregation | S7 | DA-BE | 8 |
| 14 | T-INT-002: Webhook receiver, PR scan job, summary/inline PR comments | S9 | DA-BE | 8 |
| 15 | T-REL-002: R2 release: deploy, smoke tests, release notes | S9 | DA-INFRA | 4 |
| 16 | T-QA-005: Full regression: E2E, cross-browser, final load tests vs. NFR targets | S10 | DA-QA | 8 |
| 17 | T-REL-003: Beta launch: invite 10–20 users, feedback survey, monitoring plan | S10 | DA-LEAD | 2 |
| 18 | T-REL-004: R3 release | S12 | DA-INFRA | 2 |

```mermaid
flowchart LR
    T_HUM_001["T-HUM-001"] --> T_INF_001["T-INF-001"]
    T_INF_001["T-INF-001"] --> T_CON_001["T-CON-001"]
    T_CON_001["T-CON-001"] --> T_MLS_001["T-MLS-001"]
    T_MLS_001["T-MLS-001"] --> T_MLS_002["T-MLS-002"]
    T_MLS_002["T-MLS-002"] --> T_MLD_003["T-MLD-003"]
    T_MLD_003["T-MLD-003"] --> T_MLS_011["T-MLS-011"]
    T_MLS_011["T-MLS-011"] --> T_MLD_004["T-MLD-004"]
    T_MLD_004["T-MLD-004"] --> T_MLD_006["T-MLD-006"]
    T_MLD_006["T-MLD-006"] --> T_MLS_004["T-MLS-004"]
    T_MLS_004["T-MLS-004"] --> T_MLS_005["T-MLS-005"]
    T_MLS_005["T-MLS-005"] --> T_MLS_007["T-MLS-007"]
    T_MLS_007["T-MLS-007"] --> T_WRK_002["T-WRK-002"]
    T_WRK_002["T-WRK-002"] --> T_INT_002["T-INT-002"]
    T_INT_002["T-INT-002"] --> T_REL_002["T-REL-002"]
    T_REL_002["T-REL-002"] --> T_QA_005["T-QA-005"]
    T_QA_005["T-QA-005"] --> T_REL_003["T-REL-003"]
    T_REL_003["T-REL-003"] --> T_REL_004["T-REL-004"]
```
<!-- /GENERATED:critical-path -->

**Reading the critical path.** Effort-hours on the path (~117 h) fit inside the 12-week calendar because agents work in parallel elsewhere; the calendar risk is **waiting time**: reviews, owner decisions and handoffs between agents. Keep review turnaround on critical-path tasks under 24 hours.

---

## 4. Per-Sprint Dependency Graphs

Solid arrows are dependencies within the sprint; dashed arrows come from earlier sprints.

<!-- GENERATED:sprint-graphs -->

#### S1

```mermaid
flowchart LR
    T_HUM_001["T-HUM-001<br/>HU-OWNER"]
    T_HUM_002["T-HUM-002<br/>HU-OWNER"]
    T_INF_001["T-INF-001<br/>DA-INFRA"]
    T_HUM_001 --> T_INF_001
    T_INF_002["T-INF-002<br/>DA-INFRA"]
    T_INF_001 --> T_INF_002
    T_CON_001["T-CON-001<br/>DA-BE"]
    T_INF_001 --> T_CON_001
    T_GW_001["T-GW-001<br/>DA-BE"]
    T_INF_001 --> T_GW_001
    T_CON_001 --> T_GW_001
    T_MLS_001["T-MLS-001<br/>DA-ML"]
    T_INF_002 --> T_MLS_001
    T_CON_001 --> T_MLS_001
    T_WEB_001["T-WEB-001<br/>DA-FE"]
    T_INF_001 --> T_WEB_001
    T_INF_003["T-INF-003<br/>DA-INFRA"]
    T_GW_001 --> T_INF_003
    T_MLS_001 --> T_INF_003
    T_WEB_001 --> T_INF_003
    T_INF_004["T-INF-004<br/>DA-INFRA"]
    T_INF_001 --> T_INF_004
    T_INF_002 --> T_INF_004
    T_SEC_001["T-SEC-001<br/>DA-SEC"]
    T_INF_004 --> T_SEC_001
    T_INF_005["T-INF-005<br/>DA-INFRA"]
    T_MLS_001 --> T_INF_005
    T_HUM_001 --> T_INF_005
    T_HUM_003["T-HUM-003<br/>HU-OWNER"]
    T_INF_005 --> T_HUM_003
    T_RUL_001["T-RUL-001<br/>DA-SEC"]
    T_MLD_001["T-MLD-001<br/>DA-ML"]
    T_INF_002 --> T_MLD_001
    T_HUM_004["T-HUM-004<br/>HU-OWNER"]
    T_RUL_001 --> T_HUM_004
    T_MLD_001 --> T_HUM_004
```

#### S2

```mermaid
flowchart LR
    T_INF_009["T-INF-009<br/>DA-INFRA"]
    T_DOC_002["T-DOC-002<br/>DA-DOC"]
    T_HUM_005["T-HUM-005<br/>HU-OWNER"]
    T_DB_001["T-DB-001<br/>DA-BE"]
    T_DB_002["T-DB-002<br/>DA-BE"]
    T_AUTH_001["T-AUTH-001<br/>DA-BE"]
    T_HUM_005 --> T_AUTH_001
    T_DB_002 --> T_AUTH_001
    T_AUTH_002["T-AUTH-002<br/>DA-BE"]
    T_AUTH_001 --> T_AUTH_002
    T_AUTH_003["T-AUTH-003<br/>DA-BE"]
    T_AUTH_002 --> T_AUTH_003
    T_AUTH_004["T-AUTH-004<br/>DA-FE"]
    T_AUTH_001 --> T_AUTH_004
    T_HUM_006["T-HUM-006<br/>HU-OWNER"]
    T_AUTH_002 --> T_HUM_006
    T_DB_004["T-DB-004<br/>DA-BE"]
    T_AUTH_001 --> T_DB_004
    T_DB_001 --> T_DB_004
    T_DOC_003["T-DOC-003<br/>DA-DOC"]
    T_HUM_006 --> T_DOC_003
    T_AUTH_006["T-AUTH-006<br/>DA-BE"]
    T_AUTH_003 --> T_AUTH_006
    T_WEB_002["T-WEB-002<br/>DA-FE"]
    T_AUTH_004 --> T_WEB_002
    T_WEB_003["T-WEB-003<br/>DA-FE"]
    T_WEB_004["T-WEB-004<br/>DA-FE"]
    T_AUTH_002 --> T_WEB_004
    T_GW_002["T-GW-002<br/>DA-BE"]
    T_AUTH_002 --> T_GW_002
    T_DB_001 --> T_GW_002
    T_INF_006["T-INF-006<br/>DA-INFRA"]
    T_MLS_002["T-MLS-002<br/>DA-ML"]
    T_MLD_002["T-MLD-002<br/>DA-ML"]
    subgraph prev["From earlier sprints"]
        T_CON_001["T-CON-001"]
        T_GW_001["T-GW-001"]
        T_HUM_001["T-HUM-001"]
        T_HUM_003["T-HUM-003"]
        T_HUM_004["T-HUM-004"]
        T_MLD_001["T-MLD-001"]
        T_MLS_001["T-MLS-001"]
        T_WEB_001["T-WEB-001"]
    end
    T_HUM_003 -.-> T_INF_009
    T_HUM_003 -.-> T_DOC_002
    T_HUM_001 -.-> T_HUM_005
    T_GW_001 -.-> T_DB_001
    T_GW_001 -.-> T_DB_002
    T_WEB_001 -.-> T_AUTH_001
    T_GW_001 -.-> T_AUTH_002
    T_WEB_001 -.-> T_WEB_002
    T_WEB_001 -.-> T_WEB_003
    T_CON_001 -.-> T_WEB_004
    T_HUM_003 -.-> T_INF_006
    T_MLS_001 -.-> T_MLS_002
    T_MLD_001 -.-> T_MLD_002
    T_HUM_004 -.-> T_MLD_002
```

#### S3

```mermaid
flowchart LR
    T_INF_010["T-INF-010<br/>DA-INFRA"]
    T_AUTH_005["T-AUTH-005<br/>DA-BE"]
    T_AUTH_007["T-AUTH-007<br/>DA-BE"]
    T_GW_018["T-GW-018<br/>DA-BE"]
    T_INF_011["T-INF-011<br/>DA-INFRA"]
    T_MLD_003["T-MLD-003<br/>DA-ML"]
    T_MLD_004["T-MLD-004<br/>DA-ML"]
    T_MLD_003 --> T_MLD_004
    T_MLS_003 --> T_MLD_004
    T_MLS_010 --> T_MLD_004
    T_MLS_011 --> T_MLD_004
    T_MLD_005["T-MLD-005<br/>DA-ML"]
    T_HUM_007["T-HUM-007<br/>HU-OWNER"]
    T_MLD_005 --> T_HUM_007
    T_MLS_003["T-MLS-003<br/>DA-ML"]
    T_MLS_009["T-MLS-009<br/>DA-ML"]
    T_MLS_010["T-MLS-010<br/>DA-ML"]
    T_MLS_011["T-MLS-011<br/>DA-ML"]
    T_MLD_003 --> T_MLS_011
    T_MLS_010 --> T_MLS_011
    T_RUL_002["T-RUL-002<br/>DA-DOC"]
    T_MLS_003 --> T_RUL_002
    T_GW_003["T-GW-003<br/>DA-BE"]
    T_DB_003["T-DB-003<br/>DA-BE"]
    T_WEB_005["T-WEB-005<br/>DA-FE"]
    T_QA_001["T-QA-001<br/>DA-QA"]
    T_OBS_001["T-OBS-001<br/>DA-INFRA"]
    subgraph prev["From earlier sprints"]
        T_AUTH_001["T-AUTH-001"]
        T_AUTH_002["T-AUTH-002"]
        T_AUTH_003["T-AUTH-003"]
        T_DB_001["T-DB-001"]
        T_DB_002["T-DB-002"]
        T_GW_001["T-GW-001"]
        T_GW_002["T-GW-002"]
        T_HUM_003["T-HUM-003"]
        T_HUM_004["T-HUM-004"]
        T_INF_004["T-INF-004"]
        T_INF_009["T-INF-009"]
        T_MLD_002["T-MLD-002"]
        T_MLS_001["T-MLS-001"]
        T_MLS_002["T-MLS-002"]
        T_WEB_001["T-WEB-001"]
        T_WEB_003["T-WEB-003"]
        T_WEB_004["T-WEB-004"]
    end
    T_HUM_003 -.-> T_INF_010
    T_INF_009 -.-> T_INF_010
    T_AUTH_002 -.-> T_AUTH_005
    T_AUTH_003 -.-> T_AUTH_007
    T_GW_002 -.-> T_GW_018
    T_INF_004 -.-> T_INF_011
    T_MLS_002 -.-> T_MLD_003
    T_MLD_002 -.-> T_MLD_004
    T_MLD_002 -.-> T_MLD_005
    T_MLS_002 -.-> T_MLS_003
    T_HUM_004 -.-> T_MLS_003
    T_MLS_002 -.-> T_MLS_009
    T_MLS_002 -.-> T_MLS_010
    T_MLD_002 -.-> T_MLS_010
    T_DB_002 -.-> T_GW_003
    T_AUTH_002 -.-> T_GW_003
    T_DB_001 -.-> T_DB_003
    T_WEB_003 -.-> T_WEB_005
    T_WEB_004 -.-> T_WEB_005
    T_GW_001 -.-> T_QA_001
    T_MLS_001 -.-> T_QA_001
    T_AUTH_001 -.-> T_QA_001
    T_GW_001 -.-> T_OBS_001
    T_MLS_001 -.-> T_OBS_001
    T_WEB_001 -.-> T_OBS_001
```

#### S4

```mermaid
flowchart LR
    T_MLD_009["T-MLD-009<br/>DA-ML"]
    T_MLD_006["T-MLD-006<br/>DA-ML"]
    T_MLD_009 --> T_MLD_006
    T_MLD_007["T-MLD-007<br/>DA-ML"]
    T_HUM_008["T-HUM-008<br/>HU-OWNER"]
    T_MLD_006 --> T_HUM_008
    T_MLD_007 --> T_HUM_008
    T_MLS_004["T-MLS-004<br/>DA-ML"]
    T_MLD_006 --> T_MLS_004
    T_MLD_007 --> T_MLS_004
    T_MLS_005["T-MLS-005<br/>DA-ML"]
    T_MLS_004 --> T_MLS_005
    T_GW_004["T-GW-004<br/>DA-BE"]
    T_GW_005["T-GW-005<br/>DA-BE"]
    T_GW_004 --> T_GW_005
    subgraph prev["From earlier sprints"]
        T_CON_001["T-CON-001"]
        T_DB_003["T-DB-003"]
        T_GW_003["T-GW-003"]
        T_HUM_007["T-HUM-007"]
        T_MLD_004["T-MLD-004"]
        T_MLS_001["T-MLS-001"]
        T_MLS_003["T-MLS-003"]
    end
    T_MLS_003 -.-> T_MLD_009
    T_MLD_004 -.-> T_MLD_006
    T_HUM_007 -.-> T_MLD_006
    T_HUM_007 -.-> T_MLD_007
    T_MLS_003 -.-> T_MLS_005
    T_CON_001 -.-> T_GW_004
    T_MLS_001 -.-> T_GW_004
    T_GW_003 -.-> T_GW_005
    T_DB_003 -.-> T_GW_005
```

#### S5

```mermaid
flowchart LR
    T_INF_008["T-INF-008<br/>DA-INFRA"]
    T_MLS_006["T-MLS-006<br/>DA-ML"]
    T_GW_006["T-GW-006<br/>DA-BE"]
    T_WEB_006["T-WEB-006<br/>DA-FE"]
    T_WEB_007["T-WEB-007<br/>DA-FE"]
    T_WEB_006 --> T_WEB_007
    T_GW_006 --> T_WEB_007
    T_WEB_008["T-WEB-008<br/>DA-FE"]
    T_QA_002["T-QA-002<br/>DA-QA"]
    T_WEB_006 --> T_QA_002
    T_HUM_009["T-HUM-009<br/>HU-OWNER"]
    T_INF_007["T-INF-007<br/>DA-INFRA"]
    T_HUM_009 --> T_INF_007
    T_INF_008 --> T_INF_007
    subgraph prev["From earlier sprints"]
        T_GW_005["T-GW-005"]
        T_HUM_003["T-HUM-003"]
        T_INF_003["T-INF-003"]
        T_INF_009["T-INF-009"]
        T_MLS_003["T-MLS-003"]
        T_MLS_004["T-MLS-004"]
        T_MLS_005["T-MLS-005"]
        T_QA_001["T-QA-001"]
        T_WEB_005["T-WEB-005"]
    end
    T_HUM_003 -.-> T_INF_008
    T_MLS_003 -.-> T_INF_008
    T_MLS_004 -.-> T_INF_008
    T_MLS_005 -.-> T_MLS_006
    T_GW_005 -.-> T_GW_006
    T_WEB_005 -.-> T_WEB_006
    T_GW_005 -.-> T_WEB_006
    T_WEB_005 -.-> T_WEB_008
    T_GW_005 -.-> T_WEB_008
    T_QA_001 -.-> T_QA_002
    T_GW_005 -.-> T_QA_002
    T_HUM_003 -.-> T_HUM_009
    T_INF_003 -.-> T_INF_007
    T_INF_009 -.-> T_INF_007
```

#### S6

```mermaid
flowchart LR
    T_RUL_003["T-RUL-003<br/>DA-ML"]
    T_GW_007["T-GW-007<br/>DA-BE"]
    T_GW_008["T-GW-008<br/>DA-BE"]
    T_WEB_009["T-WEB-009<br/>DA-FE"]
    T_GW_008 --> T_WEB_009
    T_WEB_010["T-WEB-010<br/>DA-FE"]
    T_GW_008 --> T_WEB_010
    T_WEB_011["T-WEB-011<br/>DA-FE"]
    T_GW_007 --> T_WEB_011
    T_WEB_012["T-WEB-012<br/>DA-FE"]
    T_GW_009["T-GW-009<br/>DA-BE"]
    T_QA_003["T-QA-003<br/>DA-QA"]
    T_WEB_009 --> T_QA_003
    T_WEB_012 --> T_QA_003
    T_SEC_002["T-SEC-002<br/>DA-SEC"]
    T_REL_001["T-REL-001<br/>DA-INFRA"]
    T_WEB_009 --> T_REL_001
    T_WEB_010 --> T_REL_001
    T_WEB_011 --> T_REL_001
    T_QA_003 --> T_REL_001
    T_SEC_002 --> T_REL_001
    T_HUM_010["T-HUM-010<br/>HU-OWNER"]
    T_REL_001 --> T_HUM_010
    subgraph prev["From earlier sprints"]
        T_AUTH_003["T-AUTH-003"]
        T_GW_002["T-GW-002"]
        T_GW_006["T-GW-006"]
        T_INF_007["T-INF-007"]
        T_MLS_003["T-MLS-003"]
        T_OBS_001["T-OBS-001"]
        T_QA_002["T-QA-002"]
        T_WEB_007["T-WEB-007"]
        T_WEB_008["T-WEB-008"]
    end
    T_MLS_003 -.-> T_RUL_003
    T_GW_002 -.-> T_GW_007
    T_GW_006 -.-> T_GW_008
    T_WEB_007 -.-> T_WEB_009
    T_WEB_008 -.-> T_WEB_012
    T_AUTH_003 -.-> T_GW_009
    T_OBS_001 -.-> T_GW_009
    T_GW_006 -.-> T_SEC_002
    T_INF_007 -.-> T_SEC_002
    T_QA_002 -.-> T_REL_001
```

#### S7

```mermaid
flowchart LR
    T_HUM_011["T-HUM-011<br/>HU-OWNER"]
    T_WRK_001["T-WRK-001<br/>DA-BE"]
    T_GW_010["T-GW-010<br/>DA-BE"]
    T_WRK_001 --> T_GW_010
    T_MLS_007["T-MLS-007<br/>DA-ML"]
    T_WRK_002["T-WRK-002<br/>DA-BE"]
    T_WRK_001 --> T_WRK_002
    T_MLS_007 --> T_WRK_002
    T_GW_011["T-GW-011<br/>DA-BE"]
    T_WRK_001 --> T_GW_011
    T_WEB_013["T-WEB-013<br/>DA-FE"]
    T_GW_010 --> T_WEB_013
    T_GW_011 --> T_WEB_013
    T_HUM_012["T-HUM-012<br/>HU-OWNER"]
    T_INT_001["T-INT-001<br/>DA-BE"]
    T_HUM_012 --> T_INT_001
    T_WRK_003["T-WRK-003<br/>DA-BE"]
    T_INT_001 --> T_WRK_003
    T_WRK_002 --> T_WRK_003
    T_WEB_014["T-WEB-014<br/>DA-FE"]
    T_WRK_003 --> T_WEB_014
    T_QA_004["T-QA-004<br/>DA-QA"]
    T_WRK_002 --> T_QA_004
    T_HUM_013["T-HUM-013<br/>HU-OWNER"]
    T_HUM_011 --> T_HUM_013
    T_KB_002["T-KB-002<br/>DA-AI"]
    T_AI_002["T-AI-002<br/>DA-AI"]
    T_HUM_013 --> T_AI_002
    subgraph prev["From earlier sprints"]
        T_DB_001["T-DB-001"]
        T_DB_002["T-DB-002"]
        T_DB_003["T-DB-003"]
        T_GW_001["T-GW-001"]
        T_GW_003["T-GW-003"]
        T_HUM_004["T-HUM-004"]
        T_HUM_009["T-HUM-009"]
        T_INF_006["T-INF-006"]
        T_INF_007["T-INF-007"]
        T_INF_009["T-INF-009"]
        T_MLS_005["T-MLS-005"]
    end
    T_DB_002 -.-> T_WRK_001
    T_DB_003 -.-> T_WRK_001
    T_INF_009 -.-> T_WRK_001
    T_GW_003 -.-> T_GW_010
    T_MLS_005 -.-> T_MLS_007
    T_HUM_004 -.-> T_MLS_007
    T_INF_006 -.-> T_GW_011
    T_HUM_009 -.-> T_HUM_012
    T_DB_003 -.-> T_INT_001
    T_INF_007 -.-> T_QA_004
    T_DB_001 -.-> T_KB_002
    T_GW_001 -.-> T_AI_002
```

#### S8

```mermaid
flowchart LR
    T_MLS_008["T-MLS-008<br/>DA-ML"]
    T_GW_012["T-GW-012<br/>DA-BE"]
    T_MLS_008 --> T_GW_012
    T_WEB_015["T-WEB-015<br/>DA-FE"]
    T_GW_012 --> T_WEB_015
    T_GW_013["T-GW-013<br/>DA-BE"]
    T_WEB_016["T-WEB-016<br/>DA-FE"]
    T_GW_013 --> T_WEB_016
    T_GW_014["T-GW-014<br/>DA-BE"]
    T_KB_001["T-KB-001<br/>DA-AI"]
    T_AI_001["T-AI-001<br/>DA-AI"]
    T_KB_001 --> T_AI_001
    T_AI_003["T-AI-003<br/>DA-AI"]
    T_AI_001 --> T_AI_003
    T_AI_004["T-AI-004<br/>DA-AI"]
    T_AI_001 --> T_AI_004
    T_AI_005["T-AI-005<br/>DA-AI"]
    subgraph prev["From earlier sprints"]
        T_AI_002["T-AI-002"]
        T_GW_006["T-GW-006"]
        T_HUM_011["T-HUM-011"]
        T_HUM_013["T-HUM-013"]
        T_KB_002["T-KB-002"]
        T_MLS_005["T-MLS-005"]
        T_RUL_002["T-RUL-002"]
        T_WEB_006["T-WEB-006"]
        T_WRK_001["T-WRK-001"]
    end
    T_MLS_005 -.-> T_MLS_008
    T_GW_006 -.-> T_GW_012
    T_WEB_006 -.-> T_WEB_015
    T_WRK_001 -.-> T_GW_013
    T_GW_006 -.-> T_GW_013
    T_GW_006 -.-> T_GW_014
    T_RUL_002 -.-> T_KB_001
    T_HUM_013 -.-> T_KB_001
    T_HUM_011 -.-> T_KB_001
    T_KB_002 -.-> T_AI_001
    T_AI_002 -.-> T_AI_004
    T_AI_002 -.-> T_AI_005
```

#### S9

```mermaid
flowchart LR
    T_AI_006["T-AI-006<br/>DA-AI"]
    T_INT_002["T-INT-002<br/>DA-BE"]
    T_GW_015["T-GW-015<br/>DA-BE"]
    T_WEB_017["T-WEB-017<br/>DA-FE"]
    T_AI_007["T-AI-007<br/>DA-AI"]
    T_AI_008["T-AI-008<br/>DA-AI"]
    T_WEB_018["T-WEB-018<br/>DA-FE"]
    T_GW_016["T-GW-016<br/>DA-BE"]
    T_GW_017["T-GW-017<br/>DA-BE"]
    T_REL_002["T-REL-002<br/>DA-INFRA"]
    T_INT_002 --> T_REL_002
    T_GW_015 --> T_REL_002
    T_GW_016 --> T_REL_002
    T_GW_017 --> T_REL_002
    subgraph prev["From earlier sprints"]
        T_AI_002["T-AI-002"]
        T_AI_004["T-AI-004"]
        T_AI_005["T-AI-005"]
        T_AUTH_001["T-AUTH-001"]
        T_DB_002["T-DB-002"]
        T_GW_006["T-GW-006"]
        T_GW_009["T-GW-009"]
        T_INT_001["T-INT-001"]
        T_OBS_001["T-OBS-001"]
        T_WEB_009["T-WEB-009"]
        T_WEB_013["T-WEB-013"]
        T_WEB_014["T-WEB-014"]
        T_WEB_015["T-WEB-015"]
        T_WEB_016["T-WEB-016"]
        T_WRK_001["T-WRK-001"]
        T_WRK_002["T-WRK-002"]
    end
    T_AI_002 -.-> T_AI_006
    T_DB_002 -.-> T_AI_006
    T_INT_001 -.-> T_INT_002
    T_WRK_002 -.-> T_INT_002
    T_GW_006 -.-> T_GW_015
    T_AI_004 -.-> T_WEB_017
    T_AI_005 -.-> T_WEB_017
    T_AI_004 -.-> T_AI_007
    T_AI_005 -.-> T_AI_007
    T_AI_004 -.-> T_AI_008
    T_OBS_001 -.-> T_AI_008
    T_WEB_009 -.-> T_WEB_018
    T_WRK_001 -.-> T_GW_016
    T_GW_009 -.-> T_GW_016
    T_WRK_001 -.-> T_GW_017
    T_AUTH_001 -.-> T_GW_017
    T_WEB_013 -.-> T_REL_002
    T_WEB_014 -.-> T_REL_002
    T_WEB_015 -.-> T_REL_002
    T_WEB_016 -.-> T_REL_002
```

#### S10

```mermaid
flowchart LR
    T_OBS_002["T-OBS-002<br/>DA-INFRA"]
    T_QA_005["T-QA-005<br/>DA-QA"]
    T_SEC_003["T-SEC-003<br/>DA-SEC"]
    T_DOC_001["T-DOC-001<br/>DA-DOC"]
    T_HUM_014["T-HUM-014<br/>HU-OWNER"]
    T_DOC_001 --> T_HUM_014
    T_MLD_008["T-MLD-008<br/>DA-ML"]
    T_REL_003["T-REL-003<br/>DA-LEAD"]
    T_QA_005 --> T_REL_003
    T_SEC_003 --> T_REL_003
    T_HUM_014 --> T_REL_003
    T_HUM_015["T-HUM-015<br/>HU-OWNER"]
    subgraph prev["From earlier sprints"]
        T_HUM_008["T-HUM-008"]
        T_OBS_001["T-OBS-001"]
        T_QA_004["T-QA-004"]
        T_REL_002["T-REL-002"]
    end
    T_OBS_001 -.-> T_OBS_002
    T_REL_002 -.-> T_QA_005
    T_QA_004 -.-> T_QA_005
    T_REL_002 -.-> T_SEC_003
    T_REL_002 -.-> T_DOC_001
    T_HUM_008 -.-> T_MLD_008
    T_REL_002 -.-> T_HUM_015
```

#### S11

```mermaid
flowchart LR
    T_AI_009["T-AI-009<br/>DA-ML"]
    T_AI_010["T-AI-010<br/>DA-AI"]
    T_AI_011["T-AI-011<br/>DA-AI"]
    T_AI_009 --> T_AI_011
    T_AI_010 --> T_AI_011
    T_WEB_019["T-WEB-019<br/>DA-FE"]
    T_AI_011 --> T_WEB_019
    T_AI_012["T-AI-012<br/>DA-AI"]
    subgraph prev["From earlier sprints"]
        T_AI_002["T-AI-002"]
        T_AI_005["T-AI-005"]
        T_INT_002["T-INT-002"]
        T_MLS_005["T-MLS-005"]
        T_WEB_017["T-WEB-017"]
    end
    T_MLS_005 -.-> T_AI_009
    T_AI_002 -.-> T_AI_010
    T_AI_005 -.-> T_AI_010
    T_WEB_017 -.-> T_WEB_019
    T_AI_002 -.-> T_AI_012
    T_INT_002 -.-> T_AI_012
```

#### S12

```mermaid
flowchart LR
    T_AI_013["T-AI-013<br/>DA-AI"]
    T_AI_014["T-AI-014<br/>DA-AI"]
    T_AI_015["T-AI-015<br/>DA-AI"]
    T_HUM_016["T-HUM-016<br/>HU-OWNER"]
    T_AI_015 --> T_HUM_016
    T_AI_016["T-AI-016<br/>DA-AI"]
    T_REL_004["T-REL-004<br/>DA-INFRA"]
    subgraph prev["From earlier sprints"]
        T_AI_002["T-AI-002"]
        T_AI_003["T-AI-003"]
        T_AI_010["T-AI-010"]
        T_KB_001["T-KB-001"]
        T_KB_002["T-KB-002"]
        T_REL_003["T-REL-003"]
        T_WRK_001["T-WRK-001"]
    end
    T_AI_010 -.-> T_AI_013
    T_WRK_001 -.-> T_AI_013
    T_AI_010 -.-> T_AI_014
    T_AI_002 -.-> T_AI_015
    T_KB_001 -.-> T_AI_015
    T_KB_002 -.-> T_AI_016
    T_AI_003 -.-> T_AI_016
    T_REL_003 -.-> T_REL_004
```
<!-- /GENERATED:sprint-graphs -->

---

## 5. Full Dependency Table

<!-- GENERATED:table -->
| Task | Sprint | Depends on | Blocks |
|---|---|---|---|
| T-PLN-001 | S0 | — | T-PLN-002 |
| T-PLN-002 | S0 | T-PLN-001 | T-PLN-003 |
| T-PLN-003 | S0 | T-PLN-002 | T-PLN-004 |
| T-PLN-004 | S0 | T-PLN-003 | — |
| T-HUM-001 | S1 | — | T-INF-001, T-INF-005, T-HUM-005 |
| T-HUM-002 | S1 | — | — |
| T-INF-001 | S1 | T-HUM-001 | T-INF-002, T-CON-001, T-GW-001, T-WEB-001, T-INF-004 |
| T-INF-002 | S1 | T-INF-001 | T-MLS-001, T-INF-004, T-MLD-001 |
| T-CON-001 | S1 | T-INF-001 | T-GW-001, T-MLS-001, T-WEB-004, T-GW-004 |
| T-GW-001 | S1 | T-INF-001, T-CON-001 | T-INF-003, T-DB-001, T-DB-002, T-AUTH-002, T-QA-001, T-OBS-001, T-AI-002 |
| T-MLS-001 | S1 | T-INF-002, T-CON-001 | T-INF-003, T-INF-005, T-MLS-002, T-QA-001, T-OBS-001, T-GW-004 |
| T-WEB-001 | S1 | T-INF-001 | T-INF-003, T-AUTH-001, T-WEB-002, T-WEB-003, T-OBS-001 |
| T-INF-003 | S1 | T-GW-001, T-MLS-001, T-WEB-001 | T-INF-007 |
| T-INF-004 | S1 | T-INF-001, T-INF-002 | T-SEC-001, T-INF-011 |
| T-SEC-001 | S1 | T-INF-004 | — |
| T-INF-005 | S1 | T-MLS-001, T-HUM-001 | T-HUM-003 |
| T-HUM-003 | S1 | T-INF-005 | T-INF-009, T-DOC-002, T-INF-010, T-INF-008, T-INF-006, T-HUM-009 |
| T-INF-009 | S2 | T-HUM-003 | T-INF-010, T-INF-007, T-WRK-001 |
| T-DOC-002 | S2 | T-HUM-003 | — |
| T-INF-010 | S3 | T-HUM-003, T-INF-009 | — |
| T-INF-008 | S5 | T-HUM-003, T-MLS-003, T-MLS-004 | T-INF-007 |
| T-RUL-001 | S1 | — | T-HUM-004 |
| T-MLD-001 | S1 | T-INF-002 | T-HUM-004, T-MLD-002 |
| T-HUM-004 | S1 | T-RUL-001, T-MLD-001 | T-MLD-002, T-MLS-003, T-MLS-007 |
| T-HUM-005 | S2 | T-HUM-001 | T-AUTH-001 |
| T-DB-001 | S2 | T-GW-001 | T-DB-004, T-GW-002, T-DB-003, T-KB-002 |
| T-DB-002 | S2 | T-GW-001 | T-AUTH-001, T-GW-003, T-WRK-001, T-AI-006 |
| T-AUTH-001 | S2 | T-WEB-001, T-HUM-005, T-DB-002 | T-AUTH-002, T-AUTH-004, T-DB-004, T-QA-001, T-GW-017 |
| T-AUTH-002 | S2 | T-AUTH-001, T-GW-001 | T-AUTH-003, T-HUM-006, T-AUTH-005, T-WEB-004, T-GW-002, T-GW-003 |
| T-AUTH-003 | S2 | T-AUTH-002 | T-AUTH-006, T-AUTH-007, T-GW-009 |
| T-AUTH-004 | S2 | T-AUTH-001 | T-WEB-002 |
| T-HUM-006 | S2 | T-AUTH-002 | T-DOC-003 |
| T-DB-004 | S2 | T-AUTH-001, T-DB-001 | — |
| T-DOC-003 | S2 | T-HUM-006 | — |
| T-AUTH-005 | S3 | T-AUTH-002 | — |
| T-AUTH-006 | S2 | T-AUTH-003 | — |
| T-AUTH-007 | S3 | T-AUTH-003 | — |
| T-GW-018 | S3 | T-GW-002 | — |
| T-INF-011 | S3 | T-INF-004 | — |
| T-WEB-002 | S2 | T-WEB-001, T-AUTH-004 | — |
| T-WEB-003 | S2 | T-WEB-001 | T-WEB-005 |
| T-WEB-004 | S2 | T-CON-001, T-AUTH-002 | T-WEB-005 |
| T-GW-002 | S2 | T-AUTH-002, T-DB-001 | T-GW-018, T-GW-007 |
| T-INF-006 | S2 | T-HUM-003 | T-GW-011 |
| T-MLS-002 | S2 | T-MLS-001 | T-MLD-003, T-MLS-003, T-MLS-009, T-MLS-010 |
| T-MLD-002 | S2 | T-MLD-001, T-HUM-004 | T-MLD-004, T-MLD-005, T-MLS-010 |
| T-MLD-003 | S3 | T-MLS-002 | T-MLD-004, T-MLS-011 |
| T-MLD-004 | S3 | T-MLD-002, T-MLD-003, T-MLS-003, T-MLS-010, T-MLS-011 | T-MLD-006 |
| T-MLD-005 | S3 | T-MLD-002 | T-HUM-007 |
| T-HUM-007 | S3 | T-MLD-005 | T-MLD-006, T-MLD-007 |
| T-MLS-003 | S3 | T-MLS-002, T-HUM-004 | T-INF-008, T-MLD-004, T-RUL-002, T-RUL-003, T-MLD-009, T-MLS-005 |
| T-MLS-009 | S3 | T-MLS-002 | — |
| T-MLS-010 | S3 | T-MLS-002, T-MLD-002 | T-MLD-004, T-MLS-011 |
| T-MLS-011 | S3 | T-MLD-003, T-MLS-010 | T-MLD-004 |
| T-RUL-002 | S3 | T-MLS-003 | T-KB-001 |
| T-RUL-003 | S6 | T-MLS-003 | — |
| T-GW-003 | S3 | T-DB-002, T-AUTH-002 | T-GW-005, T-GW-010 |
| T-DB-003 | S3 | T-DB-001 | T-GW-005, T-WRK-001, T-INT-001 |
| T-WEB-005 | S3 | T-WEB-003, T-WEB-004 | T-WEB-006, T-WEB-008 |
| T-QA-001 | S3 | T-GW-001, T-MLS-001, T-AUTH-001 | T-QA-002 |
| T-OBS-001 | S3 | T-GW-001, T-MLS-001, T-WEB-001 | T-GW-009, T-AI-008, T-OBS-002 |
| T-MLD-009 | S4 | T-MLS-003 | T-MLD-006 |
| T-MLD-006 | S4 | T-MLD-004, T-HUM-007, T-MLD-009 | T-HUM-008, T-MLS-004 |
| T-MLD-007 | S4 | T-HUM-007 | T-HUM-008, T-MLS-004 |
| T-HUM-008 | S4 | T-MLD-006, T-MLD-007 | T-MLD-008 |
| T-MLS-004 | S4 | T-MLD-006, T-MLD-007 | T-INF-008, T-MLS-005 |
| T-MLS-005 | S4 | T-MLS-003, T-MLS-004 | T-MLS-006, T-MLS-007, T-MLS-008, T-AI-009 |
| T-GW-004 | S4 | T-CON-001, T-MLS-001 | T-GW-005 |
| T-GW-005 | S4 | T-GW-004, T-GW-003, T-DB-003 | T-GW-006, T-WEB-006, T-WEB-008, T-QA-002 |
| T-MLS-006 | S5 | T-MLS-005 | — |
| T-GW-006 | S5 | T-GW-005 | T-WEB-007, T-GW-008, T-SEC-002, T-GW-012, T-GW-013, T-GW-014, T-GW-015 |
| T-WEB-006 | S5 | T-WEB-005, T-GW-005 | T-WEB-007, T-QA-002, T-WEB-015 |
| T-WEB-007 | S5 | T-WEB-006, T-GW-006 | T-WEB-009 |
| T-WEB-008 | S5 | T-WEB-005, T-GW-005 | T-WEB-012 |
| T-QA-002 | S5 | T-QA-001, T-GW-005, T-WEB-006 | T-REL-001 |
| T-HUM-009 | S5 | T-HUM-003 | T-INF-007, T-HUM-012 |
| T-INF-007 | S5 | T-INF-003, T-HUM-009, T-INF-008, T-INF-009 | T-SEC-002, T-QA-004 |
| T-GW-007 | S6 | T-GW-002 | T-WEB-011 |
| T-GW-008 | S6 | T-GW-006 | T-WEB-009, T-WEB-010 |
| T-WEB-009 | S6 | T-WEB-007, T-GW-008 | T-QA-003, T-REL-001, T-WEB-018 |
| T-WEB-010 | S6 | T-GW-008 | T-REL-001 |
| T-WEB-011 | S6 | T-GW-007 | T-REL-001 |
| T-WEB-012 | S6 | T-WEB-008 | T-QA-003 |
| T-GW-009 | S6 | T-AUTH-003, T-OBS-001 | T-GW-016 |
| T-QA-003 | S6 | T-WEB-009, T-WEB-012 | T-REL-001 |
| T-SEC-002 | S6 | T-GW-006, T-INF-007 | T-REL-001 |
| T-REL-001 | S6 | T-WEB-009, T-WEB-010, T-WEB-011, T-QA-002, T-QA-003, T-SEC-002 | T-HUM-010 |
| T-HUM-010 | S6 | T-REL-001 | — |
| T-HUM-011 | S7 | — | T-HUM-013, T-KB-001 |
| T-WRK-001 | S7 | T-DB-002, T-DB-003, T-INF-009 | T-GW-010, T-WRK-002, T-GW-011, T-GW-013, T-GW-016, T-GW-017, T-AI-013 |
| T-GW-010 | S7 | T-WRK-001, T-GW-003 | T-WEB-013 |
| T-MLS-007 | S7 | T-MLS-005, T-HUM-004 | T-WRK-002 |
| T-WRK-002 | S7 | T-WRK-001, T-MLS-007 | T-WRK-003, T-QA-004, T-INT-002 |
| T-GW-011 | S7 | T-WRK-001, T-INF-006 | T-WEB-013 |
| T-WEB-013 | S7 | T-GW-010, T-GW-011 | T-REL-002 |
| T-HUM-012 | S7 | T-HUM-009 | T-INT-001 |
| T-INT-001 | S7 | T-HUM-012, T-DB-003 | T-WRK-003, T-INT-002 |
| T-WRK-003 | S7 | T-INT-001, T-WRK-002 | T-WEB-014 |
| T-WEB-014 | S7 | T-WRK-003 | T-REL-002 |
| T-QA-004 | S7 | T-WRK-002, T-INF-007 | T-QA-005 |
| T-MLS-008 | S8 | T-MLS-005 | T-GW-012 |
| T-GW-012 | S8 | T-MLS-008, T-GW-006 | T-WEB-015 |
| T-WEB-015 | S8 | T-GW-012, T-WEB-006 | T-REL-002 |
| T-GW-013 | S8 | T-WRK-001, T-GW-006 | T-WEB-016 |
| T-WEB-016 | S8 | T-GW-013 | T-REL-002 |
| T-GW-014 | S8 | T-GW-006 | — |
| T-HUM-013 | S7 | T-HUM-011 | T-KB-001, T-AI-002 |
| T-KB-001 | S8 | T-RUL-002, T-HUM-013, T-HUM-011 | T-AI-001, T-AI-015 |
| T-KB-002 | S7 | T-DB-001 | T-AI-001, T-AI-016 |
| T-AI-001 | S8 | T-KB-001, T-KB-002 | T-AI-003, T-AI-004 |
| T-AI-002 | S7 | T-GW-001, T-HUM-013 | T-AI-004, T-AI-005, T-AI-006, T-AI-010, T-AI-012, T-AI-015 |
| T-AI-003 | S8 | T-AI-001 | T-AI-016 |
| T-AI-004 | S8 | T-AI-001, T-AI-002 | T-WEB-017, T-AI-007, T-AI-008 |
| T-AI-005 | S8 | T-AI-002 | T-WEB-017, T-AI-007, T-AI-010 |
| T-AI-006 | S9 | T-AI-002, T-DB-002 | — |
| T-INT-002 | S9 | T-INT-001, T-WRK-002 | T-REL-002, T-AI-012 |
| T-GW-015 | S9 | T-GW-006 | T-REL-002 |
| T-WEB-017 | S9 | T-AI-004, T-AI-005 | T-WEB-019 |
| T-AI-007 | S9 | T-AI-004, T-AI-005 | — |
| T-AI-008 | S9 | T-AI-004, T-OBS-001 | — |
| T-WEB-018 | S9 | T-WEB-009 | — |
| T-GW-016 | S9 | T-WRK-001, T-GW-009 | T-REL-002 |
| T-GW-017 | S9 | T-WRK-001, T-AUTH-001 | T-REL-002 |
| T-REL-002 | S9 | T-INT-002, T-GW-015, T-GW-016, T-GW-017, T-WEB-013, T-WEB-014, T-WEB-015, T-WEB-016 | T-QA-005, T-SEC-003, T-DOC-001, T-HUM-015 |
| T-OBS-002 | S10 | T-OBS-001 | — |
| T-QA-005 | S10 | T-REL-002, T-QA-004 | T-REL-003 |
| T-SEC-003 | S10 | T-REL-002 | T-REL-003 |
| T-DOC-001 | S10 | T-REL-002 | T-HUM-014 |
| T-HUM-014 | S10 | T-DOC-001 | T-REL-003 |
| T-MLD-008 | S10 | T-HUM-008 | — |
| T-REL-003 | S10 | T-QA-005, T-SEC-003, T-HUM-014 | T-REL-004 |
| T-HUM-015 | S10 | T-REL-002 | — |
| T-AI-009 | S11 | T-MLS-005 | T-AI-011 |
| T-AI-010 | S11 | T-AI-002, T-AI-005 | T-AI-011, T-AI-013, T-AI-014 |
| T-AI-011 | S11 | T-AI-009, T-AI-010 | T-WEB-019 |
| T-WEB-019 | S11 | T-AI-011, T-WEB-017 | — |
| T-AI-012 | S11 | T-AI-002, T-INT-002 | — |
| T-AI-013 | S12 | T-AI-010, T-WRK-001 | — |
| T-AI-014 | S12 | T-AI-010 | — |
| T-AI-015 | S12 | T-AI-002, T-KB-001 | T-HUM-016 |
| T-HUM-016 | S12 | T-AI-015 | — |
| T-AI-016 | S12 | T-KB-002, T-AI-003 | — |
| T-REL-004 | S12 | T-REL-003 | — |
<!-- /GENERATED:table -->
