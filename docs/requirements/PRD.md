# Product Requirements Document (PRD): CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | REQ-13 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma (product owner) |
| Date | 2026-12-16 |
| Status | Draft for owner review |
| Related | [PROJECT_BRIEF](PROJECT_BRIEF.md) · [SCOPE](SCOPE.md) · [USER_PERSONAS](USER_PERSONAS.md) · [USER_STORIES](USER_STORIES.md) · [FUNCTIONAL_REQUIREMENTS](FUNCTIONAL_REQUIREMENTS.md) · [ACCEPTANCE_CRITERIA](ACCEPTANCE_CRITERIA.md) · [SUCCESS_METRICS](SUCCESS_METRICS.md) |

> **How this PRD relates to the other requirement documents.** The PRD is the product view: *what we are building, for whom, and which features ship in which release*. It defines the **feature catalogue (F-01 – F-20)** that ties requirements, stories, acceptance criteria and tasks together. Exact behaviour lives in [FUNCTIONAL_REQUIREMENTS](FUNCTIONAL_REQUIREMENTS.md) (FR-*) and quality targets in [NON_FUNCTIONAL_REQUIREMENTS](NON_FUNCTIONAL_REQUIREMENTS.md) (NFR-*). When they disagree, the FR/NFR documents win and this PRD is corrected.

---

## 1. Product Summary

**CodeSentinel AI** is a web platform that finds risky code. A user pastes code, uploads files or connects a GitHub repository. The platform splits the code into functions, runs static rules, scores every function with **three ML models** (CodeBERT, XGBoost, Gradient Boosting), combines them into one calibrated verdict and a **0–100 risk score**, explains why each finding was raised, and stores the scan in the user's history so recurring weaknesses become visible.

| | |
|---|---|
| **Product type** | Free web application (portfolio-grade, beta with ~20 users) |
| **Platform** | Desktop-first responsive web; three services (Next.js · Node.js/Express · Python/FastAPI) |
| **Sign-in** | Google OAuth 2.0 (guest demo without sign-in) |
| **Data stores** | Redis (short-term memory, cache, queues) · MongoDB Atlas (long-term memory) |
| **Release window** | R1 2027-01-31 · R2 2027-02-21 · Beta 2027-02-28 · R3 2027-03-14 ([SPRINT_PLAN](../delivery/SPRINT_PLAN.md)) |

---

## 2. Problem and Opportunity

| Problem (from [PROJECT_BRIEF §3](PROJECT_BRIEF.md)) | Product response |
|---|---|
| PR-1 Linters see surface patterns only | Rules **plus** learned models that read the whole function |
| PR-2 ML detectors give bare probabilities | Per-finding explanations: rule docs, SHAP for tree models, token heatmaps for CodeBERT, optional grounded AI explanations |
| PR-3 One-off reports, no memory | Persistent history, trends and recurring-weakness insights per user |
| PR-4 Noise and alert fatigue | False-positive feedback and suppression that the platform remembers; precision/recall policy switch |
| PR-5 Detectors disagree silently | Model-outputs view showing each model, their agreement and how the ensemble decided |

---

## 3. Goals and Non-Goals

### 3.1 Product goals

| ID | Goal | Measured by |
|---|---|---|
| G-1 | Analyze a snippet and show explained results in ≤ 3 s (p95) | NFR-PERF-01, SM-12 |
| G-2 | Make model behaviour transparent: three models, ensemble, agreement | FR-MOD-01–04, SM-06, SM-07 |
| G-3 | Turn one-off scans into a learning loop (history, trends, weaknesses) | FR-HIST, FR-MEM, SM-24 |
| G-4 | Keep noise low and controllable (feedback, suppression, policies) | FR-MEM-01–02, FR-ML-08 |
| G-5 | Be safe with user code: never executed, not stored by default | NFR-SEC-06, ADR-0014 |
| G-6 | Demonstrate a production-style 3-service architecture end to end | OBJ-1, SM-01 – SM-05 |

### 3.2 Non-goals (this project)

- Replacing professional SAST/DAST products or certifying code as secure.
- Executing, compiling or fuzzing user code.
- Team workspaces, billing, or enterprise SSO (see [SCOPE §4](SCOPE.md)).
- AI that changes detector verdicts or applies fixes automatically (OOS-02).

---

## 4. Target Users

Full profiles: [USER_PERSONAS](USER_PERSONAS.md).

