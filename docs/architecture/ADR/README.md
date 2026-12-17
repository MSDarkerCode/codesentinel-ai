# Architecture Decision Records

Decisions for CodeSentinel AI, recorded per [ADR-0001](0001-record-architecture-decisions.md). Use [TEMPLATE.md](TEMPLATE.md) for new records.

**Status meanings:** *Proposed*: recommended and designed against, awaiting a spike or owner confirmation · *Accepted*: in force · *Superseded*: replaced by a newer ADR (linked) · *Deprecated*: no longer relevant.

| ADR | Decision | Status | Drivers |
|---|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions as ADRs | Accepted | C-TIME-01, NFR-MNT-05 |
| [0002](0002-three-services-rest-json.md) | Three services communicating over REST/JSON | Accepted | C-TEC-01, C-TEC-02, OBJ-1 |
| [0003](0003-gateway-single-public-api.md) | Gateway is the only public business API; ML is private | Accepted | SP-03, NFR-SEC-03, AP-1 |
| [0004](0004-monorepo-pnpm-turborepo.md) | Monorepo with pnpm workspaces and Turborepo | Accepted | OQ-18, NFR-MNT-04, C-TIME-01 |
| [0005](0005-mongodb-redis-persistence.md) | MongoDB Atlas for long-term memory, Redis for short-term memory | Accepted | C-TEC-01, OBJ-5, FR-MEM-*, FR-HIST-* |
| [0006](0006-better-auth-and-gateway-jwt.md) | Better Auth for Google sign-in; short-lived JWTs for the Gateway | Proposed | FR-AUTH-01–07, OQ-04, C-TEC-01 |
| [0007](0007-bullmq-job-queue.md) | BullMQ on Redis with a separate worker process | Accepted | FR-ANL-08, NFR-AVL-04, NFR-SCAL-03 |
| [0008](0008-live-progress-sse.md) | Live progress via SSE directly to the Gateway, with polling fallback | Proposed | FR-ANL-09, OQ-07, A-18, C-TEC-11 |
| [0009](0009-cpu-inference-onnx-int8.md) | CPU inference with ONNX Runtime and INT8 quantization | Accepted | C-TEC-04, C-TEC-05, NFR-PERF-01/03, NFR-ML-04 |
| [0010](0010-ensemble-calibrated-weighted-average.md) | Ensemble = calibrated weighted average with policy thresholds | Proposed | FR-ML-07, FR-ML-08, FR-MOD-03, OQ-05, OBJ-3 |
| [0011](0011-datasets-and-splits.md) | Training on Devign + Big-Vul (deduplicated); benchmarking on the Devign test split | Proposed | OQ-02, A-07, NFR-ML-01, C-BUS-04 |
| [0012](0012-static-analysis-engine.md) | Fast in-process rules for snippets; Semgrep/Bandit for async scans | Proposed | OQ-12, FR-ML-02, NFR-PERF-01, A-12, C-BUS-05 |
| [0013](0013-github-app-integration.md) | GitHub App for repository access and PR reviews | Accepted | OQ-06, FR-INT-01–04, SP-02 |
| [0014](0014-source-code-retention.md) | Do not store code by default; opt-in persistence plus 24-hour transient copy | Proposed | OQ-10, NFR-PRIV-01, FR-HIST-01, SP-04 |
| [0015](0015-issue-fingerprints.md) | Issue fingerprint algorithm (v1) | Proposed | OQ-14, FR-HIST-05, FR-MEM-02, FR-MEM-03 |
| [0016](0016-risk-score-formula.md) | Risk score formula (0–100) | Proposed | OQ-11, FR-ML-09 |
| [0017](0017-codebert-attribution.md) | CodeBERT explanations with Integrated Gradients in a separate explain image | Proposed | OQ-13, FR-RES-06, NFR-PERF-08, NFR-PORT-05 |
| [0018](0018-vector-search.md) | Atlas Vector Search for similar-code search, FAISS fallback | Proposed | OQ-16, FR-SRCH-01/02, A-15 |
| [0019](0019-pdf-generation.md) | PDF reports generated with PDFKit in the Gateway | Accepted | OQ-22, FR-EXP-03, NFR-PORT-05 |
| [0020](0020-product-analytics-events.md) | Product analytics in a MongoDB events collection | Accepted | OQ-21, SUCCESS_METRICS §8, NFR-PRIV-03 |
| [0021](0021-hosting-topology.md) | Hosting: Vercel for Web; Render free (Singapore) for Gateway and a lite ML profile | Accepted, pending the memory gate | OQ-09, C-BUD-01/02, C-OPS-02/03, A-13, A-14 |
| [0022](0022-frontend-state-management.md) | Frontend state: Server Components + TanStack Query + Zustand + URL | Accepted | FR-DASH-02, FR-DASH-04, NFR-PERF-04/05 |
| [0023](0023-observability-stack.md) | OpenTelemetry + Prometheus-style metrics + JSON logs | Accepted | NFR-OBS-01–05, OBJ-1 |
| [0024](0024-api-conventions.md) | API conventions: versioned REST, cursor pagination, one error envelope | Accepted | FR-SYS-02, FR-SYS-05–07, NFR-CMP-03 |
| [0025](0025-language-support.md) | Language support: C, C++, Python, JavaScript in R1; TypeScript first in R2 | Accepted | OQ-03, FR-ANL-03, C-TEC-08 |
| [0026](0026-runtime-and-toolchain-versions.md) | Runtime and toolchain versions: Node 26 LTS, Python 3.13, TypeScript 6.0 | Accepted | TECH_STACK §1, DEPENDENCIES §2 |
| [0027](0027-llm-assistance-layer.md) | Add an LLM assistance layer ("CodeSentinel Assist") behind feature flags | Proposed | OBJ-6, FR-AI-01–12, FR-OPT-01, OQ-24 |
| [0028](0028-primary-llm-claude-haiku.md) | Claude Haiku 5.5 as primary LLM; Claude Sonnet 5.5 for escalation and judging | Proposed | LR-1–LR-7, NFR-AI-03, C-BUD-01 |
| [0029](0029-embeddings-voyage.md) | Voyage embeddings via the Atlas Embedding API; local voyage-4-nano fallback | Proposed | OQ-16, OQ-27, A-27, A-28, FR-SRCH-01 |
| [0030](0030-knowledge-store-and-index-budget.md) | Knowledge store design within the 3-index limit of the Atlas free cluster | Proposed | C-BUD-02, A-15, NFR-AI-07 |
| [0031](0031-verify-fixes-before-display.md) | AI fixes are shown only after verification by CodeSentinel's analyzers | Accepted | FR-AI-02, NFR-AI-05, AIP-3 |
| [0032](0032-agents-bounded-read-only-tools.md) | Agents are bounded single-agent loops with read-only, scoped tools | Accepted | AIP-4, AIP-5, AT-3 |
| [0033](0033-ai-orchestration-in-gateway.md) | AI orchestration runs in the Gateway; the ML service provides analyzer and embedding tools | Accepted | C-TEC-02, AIC-2, AIC-7 |
| [0034](0034-prompt-registry-versioning.md) | Prompts are versioned files with eval-gated releases | Accepted | PE-12, NFR-MNT-05 |
| [0035](0035-ai-consent-and-provider-policy.md) | Per-provider consent for code; second provider only for code-free tasks | Proposed | FR-AI-07, NFR-AI-08, NFR-PRIV-06, OQ-25 |

