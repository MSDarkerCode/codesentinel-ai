# Gradient Boosting Specification (scikit-learn)

| Field | Value |
|---|---|
| Document ID | ML-07 |
| Version | 1.0 (Draft) |
| Owner | DA-ML |
| Date | 2026-12-16 |
| Code | Training: `ml-research/train/trees.py --model gboost` · Serving: `apps/ml/app/models/gbm.py` |
| Related | [FEATURE_ENGINEERING](FEATURE_ENGINEERING.md) · [XGBOOST_SPECIFICATION](XGBOOST_SPECIFICATION.md) · [MODEL_TRAINING §5](MODEL_TRAINING.md) · [MODEL_COMPARISON](MODEL_COMPARISON.md) · FR-ML-06 |

Values are starting points; final values come from logged runs (C-BUS-07).

---

## 1. Role in the Ensemble

The classical scikit-learn `GradientBoostingClassifier` is the **baseline tree model**. It uses the same features as XGBoost but a different implementation (exact splits, no histogram binning, different regularization), which gives the comparison a clean "classical vs modern GBM" axis and adds some diversity to the ensemble. If it turns out to be nearly identical to XGBoost (error correlation > 0.95, [MODEL_EVALUATION §5](MODEL_EVALUATION.md)), the ensemble weight search will give it little weight, and the report says so.

---

## 2. Model Configuration

| Item | Value |
|---|---|
| Library | scikit-learn 1.10, `sklearn.ensemble.GradientBoostingClassifier` |
| Input | `float32` matrix `(n_units, 49)`, FEATURE_SPEC v1 order |
| Loss | `log_loss` |
| Criterion | `friedman_mse` |
| Early stopping | `n_iter_no_change = 20`, `validation_fraction = 0.1`, `tol = 1e-4` |
| Determinism | `random_state = 42` |
| Class imbalance | `sample_weight` with class weights (`w1 = neg/pos`) for setup S-B; none for S-A |

### 2.1 Hyperparameter search space (Optuna TPE, 30 trials)

| Parameter | Range | Scale |
|---|---|---|
| `n_estimators` | 100 – 800 (upper bound; early stopping may use fewer) | int |
| `learning_rate` | 0.01 – 0.2 | log |
| `max_depth` | 2 – 6 | int |
| `subsample` | 0.6 – 1.0 | float |
| `min_samples_leaf` | 1 – 50 | int |
| `max_features` | {`sqrt`, `None`} | categorical |

Search objective and CV: identical to XGBoost (mean PR-AUC over `StratifiedGroupKFold(k=5)` grouped by `commit_id`). Fewer trials because each fit is slower than XGBoost's histogram method on S-B.

`HistGradientBoostingClassifier` is **not** used on purpose: it is algorithmically close to XGBoost's `hist` and would reduce the contrast between the two tree models.

---

## 3. Final Fit, Persistence and Calibration

| Step | Rule |
|---|---|
| Refit | Best parameters on the full training set (internal early stopping as configured) |
| Persist | `joblib.dump(model, "model.joblib", compress=3)` |
| Safety | joblib files are pickles and can execute code when loaded. The service loads `model.joblib` **only** from the verified model directory after its sha256 matches the manifest ([MODEL_REGISTRY §5](MODEL_REGISTRY.md)); never from user input or an unverified path (MA-6) |
| Version pin | The bundle records the exact scikit-learn version; loading with a different minor version fails readiness (pickles are not guaranteed portable) |
| Calibration | Isotonic regression on validation predictions, stored as `calibrator.json` (thresholds arrays, no pickle) |

Optional hardening (R3): convert to a portable format (e.g. ONNX via `skl2onnx`) if a supported converter exists for the pinned version; adopt only if predictions match within 1e-6.

---

## 4. Serving

```python
# app/models/gbm.py (sketch)
verify_sha256(path, manifest.gboost.sha256)
model: GradientBoostingClassifier = joblib.load(path)
assert model.n_features_in_ == 49

def predict(X: np.ndarray) -> np.ndarray:            # (n,49) → p_raw (n,)
    return model.predict_proba(X)[:, 1]
```

| Item | Value |
|---|---|
| Budget | < 5 ms for a typical request |
| Memory | < 30 MB |
| Failure | Exception ⇒ `gboost: null`, listed in `skipped`; ensemble re-normalizes |

---

## 5. Explanations

`shap.TreeExplainer(model)` supports scikit-learn gradient boosting; used only in `/v1/explain` (top-k features, signed values, base value; additivity checked within 1e-3). Category selection for model findings uses XGBoost, not this model.

---

## 6. Artefacts

```
gboost/1.0.0/
├── model.joblib
├── calibrator.json
├── params.json        # hyperparameters, n_estimators_ used, sklearn version, feature_spec version
├── importance.json    # impurity importance + mean |SHAP| on validation
├── metrics.json
└── card.md
```

---

## 7. Acceptance Checklist

- [ ] Same CV scheme and features as XGBoost
- [ ] scikit-learn version recorded and pinned in the ML image
- [ ] Hash verification before load (test with a tampered file ⇒ readiness fails)
- [ ] Calibrated; ECE before/after recorded
- [ ] Error correlation with XGBoost reported
- [ ] Latency < 5 ms per typical request

---

## 8. Commands

| Step | Command (from `ml-research`) |
|---|---|
| Tune + fit | `uv run python train/trees.py --model gboost --setup S-A --trials 30 --out build/gboost` |
| Calibrate | `uv run python calibrate/fit.py --model gboost --dir build/gboost --split valid` |
| Tamper test | `cd ../apps/ml && uv run pytest tests/unit/models/test_gbm_integrity.py` |
