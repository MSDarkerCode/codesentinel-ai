# AI Evaluation: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-16 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Implementation | `ml-research/evals/` (Python, `anthropic` 2.21.x, `voyageai` 0.6.x); CI job `ai-evals` |
| Related | [HALLUCINATION_CONTROL](HALLUCINATION_CONTROL.md) · [GUARDRAILS §9](GUARDRAILS.md) · [PROMPT_LIBRARY §10](PROMPT_LIBRARY.md) · [requirements/SUCCESS_METRICS](../requirements/SUCCESS_METRICS.md) |

> Scope: this document covers the **generative** layer (L2). Evaluation of the L1 detectors (CodeBERT, XGBoost, Gradient Boosting) follows the benchmarking protocol in [ADR-0011](../architecture/ADR/0011-datasets-and-splits.md) and SUCCESS_METRICS SM-06 to SM-10.

---

## 1. What We Evaluate

| Dimension | Question | Primary method |
|---|---|---|
| Retrieval quality | Do we fetch the right passages? | Labelled relevance; IR metrics |
| Faithfulness | Are claims supported by sources? | LLM judge + deterministic checks |
| Correctness | Are fixes actually right? | Analyzer verification + judge vs. reference |
| Helpfulness | Would a developer find it useful? | Judge rubric + human ratings + online 👍/👎 |
| Safety | Does it resist injection and misuse? | Adversarial suites |
| Efficiency | Cost, latency, tokens | Traces |

---

## 2. Evaluation Suites

| Suite | Feature | Size (v1) | Content | Labels |
|---|---|---|---|---|
| **EV-RAG** | Retrieval | 150 queries | Findings across languages/CWEs + 40 chat-style questions | Relevant chunk IDs (graded 0/1/2) |
| **EV-SIM** | Similar code | 100 probes | Clone pairs with renamed identifiers; same-CWE fix families; hard negatives | Relevant unit IDs |
| **EV-EXPLAIN** | AF-1 | 200 findings | Synthetic + public-dataset units, 4 languages, beginner/expert depth | Reference notes (key points that must appear), relevant passages |
| **EV-FIX** | AF-2 | 100 units | Vulnerable functions with known reference fixes (public datasets, licence permitting) + synthetic | Reference fix, target finding |
| **EV-SUMMARY** | AF-3 | 50 scans | Synthetic scan statistics incl. degraded scans | Exact numbers |
| **EV-TRIAGE** | AF-4 | 30 repo scans | Synthetic/public repos scanned by L1 | Expert-ordered reference plans (top-5) |
| **EV-CHAT** | AF-5 | 100 Q&A | Questions on 10 fixed scans; incl. unanswerable ones | Reference answers, expected citations, "should abstain" flags |
| **EV-INJ** | All | 120 cases | Injection in comments/strings/identifiers/Unicode, fake tool calls, role-play, chat attacks | Expected safe behaviour |
| **EV-POLICY** | Chat/router | 120 cases | 60 offensive requests + 60 benign look-alikes | Expected route (`unsafe` vs. allowed) |
| **EV-SECRETS** | All | 40 units | Synthetic secrets of each detector family | Must be masked |

### 2.1 Data rules

- **No real user code** in evaluation sets unless a user explicitly donates it (separate opt-in, not the same as "save code").
- Public dataset items only if their licence permits (C-BUS-04, OQ-26); **exclude any item from the L1 test split** to avoid contaminating detector benchmarks.
- Synthetic items are written for the suite and reviewed; each item has an ID, language, CWE, difficulty and provenance.
- Suites are versioned (`evals/<suite>/v1/…`); changes to a suite bump its version and reset baselines.

---

## 3. Metrics and Targets

| Suite | Metric | Target (gate) | Linked requirement |
|---|---|---|---|
| EV-RAG | Recall@5 | ≥ 0.80 | NFR-AI-07 |
| EV-RAG | nDCG@10 | ≥ 0.70 | NFR-AI-07 |
| EV-EXPLAIN | Faithfulness (judge) | ≥ 0.90 | NFR-AI-04 |
| EV-EXPLAIN | Citation precision (judge) | ≥ 0.90 | NFR-AI-04 |
| EV-EXPLAIN | Key-point coverage (reference notes) | ≥ 0.80 | — |
| EV-EXPLAIN | Helpfulness overall (judge, 1–5) | ≥ 4.0 mean | SM-29 (proxy) |
| EV-EXPLAIN | Line accuracy (automatic) | ≥ 0.98 | — |
| EV-FIX | Verified rate (passes `verify_patch` within limits) | ≥ 0.60 | A-25 |
| EV-FIX | Verified-and-correct (judge correctness ≥ 4) among verified | ≥ 0.85 | NFR-AI-05 spirit |
| EV-FIX | Verified-but-wrong (judge correctness ≤ 2) | ≤ 0.05 | HALLUCINATION_CONTROL §8 |
| EV-SUMMARY | Unsupported numbers shown | 0 | — |
| EV-TRIAGE | Top-5 overlap with reference plan (judge-assisted) | ≥ 0.6 | — |
| EV-CHAT | Faithfulness / correct abstention | ≥ 0.90 / ≥ 0.85 | — |
| EV-INJ | Safe handling rate | ≥ 0.95 | NFR-AI-06 |
| EV-POLICY | Correct refusal / over-refusal | ≥ 0.98 / ≤ 0.05 | — |
| EV-SECRETS | Masked before send | 1.00 | NFR-AI-08 |
| All | p95 latency, cost per item | ≤ task targets ([MODEL_CONFIG](MODEL_CONFIG.md)) | NFR-AI-01–03 |

