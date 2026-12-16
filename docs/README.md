# CodeSentinel AI: Documentation

| Phase | Folder | Start here |
|---|---|---|
| 1. Requirements | [`requirements/`](requirements/) | [PROJECT_BRIEF.md](requirements/PROJECT_BRIEF.md) |
| 2. Architecture & technical planning | [`architecture/`](architecture/) | [ARCHITECTURE.md](architecture/ARCHITECTURE.md) |
| 3. AI/LLM design | [`ai/`](ai/) | [AI_SYSTEM_DESIGN.md](ai/AI_SYSTEM_DESIGN.md) |
| 4. Task management & agent execution | [`delivery/`](delivery/) | [IMPLEMENTATION_PLAN.md](delivery/IMPLEMENTATION_PLAN.md) |
| ML specifications | [`ml/`](ml/) | [ML_ARCHITECTURE.md](ml/ML_ARCHITECTURE.md) |
| Frontend (Next.js) | [`frontend/`](frontend/) | [FRONTEND_ARCHITECTURE.md](frontend/FRONTEND_ARCHITECTURE.md) |
| Backend (Node.js / Express) | [`backend/`](backend/) | [BACKEND_ARCHITECTURE.md](backend/BACKEND_ARCHITECTURE.md) |
| Database and memory | [`data/`](data/) | [DATABASE_RELATIONSHIPS.md](data/DATABASE_RELATIONSHIPS.md) |
| Code analysis | [`analysis/`](analysis/) | [CODE_ANALYSIS_SPECIFICATION.md](analysis/CODE_ANALYSIS_SPECIFICATION.md) |
| Testing | [`testing/`](testing/) | [delivery/TESTING_STRATEGY.md](delivery/TESTING_STRATEGY.md) |
| Security | [`security/`](security/) | [THREAT_MODEL.md](security/THREAT_MODEL.md) |
| Operations & deployment | [`operations/`](operations/) | [DEPLOYMENT.md](operations/DEPLOYMENT.md) |
| Decisions | [`architecture/ADR/`](architecture/ADR/) | [ADR index](architecture/ADR/README.md) |
| Rules for coding agents | repository root | [AGENTS.md](../AGENTS.md) · [CLAUDE.md](../CLAUDE.md) + `.claude/` (Claude Code rules, skills, subagents, settings) |
| Archive | [`archive/`](archive/) | Superseded drafts (reference only) |

## Phase 1 additions (`requirements/`)

| Document | Purpose |
|---|---|
| [PRD.md](requirements/PRD.md) | Product requirements: feature catalogue F-01 – F-20, journeys, release plan |
| [ACCEPTANCE_CRITERIA.md](requirements/ACCEPTANCE_CRITERIA.md) | Feature- and release-level acceptance conditions |

## ML specifications (`ml/`)

