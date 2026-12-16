# Model Comparison: CodeBERT vs XGBoost vs Gradient Boosting vs Ensemble

| Field | Value |
|---|---|
| Document ID | ML-15 |
| Version | 1.0 (Draft): **framework and empty result tables** |
| Owner | DA-ML · Manav Sharma (conclusions) |
| Date | 2026-12-16 |
| Related | [MODEL_EVALUATION](MODEL_EVALUATION.md) (methodology, statistics, gates) · [MODEL_TRAINING](MODEL_TRAINING.md) · [CODEBERT_SPECIFICATION](CODEBERT_SPECIFICATION.md) · [XGBOOST_SPECIFICATION](XGBOOST_SPECIFICATION.md) · [GRADIENT_BOOSTING_SPECIFICATION](GRADIENT_BOOSTING_SPECIFICATION.md) · SM-06 – SM-10 |

> **No results yet.** Every result cell below stays empty until filled by `eval/benchmark.py` from a logged run (C-BUS-07, EP-3). Published numbers from other papers are shown only in §3 and are labelled as such.

---

## 1. What Is Compared and Why

| Candidate | Type | Input | Why it is in the comparison |
|---|---|---|---|
| Majority class | Trivial baseline | — | Floor for every metric |
| Logistic regression | Linear baseline | FEATURE_SPEC v1 | Shows what the trees add over a linear model |
| **Gradient Boosting** (sklearn) | Classical GBM | FEATURE_SPEC v1 | Classical tree baseline |
| **XGBoost** | Modern GBM | FEATURE_SPEC v1 | Fast, explainable, strong on tabular data |
| **CodeBERT** FP32 | Transformer | Tokens | Strongest learned model; published baseline exists |
| **CodeBERT** INT8 (deployed) | Transformer, quantized | Tokens | What users actually get |
| **Ensemble** (calibrated weighted average) | Combination | All three | Headline model (SM-07) |
| Stacker (logistic regression) | Combination | Three calibrated probabilities | Adopted only if +1 F1 on validation (ADR-0010) |

Primary test set: **Devign official test split (2,732 functions)**. Setups S-A (Devign-only) and S-B (Devign + Big-Vul) ([DATASET_SPECIFICATION §5.5](DATASET_SPECIFICATION.md)).

---

## 2. Comparison Dimensions

| Dimension | Metric(s) | Source | Weight in the final decision (§6) |
|---|---|---|---|
| Detection quality | F1 (primary), precision, recall, accuracy, MCC | Test split | 40% |
| Ranking quality | ROC-AUC, PR-AUC | Test split | 15% |
| Calibration | ECE (15 bins), Brier | Test split | 10% |
| Speed | p95 ms per unit/window on the target host | E-15 benchmark | 15% |
| Explainability | Available method and its cost (SHAP exact / IG seconds) | Spec + benchmark | 10% |
| Cost to run | RAM per worker, model size | Benchmark | 5% |
| Robustness | Leave-one-project-out drop; DS-3 golden results; Python/JS sanity behaviour | E-12, E-13, E-14 | 5% |

---

## 3. Published Reference Points (not our results)

