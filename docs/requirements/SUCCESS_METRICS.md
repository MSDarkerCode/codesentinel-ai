# Success Metrics: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DOC-10 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [PROJECT_BRIEF](PROJECT_BRIEF.md) (objectives) · [NON_FUNCTIONAL_REQUIREMENTS](NON_FUNCTIONAL_REQUIREMENTS.md) · [ASSUMPTIONS](ASSUMPTIONS.md) |

---

## 1. How Success Is Judged

The project succeeds when it meets its **objectives** (OBJ-1 to OBJ-9), measured through the metrics below. Metrics fall into five groups:

| Group | Question it answers |
|---|---|
| **A. Delivery** | Did we build what we said, on time? |
| **B. Model quality** | Are the ML results good and honestly measured? |
| **C. System quality** | Is it fast, reliable, secure and accessible? |
| **D. User value** | Do real users find it useful? (beta with 10–20 users) |
| **E. Portfolio impact** | Does it demonstrate engineering depth convincingly? |

**Rules**
- Targets are set **before** measuring; they are not changed to fit results.
- ML numbers are reported **as measured**, including when they miss target.
- Every metric names its data source and when it is checked.

---

## 2. A. Delivery Metrics

| ID | Metric | Target | Source | Checked | Objective |
|---|---|---|---|---|---|
| SM-01 | R1 (MVP) deployed and demo-able | By end of **Week 6** | Deployment log | Week 6 | OBJ-1 |
| SM-02 | R2 (Advanced) deployed | By end of **Week 9** | Deployment log | Week 9 | OBJ-1 |
| SM-03 | Must-have FRs implemented and verified | **100%** | FR traceability table | Each release | OBJ-1 |
| SM-04 | Should-have FRs implemented and verified | **≥ 80%** | FR traceability table | Week 10 | OBJ-1 |
| SM-05 | One-command local startup works on a fresh clone | Pass | NFR-PORT-01 test | Each release | OBJ-1 |

---

## 3. B. Model Quality Metrics

| ID | Metric | Target | Source | Checked | Objective |
|---|---|---|---|---|---|
| SM-06 | Benchmark completed: Acc, Precision, Recall, F1, ROC-AUC, PR-AUC, p95 latency and size for all 3 models + ensemble on one held-out test split | Complete table | Benchmark report + MLflow | Week 4 | OBJ-2 |
| SM-07 | Ensemble F1 vs best single model | Ensemble F1 **≥** best single-model F1 | Benchmark report | Week 4 | OBJ-3 |
| SM-08 | CodeBERT result vs published baseline | Within **3 points** of the published CodeXGLUE defect-detection CodeBERT baseline on the same split (A-07) | Benchmark report vs leaderboard | Week 4 | OBJ-2 |
| SM-09 | Ensemble calibration (ECE) | **≤ 0.10** | Reliability diagram | Week 4 | OBJ-3 |
| SM-10 | INT8 quantization loss | CodeBERT F1 drop **≤ 2 points** vs FP32 | Benchmark report | Week 5 | OBJ-7 |
| SM-11 | Explainability coverage | **100%** of findings show source + reason; **100%** of model-scored units can show attributions (R2) | E2E test + manual audit of 50 findings | Week 8 | OBJ-6 |

---

## 4. C. System Quality Metrics

| ID | Metric | Target | Source | Checked | Objective |
|---|---|---|---|---|---|
| SM-12 | Snippet analysis latency (uncached, warm) | p95 **≤ 3 s** | k6 + server metrics | Weeks 5, 10 | OBJ-7 |
| SM-13 | Cache hit rate on snippet analyses during beta | **≥ 25%** (A-20) | `cache_hits_total` / total | Beta | OBJ-7 |
| SM-14 | Uptime of public demo | **≥ 99%** monthly (excluding announced maintenance) | Uptime monitor | Monthly | OBJ-1 |
| SM-15 | Automated test coverage | Gateway & ML **≥ 80%**, Web **≥ 70%** lines | CI coverage | Each release | OBJ-1 |
| SM-16 | Security findings at release | **0** high/critical (dependency scan, image scan, ZAP baseline) | CI reports | Week 10 | OBJ-8 |
| SM-17 | Lighthouse scores (landing, dashboard, analyze) | Performance **≥ 85**, Accessibility **≥ 90** | Lighthouse CI | Week 10 | OBJ-4, OBJ-7 |

---