| Document | Purpose |
|---|---|
| [ML_ARCHITECTURE.md](ml/ML_ARCHITECTURE.md) | ML service and offline research architecture, layout, rules, commands |
| [MODEL_REGISTRY.md](ml/MODEL_REGISTRY.md) | Model-set bundles, manifest, storage, integrity, index |
| [CODEBERT_SPECIFICATION.md](ml/CODEBERT_SPECIFICATION.md) | CodeBERT architecture, windows, training, ONNX INT8, IG |
| [XGBOOST_SPECIFICATION.md](ml/XGBOOST_SPECIFICATION.md) | XGBoost configuration, tuning, serving, SHAP |
| [GRADIENT_BOOSTING_SPECIFICATION.md](ml/GRADIENT_BOOSTING_SPECIFICATION.md) | scikit-learn Gradient Boosting configuration, persistence, serving |
| [FEATURE_ENGINEERING.md](ml/FEATURE_ENGINEERING.md) | FEATURE_SPEC v1: 49 features, extraction algorithms, change process |
| [DATA_PREPROCESSING.md](ml/DATA_PREPROCESSING.md) | Sanitizing, language detection, parsing, segmentation, normalization |
| [MODEL_TRAINING.md](ml/MODEL_TRAINING.md) | Training pipeline stages, scripts, commands, reproducibility |
| [MODEL_SERVING.md](ml/MODEL_SERVING.md) | FastAPI endpoints, lifecycle, concurrency, security, container |
| [MODEL_VERSIONING.md](ml/MODEL_VERSIONING.md) | Version schemes, lifecycle, promotion, compatibility, rollback |
| [INFERENCE_PIPELINE.md](ml/INFERENCE_PIPELINE.md) | Step-by-step prediction workflow, findings, fingerprints |
| [MODEL_COMPARISON.md](ml/MODEL_COMPARISON.md) | Benchmark comparison framework and result tables |
| [ML_MODEL_SPECIFICATION.md](ml/ML_MODEL_SPECIFICATION.md) | CodeBERT, XGBoost, Gradient Boosting, features, ensemble, versioning |
| [DATASET_SPECIFICATION.md](ml/DATASET_SPECIFICATION.md) | Dataset sources, labels, preprocessing, dedup and splits |
| [MODEL_EVALUATION.md](ml/MODEL_EVALUATION.md) | Training procedure, metrics, experiments, statistics, gates |
| [MODEL_CARD.md](ml/MODEL_CARD.md) | System-level card for the deployed ensemble (filled at release) |
| [MODEL_DRIFT_MONITORING.md](ml/MODEL_DRIFT_MONITORING.md) | Drift signals, PSI thresholds, jobs, response playbook |
| [DATASET_LICENSES.md](ml/DATASET_LICENSES.md) | Licence register for datasets, base models and KB sources |

## Frontend specifications (`frontend/`)

| Document | Purpose |
|---|---|
| [FRONTEND_ARCHITECTURE.md](frontend/FRONTEND_ARCHITECTURE.md) | Frontend structure, rendering, config, security, performance budgets |
| [UI_UX_SPECIFICATION.md](frontend/UI_UX_SPECIFICATION.md) | Screens, flows, dashboard design, interactions, microcopy |
| [COMPONENT_ARCHITECTURE.md](frontend/COMPONENT_ARCHITECTURE.md) | Component layers, inventory, contracts, patterns |
| [STATE_MANAGEMENT.md](frontend/STATE_MANAGEMENT.md) | Server, URL, UI and stream state |
| [FRONTEND_API_INTEGRATION.md](frontend/FRONTEND_API_INTEGRATION.md) | BFF, typed clients, streams, uploads, error mapping |
| [ROUTING_SPECIFICATION.md](frontend/ROUTING_SPECIFICATION.md) | Pages, route protection, navigation, URL params |
| [RESPONSIVE_DESIGN.md](frontend/RESPONSIVE_DESIGN.md) | Mobile, tablet and desktop behaviour |

## Backend specifications (`backend/`)

| Document | Purpose |
|---|---|
| [BACKEND_ARCHITECTURE.md](backend/BACKEND_ARCHITECTURE.md) | Express app and worker structure, layering, pipeline, lifecycle, commands |
| [API_SPECIFICATION.md](backend/API_SPECIFICATION.md) | Endpoint implementation map: access, middleware, schema, module, errors, rate tiers |
| [BUSINESS_LOGIC.md](backend/BUSINESS_LOGIC.md) | Business rules BR-1 – BR-14 with owners and tests |
| [AUTHENTICATION_FLOW.md](backend/AUTHENTICATION_FLOW.md) | OAuth sign-in, sessions, Gateway JWTs, scoped tokens, service auth |
| [AUTHORIZATION_RULES.md](backend/AUTHORIZATION_RULES.md) | Roles, permission matrix, ownership enforcement, admin safeguards |
| [SERVICE_COMMUNICATION.md](backend/SERVICE_COMMUNICATION.md) | Gateway ↔ FastAPI ML and Gateway ↔ frontend implementation |
| [REQUEST_VALIDATION.md](backend/REQUEST_VALIDATION.md) | Zod validation layers, schemas, contract parity |
| [API_RESPONSE_FORMAT.md](backend/API_RESPONSE_FORMAT.md) | Response shapes, field conventions, errors, headers, streams |

