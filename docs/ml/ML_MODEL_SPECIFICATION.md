# ML Model Specification: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ML-01 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma · DA-ML |
| Date | 2026-12-16 |
| Related | [ML_ARCHITECTURE](ML_ARCHITECTURE.md) · [DATASET_SPECIFICATION](DATASET_SPECIFICATION.md) · [MODEL_EVALUATION](MODEL_EVALUATION.md) · [SYSTEM_DESIGN §7](../architecture/SYSTEM_DESIGN.md) · [ADR-0010](../architecture/ADR/0010-ensemble-calibrated-weighted-average.md) · [ADR-0011](../architecture/ADR/0011-datasets-and-splits.md) · [ADR-0015](../architecture/ADR/0015-issue-fingerprints.md) · [ADR-0016](../architecture/ADR/0016-risk-score-formula.md) · [ADR-0017](../architecture/ADR/0017-codebert-attribution.md) |

All hyperparameter values below are **starting points**. Final values come from tuning runs recorded in MLflow and in the benchmark report; numbers in result tables are filled only from real runs (C-BUS-07).

---

## 1. Purpose and Task Definition

| Item | Definition |
|---|---|
| Task | **Binary classification per function (unit)**: is this function likely to contain a security-relevant defect? |
| Label 1 | Vulnerable / defect-prone (as labelled by the dataset, see [DATASET_SPECIFICATION §4](DATASET_SPECIFICATION.md)) |
| Label 0 | Not labelled vulnerable |
| Unit | A function or method found by tree-sitter; code outside functions forms one `<module>` unit (FR-ML-01) |
| Output per unit | Raw and calibrated probability from each model, ensemble probability, label under each policy, risk score 0–100 |
| Not in scope | Line-level localisation by the models (rules provide line ranges), CWE classification by the models, exploitability |

---

## 2. Detection Stack Overview

```mermaid
flowchart LR
    C[Code] --> D[Detect language] --> P[Parse + segment<br/>tree-sitter]
    P --> R[Fast rules]
    P --> F[Features<br/>FEATURE_SPEC v1]
    P --> T[Tokenize<br/>512 windows]
    R --> F
    F --> X[XGBoost]
    F --> G[Gradient Boosting]
    T --> B[CodeBERT<br/>ONNX INT8]
    X --> CX[Isotonic] --> E
    G --> CG[Isotonic] --> E
    B --> CB[Temperature] --> E[Weighted<br/>ensemble]
    E --> TH[Policy thresholds]
    E --> RS[Risk score]
    R --> RS
    TH --> FB[Findings + fingerprints]
    R --> FB
```

| Component | Role | Why it is in the stack |
|---|---|---|
| **Fast rules** | Known-dangerous patterns with exact line ranges | Precise, explainable, language-independent of training data |
| **CodeBERT** | Reads raw tokens; learns semantic patterns | Strongest single learned model on code (published baseline exists) |
| **XGBoost** | Engineered features, gradient-boosted trees | Fast, strong on tabular signals, SHAP-explainable |
| **Gradient Boosting** (scikit-learn) | Same features, classical GBM | Baseline against XGBoost; adds ensemble diversity |
| **Ensemble** | Calibrated weighted average | One trustworthy probability; policy control (FR-ML-07, FR-ML-08) |

---

## 3. Inputs and Preprocessing (shared by training and serving)

Language detection, parsing, segmentation, normalization and model-input text are implemented once in `apps/ml/app/pipeline/` and specified in **[DATA_PREPROCESSING](DATA_PREPROCESSING.md)**. Limits: snippet ≤ 2,000 lines / 200 KB; batch ≤ 64 units.

---

## 4. Feature Specification (FEATURE_SPEC v1)

The tree models use **49 engineered features** in 8 groups (size, complexity, control flow, memory, risky API, lexical, rule signal, language). The catalogue, extraction algorithms, API lists and change process are in **[FEATURE_ENGINEERING](FEATURE_ENGINEERING.md)**, which is the single source; row numbers cited elsewhere (e.g. "rows 20–29") refer to its §2 table.

---

## 5. Model Specifications