| Persona | Who | Top need | Primary features |
|---|---|---|---|
| **P1 Riya** | CS student | Learn from mistakes before submission | F-02, F-04, F-06, F-13, F-14 |
| **P2 Arjun** | Professional developer | Fast, low-noise checks; quiet false positives | F-02, F-05, F-12, F-14, F-16 |
| **P3 Meera** | Tech lead / reviewer | Repo and PR overview, risk hot spots | F-07, F-12, F-15, F-16 |
| **P4 Kabir** | Evaluator (recruiter, examiner) | See it work in 2 minutes, judge model quality | F-09, F-05, F-10 (metrics) |
| **P5 Admin** | Platform operator (the owner) | Health, queues, quotas, model metrics | F-10 |

---

## 5. Feature Catalogue

Priority uses MoSCoW. Release dates are in §8. Each feature's acceptance conditions are in [ACCEPTANCE_CRITERIA](ACCEPTANCE_CRITERIA.md) under the same F-ID.

| ID | Feature | Priority | Release | Requirements | Stories |
|---|---|---|---|---|---|
| **F-01** | Google sign-in, sessions, account deletion | M (deletion S) | R1 (deletion R2) | FR-AUTH-01 – FR-AUTH-07 | US-001 – US-003 |
| **F-02** | Snippet analysis (editor, auto-detect, limits, cache, degraded mode) | M | R1 | FR-ANL-01 – FR-ANL-05, FR-ANL-11, FR-ANL-12 | US-004 – US-006, US-011, US-012 |
| **F-03** | Detection pipeline: segmentation, rules, features, 3 models, calibration, ensemble, policies, risk, versioning | M | R1 | FR-ML-01 – FR-ML-11 | US-004, US-019 – US-021 |
| **F-04** | Results view: issue list, inline markers, grouping, issue detail, raw JSON | M | R1 | FR-RES-01 – FR-RES-04, FR-RES-07 | US-013 – US-015, US-018 |
| **F-05** | Model-outputs view: per-model scores, agreement, ensemble breakdown, latency; highlight by model | M (highlight S) | R1 (highlight R2) | FR-MOD-01 – FR-MOD-05 | US-019 – US-022 |
| **F-06** | History: saved scans, filters, trends, delete, re-scan diff | M (diff S) | R1 (diff R2) | FR-HIST-01 – FR-HIST-06 | US-023, US-024, US-027, US-028 |
| **F-07** | Unified dashboard: three linked views, cross-filtering, KPIs; repo heatmap | M (heatmap S) | R1 (heatmap R2) | FR-DASH-01 – FR-DASH-05 | US-029, US-030 |
| **F-08** | Preferences: default policy, minimum severity, theme | M | R1 | FR-PREF-01 – FR-PREF-03 | US-036 |
| **F-09** | Guest mode with example snippets | M | R1 | FR-GST-01 – FR-GST-03 | US-041, US-042 |
| **F-10** | Administration: health/usage (R1); DLQ, user disable, quotas, model metrics (R2) | M / S | R1 / R2 | FR-ADM-01 – FR-ADM-04 | US-038 – US-040 |
| **F-11** | Platform API: health, error envelope, request IDs, rate limits, quotas, idempotency, versioning, OpenAPI | M | R1 | FR-SYS-01 – FR-SYS-07 | US-044 |
| **F-12** | Bulk and async scans: upload/ZIP, repo scan, live progress (SSE), cancel | S | R2 | FR-ANL-06 – FR-ANL-10, FR-ANL-13 | US-007 – US-010 |
| **F-13** | ML explainability: SHAP for tree models, CodeBERT token heatmap | S | R2 | FR-RES-05, FR-RES-06 | US-016, US-017 |
| **F-14** | Feedback and memory: false positives, suppression, recurring weaknesses, insights, feedback export | S | R2 | FR-MEM-01 – FR-MEM-05 | US-025, US-026, US-045 |
| **F-15** | GitHub integration: connect, verified webhooks, PR diff analysis, PR comments | S | R2 | FR-INT-01 – FR-INT-04 | US-031 |
| **F-16** | Exports: JSON, SARIF, PDF | S | R2 | FR-EXP-01 – FR-EXP-03 | US-032 – US-034 |
| **F-17** | Power UX: command palette, keyboard shortcuts | S | R2 | FR-UX-01, FR-UX-02 | US-018, US-037 |
| **F-18** | AI explanations with safeguards: consent, labelling, feedback, budgets, deterministic fallback, admin AI view | S (proposed) | R2 (OQ-24) | FR-AI-01, FR-AI-07 – FR-AI-12 | US-043 |
| **F-19** | AI assistance+: verified fixes, scan summaries, triage, chat, lessons | C | R3 | FR-AI-02 – FR-AI-06 | US-043 |
| **F-20** | Similar-code search (embeddings over corpus and own code) | C | R3 (proposed, was R2) | FR-ML-12, FR-SRCH-01, FR-SRCH-02 | US-035 |

