# XGBoost Specification

| Field | Value |
|---|---|
| Document ID | ML-06 |
| Version | 1.0 (Draft) |
| Owner | DA-ML |
| Date | 2026-12-16 |
| Code | Training: `ml-research/train/trees.py --model xgboost` · Serving: `apps/ml/app/models/xgb.py` · SHAP: `app/explain/shap_tree.py` |
| Related | [FEATURE_ENGINEERING](FEATURE_ENGINEERING.md) · [GRADIENT_BOOSTING_SPECIFICATION](GRADIENT_BOOSTING_SPECIFICATION.md) · [MODEL_TRAINING §5](MODEL_TRAINING.md) · [MODEL_COMPARISON](MODEL_COMPARISON.md) · FR-ML-05 |

Values are starting points; final values come from logged runs (C-BUS-07).

---

## 1. Role in the Ensemble

XGBoost scores each unit from the 49 engineered features. It is fast (milliseconds per request), explainable with exact tree SHAP, and supplies the **finding category** for model findings (top positive contribution, [ML_MODEL_SPECIFICATION §6.1](ML_MODEL_SPECIFICATION.md)).

---

## 2. Model Configuration

| Item | Value |
|---|---|
| Library | XGBoost 3.4 (`xgboost.XGBClassifier`, sklearn API for training; `Booster` for serving) |
| Input | `float32` matrix `(n_units, 49)` in FEATURE_SPEC v1 order |
| Objective | `binary:logistic` |
| Eval metrics | `aucpr` (early stopping), `logloss` |
| Tree method | `hist`, `max_bin = 256` |
| Missing values | None by construction (features default to 0); `missing=np.nan` left as default |
| Determinism | `random_state = 42`, `n_jobs = 1` for the final fit (reproducible); tuning may use all cores |

### 2.1 Hyperparameter search space (Optuna TPE, 50 trials)

| Parameter | Range | Scale |
|---|---|---|
| `max_depth` | 3 – 10 | int |
| `learning_rate` | 0.01 – 0.3 | log |
| `n_estimators` | ≤ 2,000 with early stopping (50 rounds on the CV fold's validation part) | — |
| `subsample` | 0.5 – 1.0 | float |
| `colsample_bytree` | 0.5 – 1.0 | float |
| `min_child_weight` | 1 – 10 | float |
| `gamma` | 0 – 5 | float |
| `reg_lambda` | 1e-3 – 10 | log |
| `reg_alpha` | 1e-4 – 1 | log |
| `scale_pos_weight` | {1, neg/pos} | categorical |

Objective of the search: mean **PR-AUC** over 5 folds of `StratifiedGroupKFold` grouped by `commit_id` on the training set ([MODEL_TRAINING §5](MODEL_TRAINING.md)). PR-AUC (not F1) is used during search because it is threshold-free; thresholds are chosen later at the ensemble level.

---

## 3. Final Fit and Calibration

| Step | Rule |
|---|---|
| Refit | Best parameters on the full training set; early stopping on the **validation** split (`aucpr`, 50 rounds); record `best_iteration` |
| Save | `model.ubj` (UBJSON, the XGBoost native binary format; no pickle) |
| Calibration | Isotonic regression (`sklearn.isotonic.IsotonicRegression(out_of_bounds="clip")`) fitted on validation predictions; saved as `calibrator.json` (thresholds `X_thresholds_`, `y_thresholds_`) and re-created at load (no pickle) |
| Feature check | The saved booster's `feature_names` MUST equal FEATURE_SPEC v1 names in order |

---

## 4. Serving

```python
# app/models/xgb.py (sketch)
booster = xgb.Booster(); booster.load_model(path)               # after sha256 verification
booster.set_param({"nthread": 1})
assert booster.feature_names == FEATURE_NAMES_V1

def predict(X: np.ndarray) -> np.ndarray:                       # (n,49) float32 → p_raw (n,)
    d = xgb.DMatrix(X, feature_names=FEATURE_NAMES_V1)
    return booster.predict(d, iteration_range=(0, BEST_ITERATION))

def contributions(X_pos: np.ndarray) -> np.ndarray:            # only for positive candidates (category)
    d = xgb.DMatrix(X_pos, feature_names=FEATURE_NAMES_V1)
    return booster.predict(d, pred_contribs=True)                # exact tree SHAP in log-odds (n, 50) incl. bias
```

| Item | Value |
|---|---|
| Budget | < 5 ms for a typical request (≤ 50 units); `pred_contribs` only for units with `p_ens ≥ t_recall` |
| Memory | < 20 MB |
| Failure | Exception ⇒ `xgboost: null` for the request, `skipped` listed; ensemble re-normalizes |

---

## 5. Explanations

| Use | Method |
|---|---|
| Finding category (every analysis) | `pred_contribs=True` (exact, fast); top positive feature → group → category ([FEATURE_ENGINEERING §2](FEATURE_ENGINEERING.md)) |
| SHAP view (`/v1/explain`) | `shap.TreeExplainer(booster)` path-dependent; top-k (default 10) features with signed values and base value; values in log-odds plus a probability-scale note for the UI |
| Additivity check | Σ contributions + base = margin within 1e-3 (AC-F13-1) |

---

## 6. Artefacts

```
xgboost/1.0.0/
├── model.ubj
├── calibrator.json
├── params.json        # final hyperparameters + best_iteration + feature_spec version
├── importance.json    # gain-based importance + mean |SHAP| on validation
├── metrics.json
└── card.md
```

---

## 7. Acceptance Checklist

- [ ] Tuned with grouped CV; no test-split access during tuning (EP-1)
- [ ] Feature names and order match FEATURE_SPEC v1
- [ ] Validation PR-AUC and F1 logged; test metrics only in the final benchmark run
- [ ] Calibrated; ECE before/after recorded
- [ ] `pred_contribs` additivity test passes
- [ ] Latency < 5 ms per typical request on target host

---

## 8. Commands

| Step | Command (from `ml-research`) |
|---|---|
| Tune + fit | `uv run python train/trees.py --model xgboost --setup S-A --trials 50 --out build/xgboost` |
| Calibrate | `uv run python calibrate/fit.py --model xgboost --dir build/xgboost --split valid` |
| Inspect importance | `uv run python eval/slices.py --model xgboost --dir build/xgboost --report importance` |
| Unit tests (serving) | `cd ../apps/ml && uv run pytest tests/unit/models/test_xgb.py` |