| Model | Input | Runtime format | Calibration | Detailed specification |
|---|---|---|---|---|
| CodeBERT (fine-tuned `microsoft/codebert-base`) | 512-token windows, stride 256, max over windows | ONNX INT8 | Temperature | [CODEBERT_SPECIFICATION](CODEBERT_SPECIFICATION.md) |
| XGBoost 3.4 | FEATURE_SPEC v1 | UBJSON | Isotonic | [XGBOOST_SPECIFICATION](XGBOOST_SPECIFICATION.md) |
| Gradient Boosting (scikit-learn 1.10 `GradientBoostingClassifier`) | FEATURE_SPEC v1 | joblib (hash-verified) | Isotonic | [GRADIENT_BOOSTING_SPECIFICATION](GRADIENT_BOOSTING_SPECIFICATION.md) |

Training procedure: [MODEL_TRAINING](MODEL_TRAINING.md). Comparison: [MODEL_COMPARISON](MODEL_COMPARISON.md).

---

## 6. Calibration, Ensemble and Policies

Per [ADR-0010](../architecture/ADR/0010-ensemble-calibrated-weighted-average.md):

| Step | Specification |
|---|---|
| Calibration | Temperature (CodeBERT), isotonic (trees); fitted on the validation split; ECE reported before/after |
| Ensemble | `p_ens = Σ wᵢ · p_cal,i`, weights on a 0.1 grid with Σw = 1 (66 combinations) maximizing validation F1 at its best threshold; ties → the most even weights |
| Stacker trial | Logistic regression on the three calibrated probabilities (5-fold on validation); adopted only if +1 F1 point on validation *and* still explainable in the UI |
| Missing model | If a model fails for a unit, weights re-normalize over the remaining models; the response lists `skipped` models |
| Policies | **Balanced** = threshold at max validation F1 · **Precision** = lowest threshold with validation precision ≥ 0.80 · **Recall** = highest threshold with validation recall ≥ 0.80. If a target cannot be reached, the closest achievable threshold is used and the manifest records `target_met: false` |
| Agreement | Per unit: number of models above their *own* Balanced threshold (0–3); shown in the agreement matrix (FR-MOD-02) |

### 6.1 Model-generated findings

The ML service emits a **candidate** finding with `source: "ensemble"` spanning the unit for every unit with `p_ens ≥ t_recall`, tagged with `min_policy` (the strictest policy it passes). The Gateway keeps only candidates that pass the user's active policy ([BUSINESS_LOGIC BR-1.7](../backend/BUSINESS_LOGIC.md)), so switching policy never needs a new inference. Fields:

| Field | Rule |
|---|---|
| `category` | Group of the top positive XGBoost contribution (`pred_contribs`) mapped by [FEATURE_ENGINEERING §2](FEATURE_ENGINEERING.md) groups (e.g. *memory-safety* for rows 20–29, *injection* for 30–32), else `defect-risk` |
| `severity` (display) | `p_ens ≥ t_precision` → **high**; `≥ t_balanced` → **medium**; `≥ t_recall` → **low** |
| `confidence` | `p_ens` |
| `message` | "Models estimate this function is likely defect-prone (ensemble {p}%). {top features}." |
| `fingerprint` | ADR-0015 with a fixed category `defect-risk` and source key `model`, so suppressions survive model-set changes ([INFERENCE_PIPELINE §6.4](INFERENCE_PIPELINE.md)) |

Rule findings inside the unit are reported separately and raise the unit's risk via `s_max` (§7).

---

## 7. Risk Score

Per [ADR-0016](../architecture/ADR/0016-risk-score-formula.md): `risk_u = round(100 × max(p_ens, s_max))` with rule weights critical 0.95, high 0.80, medium 0.50, low 0.20 (quality findings excluded, [CODE_QUALITY_METRICS §4](../analysis/CODE_QUALITY_METRICS.md)). File and scan risk use `0.6 × LOC-weighted mean + 0.4 × max`. Bands: 0–24 Low, 25–49 Moderate, 50–74 High, 75–100 Critical. Formula version `risk-1` is stored in the manifest and on each scan.

---

## 8. Versioning, Manifest and Release

