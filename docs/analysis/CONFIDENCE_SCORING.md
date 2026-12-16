# Confidence Scoring: How to Read Every Number

| Field | Value |
|---|---|
| Document ID | CA-09 |
| Version | 1.0 (Draft) |
| Owner | DA-ML · DA-FE (wording) |
| Date | 2026-12-16 |
| Related | [ML_MODEL_SPECIFICATION §6–§7](../ml/ML_MODEL_SPECIFICATION.md) · [MODEL_OUTPUT_SCHEMA](MODEL_OUTPUT_SCHEMA.md) · [MODEL_EVALUATION §6](../ml/MODEL_EVALUATION.md) · [UI_UX_SPECIFICATION §6](../frontend/UI_UX_SPECIFICATION.md) · FR-ML-07, FR-ML-08 · NFR-ML-03 |

---

## 1. The Numbers

| Number | Range | Produced by | Means | Does **not** mean |
|---|---|---|---|---|
| **Rule confidence** | 0–1 | Rule file (measured) | "Findings from this rule were correct about this often on our test material" (precision) | Probability that this specific line is exploitable |
| **Model raw probability** (`prob_raw`) | 0–1 | Each model | Uncalibrated model output | Anything to show users (internal) |
| **Calibrated probability** (`prob_cal`) | 0–1 | Model + calibrator | Among functions given ~0.8, about 80% were labelled vulnerable on validation data | A guarantee for this function |
| **Ensemble probability** (`p_ens`) | 0–1 | Weighted average of calibrated probabilities | The platform's best single estimate that the function is vulnerable | Severity |
| **Model "confidence"** (display) | 0–1 | `|2·prob_cal − 1|` | How far the model is from undecided (0 = coin flip, 1 = certain) | Correctness |
| **Agreement** | 0–3 | Count of models above their own Balanced threshold | How many independent models flag the function | Probability |
| **Risk score** | 0–100 | `100 × max(p_ens, s_max)` (ADR-0016) | Prioritization score for the unit/file/scan | Probability of breach |

---

## 2. Calibration (why probabilities can be read as probabilities)

| Item | Rule |
|---|---|
| Method | Temperature scaling (CodeBERT), isotonic regression (trees), fitted on the validation split |
| Target | Ensemble ECE ≤ 0.10 on the test split (NFR-ML-03, SM-09) |
| Evidence | Reliability diagrams in the benchmark report ([MODEL_EVALUATION §6](../ml/MODEL_EVALUATION.md)) |
| Caveat | Calibration holds for data like Devign (C, two projects). For Python/JS and for very different codebases, probabilities are **not** calibrated; the experimental label says so |

---

## 3. Policies and Thresholds

| Policy | Threshold chosen on validation to… | Use when |
|---|---|---|
| **Balanced** (default) | Maximize F1 | General use |
| **Precision** | Reach precision ≥ 0.80 | You want few false alarms (P2 Arjun) |
| **Recall** | Reach recall ≥ 0.80 | You want to miss as little as possible (audits, P3 Meera) |

If a target could not be reached on validation, the manifest records `target_met: false` and the UI shows "Precision target not reached for this model set".

---

## 4. Severity Bands for Model Findings

| Ensemble probability | Finding severity | `min_policy` | Shown under |
|---|---|---|---|
| `≥ t_precision` | high | `precision` | All policies |
| `t_balanced ≤ p < t_precision` | medium | `balanced` | Balanced, Recall |
| `t_recall ≤ p < t_balanced` | low | `recall` | Recall only |
| `< t_recall` | No finding | — | — |

Experimental languages: model findings only in the first row (OQ-29, proposed).

---

## 5. UI Wording

| Context | Wording |
|---|---|
| Ensemble probability | "0.83 · Likely risky" (≥ t_precision), "Possibly risky" (≥ t_balanced), "Low but notable" (≥ t_recall), "Unlikely" (< t_recall) |
| Agreement | "3 of 3 models agree" / "Models disagree (1 of 3)" |
| Rule confidence | "Rule confidence 0.90 (how often this rule is right on test code)" in the tooltip |
| Risk score | "Risk 82 · Critical" with band label; tooltip explains it combines rules and models |
| Experimental | "ML is experimental for Python; rules are the primary signal" |
| Never | Percentages with decimals ("83.21%"), "safe", "secure", "guaranteed" |

---

## 6. Rules for Developers

| ID | Rule |
|---|---|
| CS-1 | Show `prob_cal` / `p_ens`, never `prob_raw` |
| CS-2 | Round probabilities to 2 decimals for display, store 4 |
| CS-3 | Don't average risk scores across users or compare across model sets without noting the model set |
| CS-4 | Sort issues by severity, then confidence; sort units by `p_ens` |
| CS-5 | Any new number shown to users is added to §1 with its meaning first |

---

## 7. Tests

| Test | Command |
|---|---|
| Severity band and `min_policy` from thresholds (MO-5, MO-6) | `cd apps/ml && uv run pytest tests/unit/findings -k bands` |
| Display confidence `|2p − 1|` and labels | `pnpm --filter gateway test:unit -- display-scores` |
| ECE gate | `uv run python ml-research/eval/gate.py` (model-set release) |