CodeXGLUE reports **accuracy** on the same Devign test split. Selected published results ([Addressing Leakage in Self-Supervised Contextualized Code Retrieval, Table 2](https://arxiv.org/pdf/2204.11594), which reproduces the CodeXGLUE leaderboard values):

| Model (published) | Devign accuracy (%) |
|---|---|
| RoBERTa (code) | 61.05 |
| CodeBERT | 62.08 |
| GraphCodeBERT | 63.21 |
| CodeT5 | 65.78 |
| CoTexT | 66.62 |

Our target for CodeBERT FP32 on S-A is accuracy ≥ 59.08% (within 3 points of 62.08, SM-08). These figures are for context only; differences in preprocessing (we remove comments, [DATA_PREPROCESSING §7](DATA_PREPROCESSING.md)) can move results by a point or more, which is why ablation E-11 exists.

---

## 4. Result Tables (filled by `eval/benchmark.py`)

### 4.1 Headline: Devign test split, best setup per model

| Model | Setup | Acc | P | R | F1 [95% CI] | MCC | ROC-AUC | PR-AUC | ECE | Brier | p95 ms | RAM MB | Size MB | Run |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Majority class | S-A | | | | | | — | — | — | — | — | — | — | |
| Logistic regression | | | | | | | | | | | | | | |
| Gradient Boosting | | | | | | | | | | | | | | |
| XGBoost | | | | | | | | | | | | | | |
| CodeBERT FP32 | | | | | | | | | | | | | | |
| CodeBERT INT8 | | | | | | | | | | | | | | |
| **Ensemble** | | | | | | | | | | | | | | |
| Stacker (if trialled) | | | | | | | | | | | | | | |

### 4.2 Setup effect (S-A vs S-B), validation F1

| Model | S-A | S-B | Δ | Chosen |
|---|---|---|---|---|
| Gradient Boosting | | | | |
| XGBoost | | | | |
| CodeBERT | | | | |

### 4.3 Ensemble vs best single model (SM-07)

| Comparison | ΔF1 [95% CI] | McNemar p | Pass? |
|---|---|---|---|
| Ensemble vs best single | | | |

### 4.4 Policies (ensemble, test split)

| Policy | Threshold | Precision | Recall | F1 | % units flagged | Target met |
|---|---|---|---|---|---|---|
| Balanced | | | | | | — |
| Precision (≥ 0.80) | | | | | | |
| Recall (≥ 0.80) | | | | | | |

### 4.5 Agreement and error correlation (validation)

| Pair | Error correlation | Disagreement rate | Q-statistic |
|---|---|---|---|
| CodeBERT – XGBoost | | | |
| CodeBERT – GB | | | |
| XGBoost – GB | | | |

| Models agreeing (0–3) | Share of units | Precision of ensemble positives in this group |
|---|---|---|
| 0 | | |
| 1 | | |
| 2 | | |
| 3 | | |

### 4.6 Slices (F1)

| Slice | GB | XGBoost | CodeBERT | Ensemble |
|---|---|---|---|---|
| QEMU | | | | |
| FFmpeg | | | | |
| ≤ 128 tokens | | | | |
| 129–512 tokens | | | | |
| > 512 tokens | | | | |
| Rule hit present | | | | |
| Rule hit absent | | | | |

### 4.7 Robustness

| Check | GB | XGBoost | CodeBERT | Ensemble |
|---|---|---|---|---|
| Leave-one-project-out F1 (QEMU→FFmpeg) | | | | |
| Leave-one-project-out F1 (FFmpeg→QEMU) | | | | |
| DS-3 known-bad flagged (Recall policy) | | | | |
| DS-3 known-good flagged (Balanced) | | | | |
| DS-4 Python sanity F1 | | | | |
| DS-4 JavaScript sanity F1 | | | | |

### 4.8 Ablations

| Ablation | Model | Baseline F1 | Variant F1 | Δ |
|---|---|---|---|---|
| E-09 no rule-signal features | XGBoost | | | |
| E-10 window aggregation: max / mean / first | CodeBERT | | | |
| E-11 comments kept vs removed | CodeBERT | | | |

---

## 5. Known Design-Level Trade-offs (before results)

These follow from how the models work, not from our measurements:

| Property | Gradient Boosting | XGBoost | CodeBERT |
|---|---|---|---|
| Reads | 49 engineered features | 49 engineered features | Raw tokens (up to 8 × 512 per unit) |
| Expected speed | Milliseconds per request | Milliseconds per request | Dominant cost (≤ 250 ms per window target) |
| Explanation | Exact tree SHAP | Exact tree SHAP (`pred_contribs`) | Integrated Gradients, seconds, separate process |
| Training cost | CPU, minutes | CPU, minutes | GPU, hours |
| Language transfer | Features defined for all 4 languages, but trained on C/C++ | Same | Pretrained on Python/JS among others, fine-tuned on C |
| Failure mode | Misses patterns not captured by features | Same | Long functions, label noise sensitivity |

---

## 6. Decision Procedure

After the tables are filled:

1. **Gates first** ([MODEL_EVALUATION §9](MODEL_EVALUATION.md)): a model or ensemble that fails a hard gate (latency, INT8 loss, calibration) is not deployable as-is.
2. **Score** each deployable candidate per dimension (§2) on a 0–1 scale (best = 1, worst = 0, linear in between) and compute the weighted sum.
3. **Default outcome:** the calibrated ensemble is deployed with the validation-chosen weights. If the ensemble does not beat the best single model (§4.3), the report says so and the owner chooses (A-08): keep the ensemble for transparency, or deploy the best single model with the others shown as supporting views.
4. Record the decision with the filled §4 tables in [DECISIONS](../delivery/DECISIONS.md) and the model-set index ([MODEL_REGISTRY §6](MODEL_REGISTRY.md)).

| Candidate | Quality (40) | Ranking (15) | Calibration (10) | Speed (15) | Explain (10) | Cost (5) | Robust (5) | Total |
|---|---|---|---|---|---|---|---|---|
| Gradient Boosting | | | | | | | | |
| XGBoost | | | | | | | | |
| CodeBERT INT8 | | | | | | | | |
| Ensemble | | | | | | | | |

---

## 7. How the Comparison Is Shown in the Product

| Where | What |
|---|---|
| `/v1/models` → Gateway → Model-outputs view | Headline test F1 per model and ensemble (`null` until measured) |
| Admin › Models | Table 4.1, prediction histograms, agreement shares |
| README / portfolio | Table 4.1 and 4.3 with CIs and the published references in §3, clearly separated |

---

## 8. Commands

| Task | Command (from `ml-research`) |
|---|---|
| Fill all tables for a frozen bundle | `uv run python eval/benchmark.py --bundle build/bundle/2027.01.0 --final --report reports/benchmark-2027.01.0.md` |
| Validation-only comparison (any time) | `uv run python eval/benchmark.py --bundle build/bundle/2027.01.0 --split valid` |
| Agreement and correlation | `uv run python eval/stats.py --bundle build/bundle/2027.01.0 --split valid --report agreement` |
| Slices and ablations | `uv run python eval/slices.py --bundle build/bundle/2027.01.0 --split test` (after the final run) |
| Update this document | Copy the filled tables from `reports/benchmark-{model_set}.md` into §4 in the model-set release PR |