### 5.1 Feature highlights

**F-02 + F-03: the core loop.** Paste code in a Monaco editor → language detected (C, C++, Python, JavaScript) → functions found by tree-sitter → rules and three models score each function → calibrated ensemble + risk score → results in ≤ 3 s. If the ML service is down, the user still gets rule findings, clearly marked *degraded*.

**F-05: model transparency.** For every function the user sees each model's calibrated probability, whether the models agree, the ensemble weights and thresholds, and inference latency. Switching between **Balanced / Precision / Recall** policies re-labels findings instantly without re-running inference.

**F-06 + F-07 + F-14: memory.** Every signed-in scan is saved (metadata and issues; code only if the user opts in). The dashboard links the three views; clicking a weakness filters history and results. Marking a finding as a false positive suppresses it in future scans of the same code (fingerprints survive renames and moves, ADR-0015).

**F-12 + F-15: scale out.** ZIP uploads and GitHub repositories are processed by a background worker with live progress over SSE; pull requests get a summary comment and inline annotations.

**F-18: grounded AI help (proposed for R2).** Optional explanations written by an LLM from the detector's evidence and a curated knowledge base, with citations, consent before any code leaves the platform, a monthly budget cap and a deterministic fallback. AI never changes a verdict.

---

## 6. Key User Journeys

| # | Journey | Persona | Features | Target experience |
|---|---|---|---|---|
| J-1 | Try without an account: open landing → load example → Analyze → see three models agree/disagree | P4 | F-09, F-02, F-03, F-05 | Value in < 2 minutes, no sign-in |
| J-2 | First real scan: sign in with Google → paste own function → read issue detail → fix → re-analyze | P1 | F-01, F-02, F-04 | Result ≤ 3 s; repeat analysis cached ≤ 150 ms |
| J-3 | Reduce noise: mark false positive → switch to Precision policy → set as default | P2 | F-14, F-03, F-08 | Suppressed finding never returns for the same code |
| J-4 | Learn over time: open dashboard → see risk trend and top weaknesses → drill into scans | P1 | F-06, F-07, F-14 | Three linked views, filters in URL |
| J-5 | Review a repository: connect GitHub → scan repo → watch progress → open heatmap → export SARIF | P3 | F-15, F-12, F-07, F-16 | ≥ 100 files/min; progress never stalls silently |
| J-6 | Review a PR automatically: open PR → bot comments with new findings only | P3 | F-15 | Comment within minutes of push |
| J-7 | Operate: check health, retry failed jobs, inspect model metrics | P5 | F-10 | Everything visible from one admin page |

Use-case detail: [USE_CASES](USE_CASES.md).

---

## 7. Product-Level Requirements Summary

### 7.1 Experience principles

| ID | Principle |
|---|---|
| XP-1 | **Explain everything**: no finding without a reason the user can read |
| XP-2 | **Honest about uncertainty**: probabilities are calibrated; ML limits per language are stated (NFR-ML-08) |
| XP-3 | **Fast by default**: cache, warm models, optimistic UI |
| XP-4 | **User code is the user's**: not executed, not stored unless opted in, not sent to an AI provider without consent |
| XP-5 | **Accessible**: WCAG 2.1 AA, keyboard-first, never colour alone (NFR-A11Y) |

### 7.2 Quality targets (headline)

| Area | Target | Source |
|---|---|---|
| Snippet latency | p95 ≤ 3 s uncached; ≤ 150 ms cached | NFR-PERF-01, NFR-PERF-02 |
| Repo throughput | ≥ 100 files/min per worker | NFR-PERF-06 |
| Uptime of public demo | ≥ 99% monthly | SM-14 |
| Model quality | Ensemble F1 ≥ best single model; ECE ≤ 0.10; INT8 loss ≤ 2 F1 points | NFR-ML-02 – NFR-ML-04 |
| Accessibility | Lighthouse a11y ≥ 90; no critical axe issues | NFR-A11Y-05 |
| AI spend | ≤ USD 8/month with hard cap | NFR-AI-03 |

### 7.3 Constraints that shape the product