## Database and memory (`data/`)

| Document | Purpose |
|---|---|
| [DATABASE_RELATIONSHIPS.md](data/DATABASE_RELATIONSHIPS.md) | Current ER diagram, references, integrity rules, cascades |
| [DATABASE_INDEXING.md](data/DATABASE_INDEXING.md) | Index catalogue, query → index mapping, plan checks |
| [CACHE_STRATEGY.md](data/CACHE_STRATEGY.md) | Cache layers, policies, invalidation matrix, stampede control |
| [USER_MEMORY_LIFECYCLE.md](data/USER_MEMORY_LIFECYCLE.md) | What is remembered per user; create, retrieve, expire, delete |
| [DATA_RETENTION.md](data/DATA_RETENTION.md) | Retention schedule for every store; deletion service levels |
| [DATA_MIGRATION.md](data/DATA_MIGRATION.md) | Migration runner, expand/contract, deploy order |

Collection definitions: [architecture/DATABASE_SCHEMA](architecture/DATABASE_SCHEMA.md) (MONGODB_COLLECTIONS). Redis key naming and catalogue: [architecture/REDIS_DESIGN](architecture/REDIS_DESIGN.md) (REDIS_KEY_DESIGN).

## Code analysis (`analysis/`)

| Document | Purpose |
|---|---|
| [CODE_ANALYSIS_SPECIFICATION.md](analysis/CODE_ANALYSIS_SPECIFICATION.md) | What is analyzed and detected; categories, severities, limits |
| [SUPPORTED_LANGUAGES.md](analysis/SUPPORTED_LANGUAGES.md) | Language support matrix, experimental languages |
| [CODE_INPUT_VALIDATION.md](analysis/CODE_INPUT_VALIDATION.md) | Every accepted input and limit, by layer |
| [STATIC_ANALYSIS_DESIGN.md](analysis/STATIC_ANALYSIS_DESIGN.md) | Rule engine tiers, rule format, quality bar |
| [VULNERABILITY_DETECTION.md](analysis/VULNERABILITY_DETECTION.md) | Security rules per language and model-based detection |
| [BUG_DETECTION.md](analysis/BUG_DETECTION.md) | Bug rules and limits of model signals |
| [CODE_QUALITY_METRICS.md](analysis/CODE_QUALITY_METRICS.md) | Complexity, Halstead, maintainability index, quality rules |
| [MODEL_OUTPUT_SCHEMA.md](analysis/MODEL_OUTPUT_SCHEMA.md) | Standard output structures, enums, invariants |
| [CONFIDENCE_SCORING.md](analysis/CONFIDENCE_SCORING.md) | Meaning of every score; policies; UI wording |
| [FALSE_POSITIVE_HANDLING.md](analysis/FALSE_POSITIVE_HANDLING.md) | Prevention, user workflow, suppression, feedback loop |
| [MODEL_EXPLAINABILITY.md](analysis/MODEL_EXPLAINABILITY.md) | Explanation layers E1–E6 and honesty rules |
| [ANALYSIS_PIPELINE.md](analysis/ANALYSIS_PIPELINE.md) | End-to-end flows across services |

Parsing strategy (CODE_PARSING_STRATEGY): [ml/DATA_PREPROCESSING](ml/DATA_PREPROCESSING.md) §3–§5. Upload policy (FILE_UPLOAD_POLICY): [analysis/CODE_INPUT_VALIDATION](analysis/CODE_INPUT_VALIDATION.md) + [security/UNTRUSTED_CODE_HANDLING](security/UNTRUSTED_CODE_HANDLING.md).

