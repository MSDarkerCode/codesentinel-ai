# Model Regression Testing

| Field | Value |
|---|---|
| Document ID | TST-09 |
| Version | 1.0 (Draft) |
| Owner | DA-ML · Manav Sharma (release decision) |
| Date | 2026-12-16 |
| Related | [MODEL_EVALUATION §10](../ml/MODEL_EVALUATION.md) · [MODEL_VERSIONING §4](../ml/MODEL_VERSIONING.md) · [ML_TESTING](ML_TESTING.md) · [MODEL_DRIFT_MONITORING](../ml/MODEL_DRIFT_MONITORING.md) · NFR-ML-06 |

A model regression is any change that makes detection worse than the deployed model set. Regression tests run **before** a new model set is approved; drift monitoring watches the deployed set **after**.

---

## 1. Triggers

| Change | Regression run required |
|---|---|
| New model set (any model, calibrator, weights, thresholds) | Full (§2) |
| Rule pack release | Full (rules feed features and findings) |
| Preprocessing/grammar/tokenizer change in `apps/ml/app/pipeline` | Full + golden updates reviewed |
| ML service code change not affecting outputs | Golden suite only (CI) |
| Dependency bump of onnxruntime, xgboost, scikit-learn, transformers | Full (numerical changes possible) |

## 2. Regression Gate (`ml-research/eval/gate.py`)

| ID | Check | Block if |
|---|---|---|
| MR-1 | Ensemble F1 on Devign test vs deployed | Drops > 2 points |
| MR-2 | Per-model F1 | Any model drops > 3 points (warning if the ensemble still passes) |
| MR-3 | Known-bad suite under Recall | Any miss |
| MR-4 | Known-good suite under Balanced | > 10% flagged |
| MR-5 | ECE | > 0.10 |
| MR-6 | Latency p95 per window | Regresses > 20% |
| MR-7 | Prediction stability on the frozen "canary" set (500 validation units) | > 10% of units change label under Balanced without an explained reason |
| MR-8 | Slices | Any slice F1 drops > 5 points (warning) |
| MR-9 | Python/JS sanity sets | F1 drops > 5 points (warning; experimental) |

Comparison uses the stored test predictions of the deployed set (`reports/predictions-{set}.parquet`), so the deployed set doesn't need re-running.

## 3. Golden Output Suite (CI, every ML PR)

`apps/ml/tests/golden/` holds inputs and expected outputs (findings, unit IDs, fingerprints, rounded probabilities from **fixture models**). A diff fails CI; intentional changes update the golden files in the same PR with an explanation. This catches pipeline regressions without real models.

## 4. Report

`reports/gate-{set}.md`: table of MR-1 – MR-9 with candidate vs deployed values, pass/warn/block, canary label changes with examples (unit hashes only), and the recommendation. Attached to the model-release PR ([MERGE_STRATEGY §4](../delivery/MERGE_STRATEGY.md)).

## 5. Commands

| Task | Command |
|---|---|
| Gate | `cd ml-research && uv run python eval/gate.py --candidate <set> --previous <deployed set>` |
| Update canary predictions after release | `uv run python eval/benchmark.py --bundle build/bundle/<set> --canary --save` |
| Golden suite | `cd apps/ml && uv run pytest tests/golden` · update: `uv run pytest tests/golden --update-golden` |
