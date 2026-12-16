# Project Brief: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DOC-01 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Status | For review |
| Related | [SCOPE](SCOPE.md) · [USER_PERSONAS](USER_PERSONAS.md) · [FUNCTIONAL_REQUIREMENTS](FUNCTIONAL_REQUIREMENTS.md) · [SUCCESS_METRICS](SUCCESS_METRICS.md) |

---

## 1. One-Line Summary

**CodeSentinel AI is a web platform that scans source code with three machine-learning models plus static rules, explains every risk it finds, and remembers each user's history so their recurring mistakes become visible over time.**

---

## 2. Project Idea

Developers can paste code, upload files or connect a GitHub repository. CodeSentinel AI then:

1. Breaks the code into **functions** (units of analysis).
2. Runs **deterministic static rules** for known-dangerous patterns.
3. Scores each function with **three ML models**: CodeBERT, XGBoost and Gradient Boosting.
4. **Combines** their calibrated outputs into one verdict and a 0–100 risk score.
5. **Explains** each finding (which rule fired, which features or tokens pushed the score up).
6. **Saves** the scan to the user's history and learns from their feedback.

Everything is presented in **one interactive dashboard** with three linked views:

| View | Answers the question |
|---|---|
| **Code-analysis results** | *What is wrong with this code and where?* |
| **Model outputs** | *What did each model think, how sure was it, and did they agree?* |
| **User history** | *How is my code quality changing, and what mistakes do I keep making?* |

The system is built as **three services** (Next.js web app, Node.js/Express gateway, Python/FastAPI ML service) that talk over **REST/JSON**. It stores data in **Redis** (short-term memory) and **MongoDB Atlas** (long-term memory), and users sign in with **Google OAuth 2.0**.

---

## 3. Problem Statement

### 3.1 The problem

| # | Problem | Who feels it | Consequence |
|---|---|---|---|
| PR-1 | Rule-based linters catch **surface patterns** but miss semantic defect patterns that span several lines or depend on context | All developers | Bugs and vulnerabilities reach review or production |
| PR-2 | ML-based detectors return a **bare probability** with no reason | Developers, reviewers | Low trust → findings are ignored |
| PR-3 | Tools give **one-off reports** with no memory | Students, juniors | The same class of mistake repeats; no learning loop |
| PR-4 | Existing tools are **noisy**; there is no easy way to say "this is a false positive" and have the tool remember it | Professional developers | Alert fatigue |
| PR-5 | Different detectors **disagree silently**; users can't see that disagreement | Reviewers, tech leads | Users can't tell how much to trust a result |

### 3.2 Problem statement (formal)

> Developers lack a single, explainable and memory-aware tool that combines static rules and multiple learned models to find risky code, shows *why* each piece of code was flagged, and tracks a user's recurring weaknesses over time. As a result, defect-prone code goes unnoticed, findings are distrusted, and the same mistakes are repeated.

### 3.3 Why now

- Pretrained code models such as CodeBERT are freely available and can be fine-tuned on student-accessible hardware such as free cloud GPUs.
- ONNX Runtime and quantization make transformer inference practical on **CPU-only** hosting.
- Managed free tiers (MongoDB Atlas, hosted Redis, Vercel) make a multi-service deployment affordable for an individual developer.

---

## 4. Objectives

Objectives follow SMART form. Detailed measures are in [SUCCESS_METRICS.md](SUCCESS_METRICS.md).

