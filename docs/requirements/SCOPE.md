# Scope: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DOC-02 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [PROJECT_BRIEF](PROJECT_BRIEF.md) · [FUNCTIONAL_REQUIREMENTS](FUNCTIONAL_REQUIREMENTS.md) · [CONSTRAINTS](CONSTRAINTS.md) · [OPEN_QUESTIONS](OPEN_QUESTIONS.md) |

---

## 1. Purpose

This document sets the boundary of CodeSentinel AI: what will be built, in which release, and what will deliberately **not** be built. Every in-scope item maps to functional requirements (`FR-*`) in [FUNCTIONAL_REQUIREMENTS.md](FUNCTIONAL_REQUIREMENTS.md).

---

## 2. Release Plan

| Release | Name | Priority band | Phases | Goal |
|---|---|---|---|---|
| **R1** | MVP | **Must** | P0–P4 | A signed-in user can analyze a snippet, see results from all 3 models with explanations of rule findings, and find it again in history on a unified dashboard |
| **R2** | Advanced | **Should** (+ some **Could**) | P5–P7 | Multi-file and repo scans with live progress, ML explainability, feedback and memory, GitHub PR bot, exports, semantic search |
| **R3** | Stretch | **Could** | Post-launch | CLI / IDE extension, teams, scheduled scans, LLM fix suggestions |

Priorities use **MoSCoW**: **M**ust, **S**hould, **C**ould, **W**on't (this time).

---

## 3. In Scope

### 3.1 R1: MVP (Must)

| Area | Included capability | FR references |
|---|---|---|
| Authentication | Google OAuth 2.0 sign-in, sessions, sign-out, protected routes, admin role, blocking disabled accounts | FR-AUTH-01–05, FR-AUTH-07 |
| Snippet analysis | Monaco editor input, language auto-detect, supported languages (C, C++, Python, JavaScript), size limits, synchronous analysis, result cache, degraded rules-only mode | FR-ANL-01–05, FR-ANL-11, FR-ANL-12 |
| ML pipeline | Function segmentation, static rules, feature extraction, CodeBERT / XGBoost / Gradient Boosting inference, calibration + ensemble, policy modes, risk score, model version stamping, models endpoint | FR-ML-01–11 |
| Results view | Issue list, inline editor markers, group/sort/filter, issue detail, raw JSON | FR-RES-01–04, FR-RES-07 |
| Model outputs view | Per-model outputs, agreement matrix, ensemble breakdown, latency | FR-MOD-01–04 |
| History | Persisted scans, history list with filters, trend charts, recent-scan cache, delete scan | FR-HIST-01–04, FR-HIST-06 |
| Unified dashboard | 3 views on one page, cross-filtering, KPI row, URL-synced filters | FR-DASH-01–04 |
| Preferences | Preference CRUD, applied to scans, theme | FR-PREF-01–03 |
| Admin (basic) | Admin dashboard with service health and usage | FR-ADM-01 |
| Guest mode | Limited, non-persisted demo scans with example snippets | FR-GST-01–03 |
| Platform | Health endpoints, error envelope, request IDs, rate limits and quotas, idempotency, API versioning, OpenAPI docs | FR-SYS-01–07 |

### 3.2 R2: Advanced (Should / Could)

| Area | Included capability | Priority | FR references |
|---|---|---|---|
| Account | Self-service account and data deletion | Should | FR-AUTH-06 |
| Bulk analysis | File/ZIP upload with validation, async jobs, live progress (SSE), GitHub repo scan, job cancel | Should | FR-ANL-06–10, FR-ANL-13 |
| Explainability | SHAP for tree models, token heatmap for CodeBERT | Should | FR-RES-05, FR-RES-06 |
| Model view | Highlight issues by model | Should | FR-MOD-05 |
| Memory | Feedback, suppression, recurring weaknesses, insights, feedback export for retraining | Should | FR-MEM-01–05 |
| History | Re-scan diff (fixed / new / persisting) | Should | FR-HIST-05 |
| Dashboard | Repository risk heatmap | Should | FR-DASH-05 |
| Integrations | GitHub connect, webhook verification, PR diff analysis, PR comments | Should | FR-INT-01–04 |
| Export | JSON, SARIF, PDF | Should | FR-EXP-01–03 |
| Embeddings & search | Embedding generation, similar-code search over corpus and own code | Could | FR-ML-12, FR-SRCH-01–02 |
| Admin | Queue / DLQ view with retry, user disable & quotas, model metrics | Should | FR-ADM-02–04 |
| UX | Command palette, keyboard shortcuts | Should | FR-UX-01–02 |

### 3.3 R3: Stretch (Could)

| Capability | Notes | FR references |
|---|---|---|
| LLM "Explain & suggest fix" | Behind a feature flag; output labelled AI-generated | FR-OPT-01 |
| CLI (`codesentinel scan .`) | Uses the public gateway API with personal API tokens | (future) |
| VS Code extension | Shows findings inline in the IDE | (future) |
| Team workspaces + RBAC | Owner / reviewer / member roles | (future) |
| Scheduled scans + email digests | Nightly scans of connected repos | (future) |
| Custom YAML rule packs | User-authored rules | (future) |
| Extra languages (Java, TypeScript, Go) via ML | Requires language-specific training data | (future) |