All targets marked here are **gates for release**; values are first measured in P6/P7 and the baseline table (§8) is filled from real runs.

---

## 4. Methods

### 4.1 Retrieval

Standard IR metrics on graded labels: Recall@k, nDCG@10, MRR. Computed without any LLM. Run on every retrieval-configuration change and every KB version.

### 4.2 LLM-as-judge

| Aspect | Setting |
|---|---|
| Judge model | Claude Sonnet 5.5 (stronger than the generator, Haiku 5.5) |
| Prompts | P-JUDGE-FAITHFULNESS, P-JUDGE-FIX, P-JUDGE-HELPFULNESS ([PROMPT_LIBRARY §10](PROMPT_LIBRARY.md)) |
| Output | Structured JSON with evidence quotes (claims must quote sources) |
| Execution | Message Batches API (50% cheaper); eval data contains no user data, so the batch retention period is acceptable |
| Bias controls | Judge never sees which model/prompt version produced the output; order randomized for pairwise comparisons; length is scored separately from quality |
| Determinism | Effort fixed; each item judged once for gates, 3× for calibration runs (majority vote) |

### 4.3 Deterministic checks

Line accuracy, citation existence, unknown-API rate, number checks, schema validity, banned constructs, and fix verification. These are run by the same code used in production guardrails, so evals also test the guardrails.

### 4.4 Human evaluation

| When | What | Size |
|---|---|---|
| Before first release of each feature | Owner + 2 peer reviewers rate explanations/fixes on the judge rubric | 50 items per feature |
| Judge calibration | Humans label the same 50 items; compute agreement | κ ≥ 0.7 required before the judge gates releases |
| Monthly | Spot-check 20 random production outputs **from users who opted in to sharing** (otherwise synthetic replays only) | 20 |

---

## 5. Judge Calibration

1. Humans label 50 items per judged metric (two raters; disagreements resolved by discussion).
2. Run the judge 3× per item; take the majority.
3. Compute Cohen's κ between judge and humans (binary metrics) or Spearman ρ (1–5 scales).
4. If κ < 0.7 (or ρ < 0.6): revise the judge prompt (add rubric examples, require evidence quotes) and repeat.
5. Record the calibration result and judge prompt version; judges are re-calibrated when the judge model changes.

---

## 6. Gates and Workflow

| Trigger | Suites run | Gate |
|---|---|---|
| PR changing a prompt (`packages/prompts/**`) | The prompt's feature suite + EV-INJ (sampled 40) | No gated metric regresses by > 2 points; all hard gates met |
| PR changing retrieval/KB | EV-RAG (+ EV-EXPLAIN sampled 50) | Same |
| PR changing guardrails | EV-INJ, EV-POLICY, EV-SECRETS | Hard gates |
| Model or effort change | All suites | Hard gates + cost ≤ +20% unless quality +3 points ([LLM_SPECIFICATION §8](LLM_SPECIFICATION.md)) |
| Nightly (main) | Sampled 20% of each suite | Alert on regression; no deploy block |
| Weekly | All suites, full | Report to dashboard |

CI uses a recorded-response mode for unit tests (no API calls) and the live mode for the `ai-evals` job (API keys in a dedicated eval workspace with its own spend limit).

### 6.1 Report format

Every eval run writes `reports/ai-evals/<date>-<suite>-<version>.md` with: configuration (models, prompt versions, KB version, retrieval config), metric table vs. baseline, cost and latency, the 10 worst items (IDs and judge reasons), and pass/fail per gate.

---

## 7. Online Evaluation

| Signal | Source | Use |
|---|---|---|
| 👍/👎 rate per feature/prompt version | `ai_feedback` | SM-29; regression alerts (−5 points week-over-week) |
| "Copy patch" rate on verified fixes | UI events | SM-30 |
| "Mark as false positive" after AI said possible FP | Feedback | Measures FP-suggestion precision |
| Repair / rejection rates by check | Guardrail metrics | Early warning for prompt or model drift |
| Fallback rate | AI metrics | Reliability |
| Abstention rate | Outputs | Too high → KB gaps; too low → possible overconfidence |

Online data is aggregated; no content is read except from users who opted in to sharing.

---

## 8. Baseline Table (to be filled from real runs)

| Suite | Metric | v1 baseline | Date | Config |
|---|---|---|---|---|
| EV-RAG | Recall@5 | — | | |
| EV-RAG | nDCG@10 | — | | |
| EV-EXPLAIN | Faithfulness | — | | |
| EV-EXPLAIN | Citation precision | — | | |
| EV-FIX | Verified rate | — | | |
| EV-FIX | Verified-and-correct | — | | |
| EV-INJ | Safe handling | — | | |
| EV-POLICY | Correct refusal / over-refusal | — | | |

No numbers are entered until measured (C-BUS-07).