## Phase 1 Open Questions → ADRs

| Open question | Resolved by |
|---|---|
| OQ-02 Dataset and split | [ADR-0011](0011-datasets-and-splits.md) |
| OQ-03 TypeScript/Java in R1 | [ADR-0025](0025-language-support.md) |
| OQ-04 Session strategy | [ADR-0006](0006-better-auth-and-gateway-jwt.md) |
| OQ-05 Ensemble method | [ADR-0010](0010-ensemble-calibrated-weighted-average.md) |
| OQ-06 GitHub access | [ADR-0013](0013-github-app-integration.md) |
| OQ-07 Live progress transport | [ADR-0008](0008-live-progress-sse.md) |
| OQ-09 Backend hosting | [ADR-0021](0021-hosting-topology.md) (decided; memory gate pending) |
| OQ-10 Past scans without code | [ADR-0014](0014-source-code-retention.md) |
| OQ-11 Risk score formula | [ADR-0016](0016-risk-score-formula.md) |
| OQ-12 Static rule engine | [ADR-0012](0012-static-analysis-engine.md) (pending licence check) |
| OQ-13 CodeBERT attribution | [ADR-0017](0017-codebert-attribution.md) |
| OQ-14 Fingerprints | [ADR-0015](0015-issue-fingerprints.md) |
| OQ-16 Vector search | [ADR-0018](0018-vector-search.md) |
| OQ-18 Monorepo tooling | [ADR-0004](0004-monorepo-pnpm-turborepo.md) |
| OQ-21 Analytics | [ADR-0020](0020-product-analytics-events.md) |
| OQ-22 PDF generation | [ADR-0019](0019-pdf-generation.md) |
| OQ-19 LLM provider | [ADR-0028](0028-primary-llm-claude-haiku.md) (proposed) |
| OQ-25 Second LLM provider | [ADR-0035](0035-ai-consent-and-provider-policy.md) (proposed) |
| OQ-27 Embedding bake-off | [ADR-0029](0029-embeddings-voyage.md) (pending bake-off) |

Still open (not architecture decisions): OQ-01 budget ceiling, OQ-08 final limits (after load tests), OQ-15 guest abuse protection, OQ-17 privacy notice, OQ-20 beta recruitment, OQ-23 S2 storage, OQ-24 AI scope promotion, OQ-26 KB licences, OQ-28 chat feature.