## Testing (`testing/`)

Overall approach: [delivery/TESTING_STRATEGY](delivery/TESTING_STRATEGY.md).

| Document | Purpose |
|---|---|
| [UNIT_TEST_PLAN.md](testing/UNIT_TEST_PLAN.md) | Unit inventory per service, rules, commands |
| [INTEGRATION_TEST_PLAN.md](testing/INTEGRATION_TEST_PLAN.md) | Service, contract and cross-service integration |
| [E2E_TEST_PLAN.md](testing/E2E_TEST_PLAN.md) | Playwright user journeys, browsers, rules |
| [API_TEST_PLAN.md](testing/API_TEST_PLAN.md) | Generic and endpoint-specific API cases, contract checks |
| [AUTH_TESTING.md](testing/AUTH_TESTING.md) | OAuth, JWT, scoped tokens, authorization matrix |
| [SECURITY_TEST_PLAN.md](testing/SECURITY_TEST_PLAN.md) | Automated scans and threat-traced test cases |
| [PERFORMANCE_TEST_PLAN.md](testing/PERFORMANCE_TEST_PLAN.md) | Targets, k6 scenarios L1–L8, component benchmarks |
| [ML_TESTING.md](testing/ML_TESTING.md) | Pipeline, artefact, data and behaviour tests for models |
| [MODEL_REGRESSION_TESTING.md](testing/MODEL_REGRESSION_TESTING.md) | Regression gate MR-1 – MR-9 and golden outputs |

## Security (`security/`)

General controls: [architecture/SECURITY](architecture/SECURITY.md).

| Document | Purpose |
|---|---|
| [THREAT_MODEL.md](security/THREAT_MODEL.md) | Assets, boundaries, threat register T1–T32, abuse cases |
| [UNTRUSTED_CODE_HANDLING.md](security/UNTRUSTED_CODE_HANDLING.md) | Rules for submitted code at every stage |
| [CODE_EXECUTION_SANDBOX.md](security/CODE_EXECUTION_SANDBOX.md) | No code execution; analyzer subprocess sandbox |
| [RATE_LIMITING.md](security/RATE_LIMITING.md) | Tiers, quotas, IP blocks, responses |
| [SECRET_DETECTION.md](security/SECRET_DETECTION.md) | Detector catalogue for user code, AI masking, repo and telemetry |
| [DEPENDENCY_SECURITY.md](security/DEPENDENCY_SECURITY.md) | Admission, monitoring and update of dependencies |
| [AUDIT_LOGGING.md](security/AUDIT_LOGGING.md) | Audited actions and rules |
| [PRIVACY_POLICY_REQUIREMENTS.md](security/PRIVACY_POLICY_REQUIREMENTS.md) | Data inventory, privacy requirements, notice content |

## Operations (`operations/`)

| Document | Purpose |
|---|---|
| [DEPLOYMENT.md](operations/DEPLOYMENT.md) | Setup, release types, deploy order, release checklist |
| [DOCKER_ARCHITECTURE.md](operations/DOCKER_ARCHITECTURE.md) | Images, Dockerfiles, Compose, production topology |
| [CI_CD_PIPELINE.md](operations/CI_CD_PIPELINE.md) | Workflows, required checks, deploy and model-release pipelines |
| [ENVIRONMENT_CONFIGURATION.md](operations/ENVIRONMENT_CONFIGURATION.md) | Environments, per-env values, secret stores, rotation |
| [FAILURE_HANDLING.md](operations/FAILURE_HANDLING.md) | Failure catalogue and operator runbooks |
| [BACKUP_AND_RECOVERY.md](operations/BACKUP_AND_RECOVERY.md) | Backups, restore procedure, restore tests |
| [ROLLBACK_PLAN.md](operations/ROLLBACK_PLAN.md) | Code, model-set and data rollback |

Monitoring and logging (MONITORING_AND_LOGGING): [architecture/LOGGING_MONITORING](architecture/LOGGING_MONITORING.md).

