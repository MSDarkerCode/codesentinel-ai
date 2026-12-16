# Model Training and Evaluation Methodology: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ML-03 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma · DA-ML |
| Date | 2026-12-16 |
| Related | [ML_MODEL_SPECIFICATION](ML_MODEL_SPECIFICATION.md) · [DATASET_SPECIFICATION](DATASET_SPECIFICATION.md) · [SUCCESS_METRICS SM-06 – SM-10](../requirements/SUCCESS_METRICS.md) · [NON_FUNCTIONAL_REQUIREMENTS §13](../requirements/NON_FUNCTIONAL_REQUIREMENTS.md) · [ai/EVALUATION](../ai/EVALUATION.md) (LLM layer, separate) |
| Tasks | T-MLD-004 – T-MLD-008, T-MLS-006, T-HUM-007, T-HUM-008 |

This document covers the **detection models** (CodeBERT, XGBoost, Gradient Boosting, ensemble). Evaluation of the LLM assistance layer is in [ai/EVALUATION](../ai/EVALUATION.md).

---

## 1. Principles

| ID | Principle |
|---|---|
| EP-1 | **The Devign test split is touched once per model set**, after all choices are frozen. No tuning, threshold or weight selection uses it (NFR-ML-01) |
| EP-2 | **Same split, same metrics, same code** for all models, so the comparison is fair |
| EP-3 | **Every number comes from a logged run** (MLflow run ID in the report); empty cells stay empty (C-BUS-07) |
| EP-4 | **Report uncertainty**: confidence intervals and significance tests, not single numbers |
| EP-5 | **Report failures too**: if the ensemble does not beat the best single model, say so (A-08) |
| EP-6 | **Evaluate what is deployed**: the INT8 ONNX model and the calibrated ensemble, not only the training checkpoint |

---

## 2. Training Procedure

> Scripts, commands and stage outputs: [MODEL_TRAINING](MODEL_TRAINING.md). Result tables: [MODEL_COMPARISON](MODEL_COMPARISON.md).

```mermaid
flowchart TB
    D[data-YYYY.MM.n<br/>S-A / S-B] --> T1[Tune trees<br/>Optuna + grouped CV on train]
    D --> T2[Fine-tune CodeBERT<br/>GPU notebook, early stop on valid]
    T1 --> F1[Refit trees<br/>on full train]
    T2 --> X[Export ONNX → INT8<br/>parity + quantization check]
    F1 --> C[Calibrate on valid]
    X --> C
    C --> E[Ensemble weights +<br/>thresholds on valid]
    E --> Z[Freeze model set]
    Z --> TEST[Evaluate once on test]
    TEST --> R[Benchmark report +<br/>model cards]
```

| Step | Where | Output |
|---|---|---|
| Tree tuning | CPU (laptop/CI runner) | Optuna study (50 / 30 trials), best params |
| CodeBERT fine-tuning | Free GPU notebook (T-HUM-007), resumable | Best checkpoint by valid F1 |
| Export + quantize | CPU | `model.onnx`, `model.int8.onnx`, parity report |
| Calibration | CPU, valid split | Calibrator files, ECE before/after |
| Ensemble + thresholds | CPU, valid split | Weights, thresholds → manifest |
| Freeze | — | `model_set` id, manifest with hashes |
| Test | CPU, test split, **once** | Predictions file + metrics |

### 2.1 Experiment tracking (MLflow)

| Logged per run | Example |
|---|---|
| Params | All hyperparameters, seed, setup (S-A/S-B), feature spec version |
| Data | Data version + manifest hash |
| Code | Git commit SHA (dirty working tree → run refused) |
| Metrics | All §3 metrics on valid (and on test for the final run, tagged `final_test=true`) |
| Artefacts | Model files, calibrators, predictions (`uid, label, p_raw, p_cal`), plots |
| Environment | Library versions, hardware (GPU type / CPU) |

Runs are reproducible from seed + commit + data version (NFR-ML-05). GPU non-determinism in CodeBERT is accepted; its run-to-run spread is reported if more than one seed is affordable.

---

## 3. Metrics

Positive class = vulnerable (1). Threshold-dependent metrics are reported at the **Balanced** threshold chosen on validation, plus at Precision and Recall thresholds for the ensemble.