Free tiers and a small budget (C-BUD-01), one developer directing AI agents (A-21), public datasets that are mostly C/C++ (C-TEC-08), CPU-only inference (A-09). Full list: [CONSTRAINTS](CONSTRAINTS.md).

---

## 8. Release Plan

| Release | Date | Contents | Exit gate |
|---|---|---|---|
| **R1 MVP** | 2027-01-31 (S6) | F-01 (no deletion), F-02 – F-11 (R1 parts) | [ACCEPTANCE_CRITERIA §4.1](ACCEPTANCE_CRITERIA.md) + T-HUM-010 go/no-go |
| **R2 Advanced** | 2027-02-21 (S9) | F-01 deletion, F-05/F-06/F-07/F-10 R2 parts, F-12 – F-17, F-18 (if OQ-24 accepted) | ACCEPTANCE_CRITERIA §4.2 |
| **Beta** | 2027-02-28 (S10) | R2 with ~20 invited users; privacy notice; production OAuth consent screen | ACCEPTANCE_CRITERIA §4.3 |
| **R3 Stretch** | 2027-03-14 (S12) | F-19, F-20 and beta fixes | ACCEPTANCE_CRITERIA §4.4 |

Detailed sequencing: [IMPLEMENTATION_PLAN](../delivery/IMPLEMENTATION_PLAN.md).

---

## 9. Success Metrics

The product is successful when these hold at the stated time ([SUCCESS_METRICS](SUCCESS_METRICS.md) has the full list):

| Metric | Target | When |
|---|---|---|
| Benchmark table complete for 3 models + ensemble (SM-06) | Complete, from real runs | Week 4 (M1) |
| Ensemble F1 ≥ best single model (SM-07) | Yes | Week 4 |
| Snippet p95 latency (SM-12) | ≤ 3 s | R1 |
| All Must FRs implemented and verified (SM-03) | 100% | R1 |
| Explanation helpfulness (SM-21) | Mean ≥ 4.0 / 5 | Beta |
| Perceived false-positive share (SM-22) | ≤ 35%, trending down | Beta |
| Time to first result (SM-20) | ≤ 60 s for 4 of 5 testers | Beta |
| Open high/critical security findings (SM-16) | 0 | Every release |

---

## 10. Dependencies

| Dependency | Needed for | Risk if missing |
|---|---|---|
| Google OAuth client (T-HUM-005) | F-01 | No sign-in; guest only |
| MongoDB Atlas + managed Redis (T-HUM-001) | All persistence | Blocks M0 |
| Container host (OQ-09, T-HUM-003) | Deploys | Blocks staging |
| Free GPU notebooks (A-06) | CodeBERT fine-tuning (F-03) | Smaller model or partial fine-tune |
| Dataset and rule licences (A-12, T-HUM-004) | F-03 | Own rules only; Devign-only training |
| GitHub App (R2) | F-15 | ZIP upload only |
| Anthropic + Voyage APIs (T-HUM-013) | F-18 – F-20 | Deterministic explanations only |

---

## 11. Top Risks

| Risk | Impact | Mitigation |
|---|---|---|
| CodeBERT fine-tuning exceeds free GPU limits | M1 slips | Resumable checkpoints, subset training, early decision at S3 (A-06) |
| Ensemble not better than best single model | Weakens G-2 claim | Report honestly; stacker trial; tree models as fast explainable pre-filter (A-08) |
| Free-tier limits (Redis memory/commands, Atlas storage) | Outages in beta | TTL discipline, cache-write shedding ([REDIS_DESIGN](../architecture/REDIS_DESIGN.md)), paid tier within budget |
| Python/JS model findings are weak (C/C++ training data) | Trust | Labelled as experimental; rules first ([ML_MODEL_SPECIFICATION §9](../ml/ML_MODEL_SPECIFICATION.md)) |
| Owner review time is the bottleneck | Sprints slip | ≤ 20 h/week plan, delegated S-size reviews ([SPRINT_PLAN](../delivery/SPRINT_PLAN.md)) |

---

## 12. Open Product Questions

Tracked in [OPEN_QUESTIONS](OPEN_QUESTIONS.md). Product-shaping ones: **OQ-24** (AI scope in R2), **OQ-01** (budget), **OQ-09** (hosting), **OQ-17** (privacy notice), **OQ-29** (how Python/JS model findings are presented).

---

## 13. Change Log

| Date | Change |
|---|---|
| 2026-12-16 | First version: feature catalogue F-01 – F-20, journeys, release plan |