Model versions (SemVer per model), model-set versions (`YYYY.MM.patch`), the manifest, integrity hashes, promotion and rollback are specified in **[MODEL_VERSIONING](MODEL_VERSIONING.md)** and **[MODEL_REGISTRY](MODEL_REGISTRY.md)**. Key rule: the `model_set` changes whenever any model, calibrator, weight, threshold, feature spec or rule pack changes, and it is part of every Gateway cache key.

---

## 9. Language Coverage Policy

Public training data is C/C++ (C-TEC-08, [ADR-0025](../architecture/ADR/0025-language-support.md)). The models still run on Python and JavaScript (CodeBERT was pretrained on both; FEATURE_SPEC covers them), but those predictions are out-of-distribution.

| Language | Rules | Model scores shown | Model findings raised | UI label |
|---|---|---|---|---|
| C, C++ | ✅ | ✅ | Active policy threshold | — |
| Python, JavaScript | ✅ | ✅ | Only at the **Precision** threshold, whatever the policy (proposed, OQ-29) | "ML is experimental for this language; rules are the primary signal" |

The Python/JS sanity sets ([DATASET_SPECIFICATION §3](DATASET_SPECIFICATION.md)) are evaluated and reported separately; the label is removed only if a language-specific labelled dataset is added later.

---

## 10. Explainability

Per [ADR-0017](../architecture/ADR/0017-codebert-attribution.md):

| Model | Method | Output | Budget |
|---|---|---|---|
| XGBoost, Gradient Boosting | SHAP `TreeExplainer` (path-dependent) on the unit's feature vector | Top-10 features with signed contributions + base value | ≤ 300 ms |
| CodeBERT | Integrated Gradients (Captum) on input embeddings of the FP32 PyTorch model in the separate `ml-explain` process; baseline = `<pad>` embeddings; 32 steps; computed on the **highest-scoring window** only; attributions summed per token, then per line. Fallback if memory is tight: leave-one-line-out occlusion on the ONNX model | Token and line heatmap | ≤ 8 s † for 512 tokens |

Attributions are cached by the Gateway (`cs:cache:ex:*`).

---

## 11. Embeddings

FR-ML-12 originally specified 768-d CodeBERT embeddings. For similar-code search this is **superseded by [ADR-0029](../architecture/ADR/0029-embeddings-voyage.md)** (`voyage-code-4`, 512-d, via the Atlas Embedding API), subject to the OQ-27 bake-off. The ML service keeps `/v1/embed/text` only as the local fallback embedder (voyage-4-nano). CodeBERT `<s>` vectors remain available as an evaluation baseline in the bake-off.

---

## 12. Model Card Template (NFR-ML-07)

Each deployed model has `models/{name}/{version}/card.md` (template below). The system-level card for the deployed ensemble is [MODEL_CARD](MODEL_CARD.md).

```markdown
# Model card: {name} {version} (model set {model_set})
- **Intended use:** ranking functions by defect likelihood to guide human review. Not a security certification.
- **Training data:** {dataset versions + hashes}, setup {Devign-only | Devign+Big-Vul}
- **Languages:** trained on C/C++; experimental on Python/JS
- **Metrics (Devign test split):** Acc / P / R / F1 / ROC-AUC / PR-AUC / ECE, with 95% CIs
- **Calibration:** method + reliability diagram link
- **Performance:** p50/p95 latency per window/unit on {host}, size, RAM
- **Known limitations:** label noise, two-project origin of Devign, OOD languages, functions > 512 tokens
- **Ethical considerations:** false negatives can give false confidence; output is probabilistic
- **Reproduce:** commit {sha}, MLflow run {id}, seed {n}
```

---

## 13. Known Limitations

| Limitation | Effect | Mitigation / disclosure |
|---|---|---|
| Commit-derived labels are noisy | Precision/recall ceilings; published Devign accuracy is modest (~62% for CodeBERT) | Report honestly; rules provide precise findings |
| Devign comes from two C projects | Weak generalisation to other codebases | Big-Vul augmentation; per-project slices in the report |
| Function-level only | No exact line for model findings | Token heatmap (F-13); rules give lines |
| OOD for Python/JS | Unreliable model scores | §9 policy and UI label |
| Max-over-windows | Long functions get more chances to score high | Measured in ablation (E-10) |