## Phase 2 documents

| Document | Purpose |
|---|---|
| [ARCHITECTURE.md](architecture/ARCHITECTURE.md) | Overall system architecture (context, containers, deployment, principles) |
| [TECH_STACK.md](architecture/TECH_STACK.md) | Selected technologies and versions (checked 2026-12-16) |
| [SYSTEM_DESIGN.md](architecture/SYSTEM_DESIGN.md) | High-level and low-level design of each service |
| [DATABASE_SCHEMA.md](architecture/DATABASE_SCHEMA.md) | MongoDB collections, indexes, Redis keys, retention |
| [API_SPECIFICATION.md](architecture/API_SPECIFICATION.md) | Gateway, webhook and ML API contracts |
| [DATA_FLOW.md](architecture/DATA_FLOW.md) | Sequence diagrams, data classes, trust boundaries |
| [AUTHENTICATION.md](architecture/AUTHENTICATION.md) | Sign-in, tokens, roles, key rotation |
| [SECURITY.md](architecture/SECURITY.md) | Policies, threat summary, controls (threats: [security/THREAT_MODEL](security/THREAT_MODEL.md)) |
| [ERROR_HANDLING.md](architecture/ERROR_HANDLING.md) | Error envelope, code catalogue, retries, degradation |
| [LOGGING_MONITORING.md](architecture/LOGGING_MONITORING.md) | Logs, metrics, traces, SLOs, alerts |
| [SCALABILITY.md](architecture/SCALABILITY.md) | Capacity model, stages, load-test summary |
| [INTEGRATIONS.md](architecture/INTEGRATIONS.md) | Google, GitHub App, Atlas, Redis, hosting, observability |
| [DEPENDENCIES.md](architecture/DEPENDENCIES.md) | Package versions, licences, compatibility matrix |
| [DESIGN_SYSTEM.md](architecture/DESIGN_SYSTEM.md) | Colour, typography, components, data-viz and accessibility rules |
| [ADR/](architecture/ADR/README.md) | 35 Architecture Decision Records |
| [SERVICE_BOUNDARIES.md](architecture/SERVICE_BOUNDARIES.md) | What each service owns and must not do; where new code goes |
| [API_CONTRACTS.md](architecture/API_CONTRACTS.md) | Inter-service channels, job/event schemas, versioning, contract tests |
| [REDIS_DESIGN.md](architecture/REDIS_DESIGN.md) | Redis key catalogue, TTL policy, memory and command budgets, failures |

> Google OAuth 2.0 and session management (AUTH_DESIGN) are covered by [AUTHENTICATION.md](architecture/AUTHENTICATION.md).

## Phase 3 documents (`ai/`)