| ID | Objective | Measure (summary) | Target date |
|---|---|---|---|
| **OBJ-1** | Build a working **3-service platform** that communicates over REST/JSON and starts with one command | All services healthy via `docker compose up`; public demo deployed | End of Phase P8 (Week 10) |
| **OBJ-2** | **Train and benchmark 3 ML models** on a public vulnerability dataset using a documented, leakage-free protocol | Benchmark table with Acc/Prec/Rec/F1/ROC-AUC/latency for all 3 models + ensemble | End of Phase P2 (Week 4) |
| **OBJ-3** | Make the **ensemble** at least as good as the best single model | Ensemble F1 ≥ best single-model F1 on the held-out test split | End of Phase P2 |
| **OBJ-4** | Deliver a **unified dashboard** with 3 cross-linked views | All 3 views live; filtering in one view updates the others | End of Phase P4 (Week 6) |
| **OBJ-5** | Provide **persistent user memory** across 2 data stores | History, trends, preferences and feedback survive sign-out and redeploys | End of Phase P4 |
| **OBJ-6** | Make **every finding explainable** | 100% of findings show a source and reason; model findings show feature or token attributions | End of Phase P6 (Week 8) |
| **OBJ-7** | Keep the UX **fast and real-time** | Snippet analysis p95 < 3 s uncached; live progress for multi-file scans | End of Phase P5 (Week 7) |
| **OBJ-8** | Secure the platform with **Google OAuth 2.0** and OWASP-aligned controls | No high/critical findings in dependency and baseline security scans | End of Phase P8 |
| **OBJ-9** | Produce **portfolio evidence**: demo video, docs, measured resume bullets | Demo video, README and filled benchmark numbers published | End of Phase P8 |

---

## 5. Solution Overview

```
 Browser ──► Next.js Web App ──REST/JSON──► Express Gateway ──REST/JSON──► FastAPI ML Service
              (React UI, OAuth)               (auth, limits,                (parse, rules,
                                               jobs, memory)                 3 models, explain)
                                                  │      │
                                               Redis   MongoDB Atlas
                                           (short-term) (long-term)
```

| Service | Role |
|---|---|
| **Web (Next.js / React / TypeScript)** | Dashboards, code editor with inline findings, history and insights pages, Google sign-in |
| **Gateway (Node.js / Express)** | Single public API: auth checks, rate limits, caching, job queue, history and memory APIs, GitHub integration, live progress stream |
| **ML (Python / FastAPI)** | Private service: code parsing, static rules, feature extraction, model inference, ensembling, explanations, embeddings |

The architecture is specified in the Phase 2 documents, starting with [ARCHITECTURE.md](../architecture/ARCHITECTURE.md). The earlier single-file draft is kept for reference in [archive/TECHNICAL_DESIGN_DRAFT.md](../archive/TECHNICAL_DESIGN_DRAFT.md) and is superseded by Phase 2.

---

## 6. Key Differentiators

| Differentiator | Compared with a typical linter | Compared with a single ML detector |
|---|---|---|
| Rules **and** 3 models, calibrated and combined | Finds semantic patterns rules miss | Lower variance; disagreement is visible |
| Explanation for every finding | Same (rules have reasons) | Adds SHAP and token heatmaps |
| Per-user memory (history, suppression, weaknesses) | Linters have no memory | Detectors have no memory |
| Live, interactive dashboard | CLI-first | Usually a notebook or API |
| Feedback loop into training data | N/A | Models can improve from real use |

---

## 7. Stakeholders

| Stakeholder | Interest | Involvement |
|---|---|---|
| Manav Sharma (owner, developer, ML engineer) | Build, learn, portfolio | Responsible and accountable for everything |
| Target users (see [USER_PERSONAS](USER_PERSONAS.md)) | Useful, trustworthy findings | Feedback during beta |
| Recruiters and interviewers | Evaluate engineering depth | Consume demo, docs, code |
| Faculty or mentors (optional) | Academic review | Informal review |
| Third-party providers (Google, GitHub, MongoDB, Redis host, Vercel) | Terms of service | Constraints only |

---

## 8. Deliverables

| # | Deliverable | Format |
|---|---|---|
| D1 | Requirements document set (this folder) | Markdown |
| D2 | Source code monorepo (web, gateway, ml, ml-research, infra) | GitHub repository |
| D3 | Trained model artefacts + model cards | ONNX / JSON / pickle + Markdown |
| D4 | Benchmark report | Markdown + plots |
| D5 | Deployed demo | Public URL |
| D6 | API documentation | OpenAPI 3 specs |
| D7 | Demo video (3–5 min) | MP4 |
| D8 | Final README + architecture docs | Markdown |

---

## 9. High-Level Timeline

| Phase | Weeks | Focus |
|---|---|---|
| P0 | 1 | Foundations: repo, Docker Compose, CI skeleton |
| P1 | 2 | Auth and app shell |
| P2 | 2–4 | Datasets, training, benchmarking |
| P3 | 4–5 | Core snippet analysis end to end |
| P4 | 6 | History, memory, unified dashboard |
| P5 | 7 | Async jobs, uploads, repo scans, live progress |
| P6 | 8 | Explainability and feedback |
| P7 | 9 | GitHub PR bot, exports, semantic search |
| P8 | 10 | Hardening, observability, launch |