| Metric | Definition | Why |
|---|---|---|
| **Accuracy** | (TP + TN) / N | Official CodeXGLUE metric; comparison with published baselines (SM-08) |
| **Precision** | TP / (TP + FP) | Noise users see |
| **Recall** | TP / (TP + FN) | Defects caught |
| **F1** | Harmonic mean of P and R | Primary model-selection metric (SM-07) |
| **ROC-AUC** | Area under ROC | Threshold-free ranking quality |
| **PR-AUC** | Area under precision-recall (average precision) | Better than ROC under imbalance |
| **MCC** | Matthews correlation | Balanced single number for imbalanced data |
| **ECE** | Expected calibration error, 15 equal-width bins | SM-09, NFR-ML-03 |
| **Brier score** | Mean squared error of probabilities | Calibration + sharpness |
| **Latency** | p50/p95 per 512-token window (CodeBERT), per unit (trees, ensemble) on the target host | SM-06, NFR-PERF-03 |
| **Size / RAM** | Model file size; RSS per worker | A-10 |

### 3.1 Published baseline comparison (SM-08)

The CodeXGLUE leaderboard reports **accuracy** on the Devign test split; CodeBERT's published result is **62.08%**. SM-08 is therefore checked on accuracy: our FP32 CodeBERT (setup S-A) should reach **≥ 59.08%**. Our F1 and other metrics are reported alongside but have no official baseline.

---

## 4. Experiment Matrix

| ID | Experiment | Setup | Purpose | Required for |
|---|---|---|---|---|
| E-01 | Majority-class baseline | S-A | Floor for every metric | Report |
| E-02 | Logistic regression on FEATURE_SPEC v1 | S-A | Shows how much the trees add over a linear model | Report |
| E-03 | XGBoost | S-A, S-B | Main tree model | SM-06 |
| E-04 | Gradient Boosting | S-A, S-B | Classical tree baseline | SM-06 |
| E-05 | CodeBERT FP32 | S-A, S-B | Main transformer model; SM-08 | SM-06, SM-08 |
| E-06 | CodeBERT INT8 (deployed) | Best of S-A/S-B | Quantization loss | SM-10, NFR-ML-04 |
| E-07 | Ensemble (weighted average, calibrated) | Best setup | Headline result | SM-07, SM-09 |
| E-08 | Stacker (logistic regression) | Best setup | Adopt only if +1 F1 on valid (ADR-0010) | Decision |
| E-09 | Ablation: trees without rule-signal features (rows 42–45) | S-A | Do rule signals help, or do they leak dataset artefacts? | Report |
| E-10 | Ablation: CodeBERT window aggregation max vs mean vs first-window | S-A | Validates FR-ML-04 choice | Report |
| E-11 | Ablation: CodeBERT with vs without comments in input | S-A | Validates preprocessing choice | Report |
| E-12 | Leave-one-project-out: train on QEMU, test on FFmpeg test functions (and reverse) | S-A | Generalisation across projects | Report |
| E-13 | DS-3 golden suite | Deployed set | Regression gate | NFR-ML-06 |
| E-14 | DS-4 Python/JS sanity sets | Deployed set | OOD behaviour (§ ML spec 9) | Report, OQ-29 |
| E-15 | Latency + memory benchmark | Deployed set on target host | NFR-PERF-03, A-09, A-10 | SM-06 |

E-01 – E-07, E-13 and E-15 are required for M1 (S4). E-08 – E-12 and E-14 are completed by T-MLD-008 (S10) if not done earlier.

---

## 5. Statistical Method

| Question | Method |
|---|---|
| Uncertainty of each metric | **Bootstrap** over test units: 2,000 resamples, 95% percentile CI |
| Ensemble vs best single model (SM-07) | **McNemar's test** on paired test predictions at Balanced thresholds (α = 0.05) + paired bootstrap CI of the F1 difference |
| Do the models make different errors? (A-08) | Pairwise **error correlation** and **disagreement rate** on validation; Q-statistic |
| Seed variance | Trees: 5 seeds, mean ± sd. CodeBERT: 1 seed by default (GPU budget); 3 seeds if quota allows, then mean ± sd |
| Multiple comparisons | Only the pre-registered comparisons in §4 are tested; others are labelled exploratory |

"Ensemble F1 ≥ best single-model F1" (SM-07) is met if the point estimate is ≥ and the paired CI's lower bound is > −1 F1 point. If not met, the report states it, and the A-08 fallback applies (trees as fast explainable pre-filters).

---

## 6. Calibration and Threshold Evaluation

| Item | Procedure |
|---|---|
| Reliability diagrams | Per model (raw and calibrated) and for the ensemble, on test, 15 bins, with bin counts |
| ECE | Before and after calibration; target ensemble ECE ≤ 0.10 (SM-09) |
| Threshold transfer | Thresholds chosen on valid; report achieved precision/recall on test for each policy; flag if Precision policy precision < 0.75 or Recall policy recall < 0.75 on test |
| Policy table | For each policy: threshold, P, R, F1, share of units flagged |

---

## 7. Slices and Error Analysis

