# Model Card: CodeSentinel AI Detection Ensemble

| Field | Value |
|---|---|
| Document ID | ML-CARD-01 |
| Version | 1.0 (Draft: filled at T-MLD-008) |
| Owner | DA-ML · Manav Sharma (approval) |
| Date | 2026-12-16 |
| Model set | `{model_set}`, not yet trained |
| Related | [ML_MODEL_SPECIFICATION §12](ML_MODEL_SPECIFICATION.md) (per-model card template) · [MODEL_EVALUATION](MODEL_EVALUATION.md) · [DATASET_LICENSES](DATASET_LICENSES.md) · [MODEL_DRIFT_MONITORING](MODEL_DRIFT_MONITORING.md) · NFR-ML-07 |

This is the system-level card for the **deployed ensemble** (what users see). Each member model also has a per-model card `models/{name}/{version}/card.md` using the template in ML_MODEL_SPECIFICATION §12. Every value in braces `{…}` is filled from the benchmark report of the released model set; **no number may be entered before it is measured.**

---

## 1. Overview

| Item | Value |
|---|---|
| What it does | Estimates, per function/method, the probability that it contains a defect or vulnerability, and combines this with static-rule findings into findings, severities and a risk score |
| Members | Fine-tuned CodeBERT (ONNX INT8, temperature-calibrated) · XGBoost 3.4 (isotonic) · scikit-learn Gradient Boosting (isotonic) |
| Combination | Calibrated weighted average, weights `{w_codebert, w_xgb, w_gb}` chosen on validation ([ADR-0010](../architecture/ADR/0010-ensemble-calibrated-weighted-average.md)) |
| Output | `p_ens` ∈ [0,1] per unit; candidate finding when `p_ens ≥ t_recall`; policies Balanced / Precision / Recall with thresholds `{t_balanced}`, `{t_precision}`, `{t_recall}` |
| Version | Model set `{model_set}`; members `{codebert_ver}`, `{xgb_ver}`, `{gb_ver}`; feature spec v1 |
| Owner contact | Project repository issues |

## 2. Intended Use

| Intended | Not intended |
|---|---|
| Prioritizing which functions a developer reviews first | Certifying code as secure or bug-free |
| Learning: seeing why code looks risky (SHAP, token attributions) | Automated blocking of merges or deployments without human review |
| Portfolio demonstration of multi-model ML in production | Assessing people (developers' skill or performance) |
| C/C++ (trained); Python/JS experimental with labels | Languages outside the supported list |

## 3. Training Data

| Item | Value |
|---|---|
| Datasets | Devign (DS-1) {+ Big-Vul (DS-2) if setup S-B}; licences L-01, L-02 ([DATASET_LICENSES](DATASET_LICENSES.md)) |
| Data version | `{data_version}` (hash `{data_hash}`) |
| Splits | Devign official 21,854 / 2,732 / 2,732; Big-Vul training only, deduplicated against all Devign splits |
| Labels | Commit-derived function labels (vulnerability-fixing commits); known label noise |
| User data | **None.** User code is never used for training (PP-10) |

## 4. Evaluation (Devign test split, measured at release)

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | ECE |
|---|---|---|---|---|---|---|---|
| CodeBERT | {} | {} | {} | {} | {} | {} | {} |
| XGBoost | {} | {} | {} | {} | {} | {} | {} |
| Gradient Boosting | {} | {} | {} | {} | {} | {} | {} |
| **Ensemble (Balanced)** | {} | {} | {} | {} | {} | {} | {} |

95% bootstrap confidence intervals and the comparison with the published CodeBERT baseline (62.08% accuracy, SM-08) are in `reports/benchmark-{model_set}.md`. Gates G-M1 – G-M9 and regression results: `reports/gate-{model_set}.md`.

| Supplementary | Result |
|---|---|
| Known-bad suite (DS-3) flagged under Recall | {} / {} |
| Known-good suite flagged under Balanced | {} % |
| Python / JS sanity F1 (experimental) | {} / {} |
| Slices (project, length bucket) | See report |
| Latency p95 per window (2 vCPU) | {} ms |

## 5. Limitations and Risks

| Limitation | Consequence | Mitigation |
|---|---|---|
| Noisy, commit-derived labels; two-project origin of Devign | Modest accuracy ceiling; weak generalization | Honest metrics; rule findings for precise issues |
| Function-level prediction | No exact line for model findings | Token attributions; rules give lines |
| Out-of-distribution languages (Python/JS) | Unreliable probabilities | "Experimental" label; rules primary |
| False negatives | False sense of safety | UI states results are not a guarantee; Recall policy available |
| False positives | Alert fatigue | Policies, feedback, suppressions ([FALSE_POSITIVE_HANDLING](../analysis/FALSE_POSITIVE_HANDLING.md)) |
| Drift as user code differs from training data | Degrading quality | [MODEL_DRIFT_MONITORING](MODEL_DRIFT_MONITORING.md) |
| Adversarial code (renaming, comments) | Score manipulation | Comments stripped; invariance tests MLT-32 – 34 |

## 6. Ethical Considerations

- Output is probabilistic; the UI always shows confidence and model agreement, and never labels code "secure".
- No personal data is used in training; user feedback is used only to tune thresholds and policies, not to retrain (FR-MEM-05).
- Findings must not be used to evaluate individual developers.

## 7. Reproducibility

| Item | Value |
|---|---|
| Code commit | `{sha}` |
| MLflow runs | `{run_ids}` |
| Seeds | `{seeds}` |
| Command | `cd ml-research && make train benchmark MODEL_SET={model_set}` ([MODEL_TRAINING](MODEL_TRAINING.md)) |
| Artefact hashes | `manifest.json` of `{model_set}` |

## 8. Card Maintenance

- Filled and approved with each model-set release (T-MLD-008; promotion checklist in [MODEL_VERSIONING §4.1](MODEL_VERSIONING.md)).
- Published read-only in the app (Models page "About these models") and in `models/{model_set}/MODEL_CARD.md`.
- Drift reviews that change thresholds add a dated note in §4.