---

## 10. Document Map

| # | Document | Purpose |
|---|---|---|
| 01 | **PROJECT_BRIEF.md** | Project idea, problem and objectives (this file) |
| 02 | [SCOPE.md](SCOPE.md) | In-scope and out-of-scope features |
| 03 | [USER_PERSONAS.md](USER_PERSONAS.md) | Target users and their needs |
| 04 | [USER_STORIES.md](USER_STORIES.md) | User stories and acceptance criteria |
| 05 | [USE_CASES.md](USE_CASES.md) | Detailed user interaction scenarios |
| 06 | [FUNCTIONAL_REQUIREMENTS.md](FUNCTIONAL_REQUIREMENTS.md) | What the system must do |
| 07 | [NON_FUNCTIONAL_REQUIREMENTS.md](NON_FUNCTIONAL_REQUIREMENTS.md) | Performance, reliability, scalability, security |
| 08 | [CONSTRAINTS.md](CONSTRAINTS.md) | Technical, budget and business constraints |
| 09 | [GLOSSARY.md](GLOSSARY.md) | Common terminology and definitions |
| 10 | [SUCCESS_METRICS.md](SUCCESS_METRICS.md) | How project success is measured |
| 11 | [ASSUMPTIONS.md](ASSUMPTIONS.md) | Assumptions requiring validation |
| 12 | [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) | Unresolved requirements and decisions |
| 12a | [PRD.md](PRD.md) | Product requirements: feature catalogue F-01 – F-20, journeys, releases |
| 12b | [ACCEPTANCE_CRITERIA.md](ACCEPTANCE_CRITERIA.md) | Conditions for accepting each feature and release |

**Phase 2: Architecture and technical planning** (in `../architecture/`)

| # | Document | Purpose |
|---|---|---|
| 13 | [ARCHITECTURE.md](../architecture/ARCHITECTURE.md) | Overall system architecture |
| 14 | [TECH_STACK.md](../architecture/TECH_STACK.md) | Selected technologies and versions |
| 15 | [SYSTEM_DESIGN.md](../architecture/SYSTEM_DESIGN.md) | High-level and low-level design |
| 16 | [DATABASE_SCHEMA.md](../architecture/DATABASE_SCHEMA.md) | Database entities and relationships |
| 17 | [API_SPECIFICATION.md](../architecture/API_SPECIFICATION.md) | API endpoints and contracts |
| 18 | [DATA_FLOW.md](../architecture/DATA_FLOW.md) | How data moves through the system |
| 19 | [AUTHENTICATION.md](../architecture/AUTHENTICATION.md) | Authentication and authorization |
| 20 | [SECURITY.md](../architecture/SECURITY.md) | Security policies and requirements |
| 21 | [ERROR_HANDLING.md](../architecture/ERROR_HANDLING.md) | Error handling conventions |
| 22 | [LOGGING_MONITORING.md](../architecture/LOGGING_MONITORING.md) | Logs, metrics and monitoring |
| 23 | [SCALABILITY.md](../architecture/SCALABILITY.md) | Scaling considerations |
| 24 | [INTEGRATIONS.md](../architecture/INTEGRATIONS.md) | External services and APIs |
| 25 | [DEPENDENCIES.md](../architecture/DEPENDENCIES.md) | Dependencies and compatibility |
| 26 | [DESIGN_SYSTEM.md](../architecture/DESIGN_SYSTEM.md) | UI components, colours, typography |
| 27 | [ADR/](../architecture/ADR/README.md) | Architecture Decision Records |
| 27a | [SERVICE_BOUNDARIES.md](../architecture/SERVICE_BOUNDARIES.md) | Responsibilities of each service |
| 27b | [API_CONTRACTS.md](../architecture/API_CONTRACTS.md) | Communication contracts between services |
| 27c | [REDIS_DESIGN.md](../architecture/REDIS_DESIGN.md) | Redis keys, TTLs and memory strategy |