## 5. D. User Value Metrics (Beta)

Beta: **10–20 users** recruited from peers, college clubs and developer communities (A-05), over at least 2 weeks.

| ID | Metric | Definition | Target | Source |
|---|---|---|---|---|
| SM-18 | Activation | % of new signed-in users who complete ≥ 1 scan in their first session | **≥ 70%** | Event log |
| SM-19 | Return rate | % of activated users who run another scan within 14 days | **≥ 30%** | Event log |
| SM-20 | Time to first result | Time from landing to first result (guest or signed-in) | **≤ 60 s** for 4 of 5 usability testers | Usability sessions |
| SM-21 | Explanation helpfulness | Survey: "The explanation helped me understand the problem" (1–5) | Mean **≥ 4.0** | In-app survey |
| SM-22 | Perceived false-positive share | False-positive verdicts ÷ all feedback verdicts | **≤ 35%**, trending down | Feedback collection |
| SM-23 | Usability (SUS) | System Usability Scale from beta survey | **≥ 70** | Survey |
| SM-24 | Feedback engagement | % of viewed findings that receive any verdict | **≥ 10%** (A-20) | Event log |

---

## 6. E. Portfolio Impact Metrics

| ID | Metric | Target | Source |
|---|---|---|---|
| SM-25 | Resume bullets backed by evidence | **4/4** bullets link to code, docs or measured numbers; every number comes from a real run (C-BUS-07) | Traceability table |
| SM-26 | Demo assets | Public demo URL, 3–5 min demo video, README with architecture diagram | Repo |
| SM-27 | Interview readiness | Owner can explain every architecture and ML decision in a mock interview (≥ 2 mocks, all talking-point topics covered) | Mock interview notes |
| SM-28 | Evaluator time-to-understanding | A reviewer unfamiliar with the project can describe what it does and run a demo in **≤ 5 min** | 3 informal tests |

---

## 6a. F. AI Assistance Metrics (Phase 3)

| ID | Metric | Target | Source |
|---|---|---|---|
| SM-29 | AI explanations rated helpful | ≥ 75% of rated explanations | `ai_feedback` |
| SM-30 | Verified fixes copied or applied by users | ≥ 30% of displayed fixes | `ai_interactions` events |
| SM-31 | Months within AI budget | 100% (NFR-AI-03) | Cost dashboard |

---

## 7. Objective → Metric Map

| Objective | Metrics |
|---|---|
| OBJ-1 3-service platform | SM-01 – SM-05, SM-14, SM-15 |
| OBJ-2 Train & benchmark 3 models | SM-06, SM-08 |
| OBJ-3 Ensemble ≥ best single | SM-07, SM-09 |
| OBJ-4 Unified dashboard | SM-03, SM-17, SM-23 |
| OBJ-5 Persistent memory | SM-03, SM-19 |
| OBJ-6 Explainability | SM-11, SM-21 |
| OBJ-7 Fast, real-time UX | SM-10, SM-12, SM-13, SM-17, SM-20 |
| OBJ-8 Security | SM-16 |
| OBJ-9 Portfolio evidence | SM-25 – SM-28 |

---

## 8. Instrumentation Plan

Events are recorded in a MongoDB `events` collection (or a privacy-friendly analytics tool, OQ-21). No source code and no raw emails are logged.

| Event | Properties | Used by |
|---|---|---|
| `landing_viewed` | anonymous id, referrer | SM-20 |
| `user_signed_in` | user id (hashed), first_time | SM-18 |
| `scan_started` | source, language, guest | SM-18, SM-19 |
| `scan_completed` | duration_ms, cached, degraded, units | SM-12, SM-13 |
| `issue_viewed` | issue id, source | SM-24 |
| `explanation_viewed` | type (basic / shap / ig) | SM-11, SM-21 |
| `feedback_given` | verdict | SM-22, SM-24 |
| `export_downloaded` | format | Usage insight |
| `survey_submitted` | question id, score | SM-21, SM-23 |

---

## 9. Review Cadence

| When | Review |
|---|---|
| End of each phase | Delivery metrics (A) |
| Week 4–5 | Model metrics (B) frozen into the benchmark report |
| Week 10 | System quality (C) release gate |
| End of beta | User value (D) summary and decisions |
| Before placement interviews | Portfolio metrics (E) |

### Results log

| Date | Metric | Result | Met? | Notes |
|---|---|---|---|---|
| | | | | |