---

## 3a. Phase 3 Addition: AI Assistance (proposed)

The AI assistance layer ([AI_SYSTEM_DESIGN](../ai/AI_SYSTEM_DESIGN.md)) adds FR-AI-01–12. Pending OQ-24, the proposal is:

| Release | AI capabilities | Trade-off |
|---|---|---|
| R2 | FR-AI-01 explanations; FR-AI-07–11 consent, labelling, feedback, budgets, deterministic fallback; FR-AI-12 admin AI view | Semantic search (FR-SRCH-01/02, FR-ML-12) moves from R2 to R3 |
| R3 | FR-AI-02 verified fixes; FR-AI-03 summaries; FR-AI-04 triage; FR-AI-05 chat; FR-AI-06 lessons | — |

Still out of scope: AI that changes detector verdicts, auto-applied fixes, write-capable agents (OOS-02).

---

## 4. Out of Scope (Won't, for this project)

| # | Excluded item | Reason |
|---|---|---|
| OOS-01 | **Executing** user code (dynamic analysis, fuzzing, sandboxes) | Security risk and cost; the product is static-only |
| OOS-02 | Automatically committing or pushing fixes to user repositories | Risky; users stay in control |
| OOS-03 | Billing, payments, paid plans | Not needed for a portfolio and demo product |
| OOS-04 | Login providers other than Google (email/password, GitHub login, SAML/enterprise SSO) | Google OAuth meets the requirement; fewer attack surfaces. GitHub is used only for repository access, not sign-in |
| OOS-05 | Native mobile apps | Responsive web is enough |
| OOS-06 | On-premise / self-hosted enterprise edition | Out of budget and time |
| OOS-07 | Compliance certification (SOC 2, ISO 27001) and formal security audits | Not achievable for an individual project |
| OOS-08 | Replacing full SAST suites (CodeQL, Snyk, SonarQube) | Positioned as a complement |
| OOS-09 | Real-time collaborative editing of code | Not core to analysis |
| OOS-10 | Binary / compiled artefact analysis | Source code only |
| OOS-11 | Licence and dependency (SCA) scanning | Different problem domain |
| OOS-12 | GitLab / Bitbucket integration | GitHub only in this project |
| OOS-13 | Guaranteeing detection of all vulnerabilities | ML is probabilistic; stated in UI and docs |
| OOS-14 | Multi-region deployment, HA databases | Free-tier, single-region deployment |

---

## 5. Scope Boundaries by Area

| Area | Inside the boundary | Outside the boundary |
|---|---|---|
| Input | Pasted code, uploaded source files / ZIP, public or user-authorized GitHub repos, PR diffs | Binaries, Docker images, live servers |
| Languages | v1 ML + rules: C, C++, Python, JavaScript (see OQ-03 for TypeScript/Java) | All other languages |
| Analysis type | Static: parsing, rules, metrics, ML scoring | Dynamic, symbolic execution, taint tracking across files |
| Granularity | Function → file → scan/repo aggregation | Cross-repository dependency graphs |
| Output | In-app views, PR comments, JSON / SARIF / PDF | Ticket creation in Jira and similar trackers |
| Users | Individuals | Organizations / teams (R3) |
| Data stored | Scan metadata, findings, feedback, preferences, embeddings; source code **only if the user opts in** | Secrets or tokens from scanned code |

---

## 6. Dependencies on External Systems

| System | Used for | Release |
|---|---|---|
| Google Identity (OAuth 2.0 / OIDC) | Sign-in | R1 |
| MongoDB Atlas | Long-term storage, vector search | R1 (vector search R2) |
| Hosted Redis (e.g. Upstash / Redis Cloud) | Cache, sessions, queue, pub/sub | R1 |
| Vercel (or equivalent) | Hosting the web app | R1 |
| Container host (Render / Railway / Fly.io) | Hosting gateway, workers and ML service | R1 |
| GitHub REST API + Webhooks / GitHub App | Repo scans, PR bot | R2 |
| Hugging Face Hub | Downloading `microsoft/codebert-base` for training | R1 (training) |
| Free GPU notebooks (Colab / Kaggle) | Fine-tuning CodeBERT | R1 (training) |

---

## 7. Change Control

1. Any new feature request is logged as an `OQ-nn` in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) with its impact.
2. The owner decides: **accept into current release**, **defer to a later release**, or **reject (move to Out of Scope)**.
3. Accepting a feature into the current release requires naming what moves out to keep the timeline (see [CONSTRAINTS](CONSTRAINTS.md) C-TIME-01).
4. This document's version is incremented and the change is recorded below.

### Change log

| Version | Date | Change | By |
|---|---|---|---|
| 1.0 | 2026-12-16 | Initial scope | Manav Sharma |