**Frontend specifications** (in `../frontend/`): [FRONTEND_ARCHITECTURE.md](../frontend/FRONTEND_ARCHITECTURE.md) · [UI_UX_SPECIFICATION.md](../frontend/UI_UX_SPECIFICATION.md) · [COMPONENT_ARCHITECTURE.md](../frontend/COMPONENT_ARCHITECTURE.md) · [STATE_MANAGEMENT.md](../frontend/STATE_MANAGEMENT.md) · [FRONTEND_API_INTEGRATION.md](../frontend/FRONTEND_API_INTEGRATION.md) · [ROUTING_SPECIFICATION.md](../frontend/ROUTING_SPECIFICATION.md) · [RESPONSIVE_DESIGN.md](../frontend/RESPONSIVE_DESIGN.md)

**Backend specifications** (in `../backend/`): [BACKEND_ARCHITECTURE.md](../backend/BACKEND_ARCHITECTURE.md) · [API_SPECIFICATION.md](../backend/API_SPECIFICATION.md) · [BUSINESS_LOGIC.md](../backend/BUSINESS_LOGIC.md) · [AUTHENTICATION_FLOW.md](../backend/AUTHENTICATION_FLOW.md) · [AUTHORIZATION_RULES.md](../backend/AUTHORIZATION_RULES.md) · [SERVICE_COMMUNICATION.md](../backend/SERVICE_COMMUNICATION.md) · [REQUEST_VALIDATION.md](../backend/REQUEST_VALIDATION.md) · [API_RESPONSE_FORMAT.md](../backend/API_RESPONSE_FORMAT.md)

**Database and memory** (in `../data/`): [DATABASE_RELATIONSHIPS.md](../data/DATABASE_RELATIONSHIPS.md) · [DATABASE_INDEXING.md](../data/DATABASE_INDEXING.md) · [CACHE_STRATEGY.md](../data/CACHE_STRATEGY.md) · [USER_MEMORY_LIFECYCLE.md](../data/USER_MEMORY_LIFECYCLE.md) · [DATA_RETENTION.md](../data/DATA_RETENTION.md) · [DATA_MIGRATION.md](../data/DATA_MIGRATION.md)

**Code analysis** (in `../analysis/`, start at [CODE_ANALYSIS_SPECIFICATION.md](../analysis/CODE_ANALYSIS_SPECIFICATION.md)); end-to-end flow: [ANALYSIS_PIPELINE.md](../analysis/ANALYSIS_PIPELINE.md).

**ML specifications** (in `../ml/`, start at [ML_ARCHITECTURE.md](../ml/ML_ARCHITECTURE.md)): [MODEL_REGISTRY.md](../ml/MODEL_REGISTRY.md) · [CODEBERT_SPECIFICATION.md](../ml/CODEBERT_SPECIFICATION.md) · [XGBOOST_SPECIFICATION.md](../ml/XGBOOST_SPECIFICATION.md) · [GRADIENT_BOOSTING_SPECIFICATION.md](../ml/GRADIENT_BOOSTING_SPECIFICATION.md) · [FEATURE_ENGINEERING.md](../ml/FEATURE_ENGINEERING.md) · [DATA_PREPROCESSING.md](../ml/DATA_PREPROCESSING.md) · [MODEL_TRAINING.md](../ml/MODEL_TRAINING.md) · [MODEL_SERVING.md](../ml/MODEL_SERVING.md) · [MODEL_VERSIONING.md](../ml/MODEL_VERSIONING.md) · [INFERENCE_PIPELINE.md](../ml/INFERENCE_PIPELINE.md) · [MODEL_COMPARISON.md](../ml/MODEL_COMPARISON.md) · [ML_MODEL_SPECIFICATION.md](../ml/ML_MODEL_SPECIFICATION.md) · [DATASET_SPECIFICATION.md](../ml/DATASET_SPECIFICATION.md) · [MODEL_EVALUATION.md](../ml/MODEL_EVALUATION.md) · [MODEL_CARD.md](../ml/MODEL_CARD.md) · [MODEL_DRIFT_MONITORING.md](../ml/MODEL_DRIFT_MONITORING.md) · [DATASET_LICENSES.md](../ml/DATASET_LICENSES.md)