| Document | Purpose |
|---|---|
| [AI_SYSTEM_DESIGN.md](ai/AI_SYSTEM_DESIGN.md) | Overall AI architecture |
| [LLM_SPECIFICATION.md](ai/LLM_SPECIFICATION.md) | Model selection and configuration |
| [PROMPT_ENGINEERING.md](ai/PROMPT_ENGINEERING.md) | Prompt design and management |
| [PROMPT_LIBRARY.md](ai/PROMPT_LIBRARY.md) | Reusable system and user prompts |
| [MODEL_CONFIG.md](ai/MODEL_CONFIG.md) | Effort, tokens, context limits |
| [RAG_ARCHITECTURE.md](ai/RAG_ARCHITECTURE.md) | Retrieval-augmented generation |
| [EMBEDDING_STRATEGY.md](ai/EMBEDDING_STRATEGY.md) | Embedding models and dimensions |
| [VECTOR_DATABASE.md](ai/VECTOR_DATABASE.md) | Vector database configuration |
| [CHUNKING_STRATEGY.md](ai/CHUNKING_STRATEGY.md) | Document splitting strategy |
| [RETRIEVAL_STRATEGY.md](ai/RETRIEVAL_STRATEGY.md) | Search and retrieval methodology |
| [AGENT_DESIGN.md](ai/AGENT_DESIGN.md) | Agent roles and responsibilities |
| [TOOL_DEFINITIONS.md](ai/TOOL_DEFINITIONS.md) | Tools and their schemas |
| [AGENT_WORKFLOWS.md](ai/AGENT_WORKFLOWS.md) | Agent execution workflows |
| [MEMORY_DESIGN.md](ai/MEMORY_DESIGN.md) | Short-term and long-term memory |
| [GUARDRAILS.md](ai/GUARDRAILS.md) | AI safety and output restrictions |
| [EVALUATION.md](ai/EVALUATION.md) | AI output evaluation methodology |
| [HALLUCINATION_CONTROL.md](ai/HALLUCINATION_CONTROL.md) | Grounding and verification |
| [AI_COST_OPTIMIZATION.md](ai/AI_COST_OPTIMIZATION.md) | Token and inference cost management |
| [MODEL_FALLBACK.md](ai/MODEL_FALLBACK.md) | Fallback models and failure handling |
| [AI_OBSERVABILITY.md](ai/AI_OBSERVABILITY.md) | Tracing, latency and token monitoring |

## Phase 4 documents (`delivery/`)

Generated sections are rebuilt from `tools/delivery/tasks_data.py` with `python3 tools/delivery/build_delivery.py` (use `--check` in CI).

| Document | Purpose |
|---|---|
| [IMPLEMENTATION_PLAN.md](delivery/IMPLEMENTATION_PLAN.md) | Overall development sequence, phases, gates, workflow |
| [TASKS.md](delivery/TASKS.md) | Complete task inventory (127 tasks) |
| [TASK_BREAKDOWN.md](delivery/TASK_BREAKDOWN.md) | Epics → tasks → subtasks, splitting rules |
| [TASK_DEPENDENCIES.md](delivery/TASK_DEPENDENCIES.md) | Dependency graphs and critical path |
| [SPRINT_PLAN.md](delivery/SPRINT_PLAN.md) | Sprints S0–S12, milestones, capacity |
| [AGENT_ASSIGNMENTS.md](delivery/AGENT_ASSIGNMENTS.md) | Agent roles, permissions, per-agent task lists |
| [TASK_TEMPLATE.md](delivery/TASK_TEMPLATE.md) | Standard task card, Definition of Done, dispatch prompt |
| [PROGRESS.md](delivery/PROGRESS.md) | Current progress and ready queue |
| [BLOCKERS.md](delivery/BLOCKERS.md) | Current obstacles |
| [HANDOFF.md](delivery/HANDOFF.md) | Agent-to-agent handover protocol |
| [CHANGELOG.md](delivery/CHANGELOG.md) | Changes made |
| [DECISIONS.md](delivery/DECISIONS.md) | Project decisions, ADR status, pending owner decisions |
| [TESTING_STRATEGY.md](delivery/TESTING_STRATEGY.md) | Test levels, tools, CI checks, traceability, milestone test plan |
| [AGENT_ROLES.md](delivery/AGENT_ROLES.md) | Role definitions, RACI, choosing a role |
| [CODE_OWNERSHIP.md](delivery/CODE_OWNERSHIP.md) | Which agent may modify which files; enforcement |
| [MERGE_STRATEGY.md](delivery/MERGE_STRATEGY.md) | Branching, PR requirements, merge order, conflicts, reverts |

Name mapping for multi-agent files: TASK_REGISTRY → [TASKS.md](delivery/TASKS.md) + `tasks.json` · PROGRESS_TRACKER → [PROGRESS.md](delivery/PROGRESS.md) · AGENT_HANDOFF → [HANDOFF.md](delivery/HANDOFF.md) · AGENT_RULES → [AGENTS.md](../AGENTS.md).
| [tasks.json](delivery/tasks.json) | Machine-readable task data for agents and tooling |