| Slice | Why |
|---|---|
| Project (QEMU / FFmpeg) | Devign comes from two projects |
| Function length buckets (≤ 128, 129–512, > 512 tokens) | Window effect |
| Cyclomatic complexity buckets | Do models just learn "big = risky"? |
| Rule hit present vs absent | Overlap of models and rules |
| Agreement level (0–3 models positive) | Value of agreement shown in the UI |

Error analysis: 50 random false positives and 50 false negatives of the ensemble, tagged by hand (label noise / genuine miss / pattern), summarized in the report. Suspected label errors go to `reports/label_issues.csv` (never relabelled).

---

## 8. Performance Benchmark Method (E-15)

| Setting | Value |
|---|---|
| Host | Target container size (2 vCPU, 4 GB) or the chosen host's equivalent |
| Warm-up | 50 windows discarded |
| Load | 1,000 windows from test functions, batch sizes 1, 4, 8; single process and with 2 workers |
| ORT | Same settings as production ([CODEBERT_SPECIFICATION §7](CODEBERT_SPECIFICATION.md)) |
| Report | p50/p95/p99 per window, throughput, RSS per worker, CPU %; whole-pipeline timings for 20 typical snippets |
| Tool | `apps/ml/bench/bench_inference.py` (T-MLS-006) |

---

## 9. Acceptance Gates

| Gate | Criterion | Source | Evidence |
|---|---|---|---|
| G-M1 | Benchmark table complete for 3 models + ensemble on Devign test | SM-06 | Report |
| G-M2 | Ensemble F1 ≥ best single model (with §5 rule) | SM-07, NFR-ML-02 | Report |
| G-M3 | CodeBERT FP32 accuracy ≥ 59.08% (S-A) | SM-08 | Report |
| G-M4 | Ensemble ECE ≤ 0.10 | SM-09, NFR-ML-03 | Report |
| G-M5 | INT8 F1 drop ≤ 2 points vs FP32 | SM-10, NFR-ML-04 | Report |
| G-M6 | p95 ≤ 250 ms per window on target host | NFR-PERF-03 | Benchmark |
| G-M7 | DS-3: 100% known-bad flagged under Recall; ≤ 10% known-good flagged under Balanced | NFR-ML-06, AC-F03-7 | Regression run |
| G-M8 | Every model traceable (data version, commit, params, seed) | NFR-ML-05 | MLflow |
| G-M9 | Model cards written | NFR-ML-07 | Cards |

A failed gate does not silently block the project: the owner decides (T-HUM-008) between retraining, the documented fallback (A-06, A-08, A-09) or accepting with disclosure, recorded in [DECISIONS](../delivery/DECISIONS.md).

---

## 10. Regression Gate for New Model Sets (NFR-ML-06)

Operational gate checks MR-1 – MR-9, triggers and golden outputs: [MODEL_REGRESSION_TESTING](../testing/MODEL_REGRESSION_TESTING.md). Post-release monitoring: [MODEL_DRIFT_MONITORING](MODEL_DRIFT_MONITORING.md).

Run by `ml-research/eval/gate.py` before any new model set is released:

1. Evaluate the candidate on the frozen Devign test split and DS-3.
2. Compare with the currently deployed model set's stored test predictions.
3. **Block** if: F1 drops by > 2 points; any DS-3 known-bad unit is missed under Recall; ECE > 0.10; p95 latency regresses by > 20%.
4. Write `reports/gate-{model_set}.md` and attach it to the release PR.

In regular CI, ML tests use **tiny fixture models** (same interfaces) so pipelines stay fast; the full gate runs only on model-set release PRs (label `model-release`).

---

## 11. Benchmark Report Template (`reports/benchmark-{model_set}.md`)

```markdown
# Benchmark: model set {model_set} ({date})
Data: {data version} · Setup: {S-A | S-B} · Test: Devign official test (2,732) · Commit: {sha}

| Model | Acc | P | R | F1 [95% CI] | ROC-AUC | PR-AUC | ECE | p95 ms | Size MB | MLflow run |
|---|---|---|---|---|---|---|---|---|---|---|
| Majority class | | | | | | | | — | — | |
| Logistic regression | | | | | | | | | | |
| Gradient Boosting | | | | | | | | | | |
| XGBoost | | | | | | | | | | |
| CodeBERT FP32 | | | | | | | | | | |
| CodeBERT INT8 | | | | | | | | | | |
| **Ensemble** | | | | | | | | | | |

Published CodeBERT accuracy (CodeXGLUE): 62.08%. Ours: {x} (Δ {d}).
Ensemble vs best single: McNemar p = {p}; ΔF1 = {d} [CI].
Policies: {table §6}. Slices: {§7}. Ablations: {E-09 – E-12}. Gates: {§9 table with pass/fail}.
Limitations: {free text}.
```