**Testing** (in `../testing/`, overall approach in [TESTING_STRATEGY.md](../delivery/TESTING_STRATEGY.md)): [UNIT_TEST_PLAN.md](../testing/UNIT_TEST_PLAN.md) · [INTEGRATION_TEST_PLAN.md](../testing/INTEGRATION_TEST_PLAN.md) · [E2E_TEST_PLAN.md](../testing/E2E_TEST_PLAN.md) · [API_TEST_PLAN.md](../testing/API_TEST_PLAN.md) · [AUTH_TESTING.md](../testing/AUTH_TESTING.md) · [SECURITY_TEST_PLAN.md](../testing/SECURITY_TEST_PLAN.md) · [PERFORMANCE_TEST_PLAN.md](../testing/PERFORMANCE_TEST_PLAN.md) · [ML_TESTING.md](../testing/ML_TESTING.md) · [MODEL_REGRESSION_TESTING.md](../testing/MODEL_REGRESSION_TESTING.md)

**Security** (in `../security/`): [THREAT_MODEL.md](../security/THREAT_MODEL.md) · [UNTRUSTED_CODE_HANDLING.md](../security/UNTRUSTED_CODE_HANDLING.md) · [CODE_EXECUTION_SANDBOX.md](../security/CODE_EXECUTION_SANDBOX.md) · [RATE_LIMITING.md](../security/RATE_LIMITING.md) · [SECRET_DETECTION.md](../security/SECRET_DETECTION.md) · [DEPENDENCY_SECURITY.md](../security/DEPENDENCY_SECURITY.md) · [AUDIT_LOGGING.md](../security/AUDIT_LOGGING.md) · [PRIVACY_POLICY_REQUIREMENTS.md](../security/PRIVACY_POLICY_REQUIREMENTS.md)

**Operations** (in `../operations/`): [DEPLOYMENT.md](../operations/DEPLOYMENT.md) · [DOCKER_ARCHITECTURE.md](../operations/DOCKER_ARCHITECTURE.md) · [CI_CD_PIPELINE.md](../operations/CI_CD_PIPELINE.md) · [ENVIRONMENT_CONFIGURATION.md](../operations/ENVIRONMENT_CONFIGURATION.md) · [FAILURE_HANDLING.md](../operations/FAILURE_HANDLING.md) · [BACKUP_AND_RECOVERY.md](../operations/BACKUP_AND_RECOVERY.md) · [ROLLBACK_PLAN.md](../operations/ROLLBACK_PLAN.md)

**Phase 3: AI/LLM-specific documentation** (in `../ai/`): start at [AI_SYSTEM_DESIGN.md](../ai/AI_SYSTEM_DESIGN.md), which lists all 20 documents.

**Phase 4: Task management and AI agent execution** (in `../delivery/`): start at [IMPLEMENTATION_PLAN.md](../delivery/IMPLEMENTATION_PLAN.md); tasks, sprints, agent assignments, handoffs, progress, blockers, changelog, decisions and [TESTING_STRATEGY.md](../delivery/TESTING_STRATEGY.md). Global rules for coding agents: [AGENTS.md](../../AGENTS.md) at the repository root.

### ID conventions used across all documents

| Prefix | Meaning | Defined in |
|---|---|---|
| `OBJ-n` | Objective | PROJECT_BRIEF |
| `P1`–`P5`, `AP1`–`AP2` | Persona / anti-persona | USER_PERSONAS |
| `US-nnn` | User story | USER_STORIES |
| `UC-nn` | Use case | USE_CASES |
| `FR-<AREA>-nn` | Functional requirement | FUNCTIONAL_REQUIREMENTS |
| `NFR-<AREA>-nn` | Non-functional requirement | NON_FUNCTIONAL_REQUIREMENTS |
| `C-<TYPE>-nn` | Constraint | CONSTRAINTS |
| `SM-nn` | Success metric | SUCCESS_METRICS |
| `A-nn` | Assumption | ASSUMPTIONS |
| `OQ-nn` | Open question | OPEN_QUESTIONS |
| `R1`–`R3` | Release (MVP / Advanced / Stretch) | SCOPE |
| `ADR-nnnn` | Architecture decision | ADR/ |

---

## 11. Approval

| Role | Name | Decision | Date |
|---|---|---|---|
| Owner | Manav Sharma | ☐ Approved ☐ Changes requested | |
| Reviewer (optional) | | ☐ Approved ☐ Changes requested | |
