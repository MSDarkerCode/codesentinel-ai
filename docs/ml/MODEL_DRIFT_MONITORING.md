# Model Drift Monitoring

| Field | Value |
|---|---|
| Document ID | ML-DRIFT-01 |
| Version | 1.0 (Draft) |
| Owner | DA-ML (jobs, dashboards) · Manav Sharma (reviews, threshold decisions) |
| Date | 2026-12-16 |
| Related | [LOGGING_MONITORING §4.3, §6.2](../architecture/LOGGING_MONITORING.md) (`PredictionDrift`, `FalsePositiveRise`) · [MODEL_REGRESSION_TESTING](../testing/MODEL_REGRESSION_TESTING.md) · [FALSE_POSITIVE_HANDLING](../analysis/FALSE_POSITIVE_HANDLING.md) · [MODEL_VERSIONING](MODEL_VERSIONING.md) · T-OBS-002 |

Drift = the deployed model set behaving differently over time because inputs or the relationship between inputs and labels change. There are no ground-truth labels in production, so monitoring uses **proxies**: input statistics, prediction distributions and user feedback.

---

## 1. What Is Monitored

| ID | Signal | Source | Granularity |
|---|---|---|---|
| DR-1 | Prediction distribution (`p_ens` and each member's calibrated probability) | `ml_prediction_probability` histogram (ML metrics) | Model set × language |
| DR-2 | Input distribution: language mix, unit length (windows per unit) | `ml_units_total{language}`, `ml_windows_per_unit` | Language |
| DR-3 | Feature drift: top-10 XGBoost features by importance | Weekly aggregate job over `scan_units.features` summary stats (means/quantiles only) | Feature |
| DR-4 | Flag rate under Balanced | `ml_predictions_total{model="ensemble",label}` (label at the Balanced threshold) | Model set |
| DR-5 | Member disagreement rate (agreement 1–2 of 3) | `ml_agreement_total{agreement}` | Model set |
| DR-6 | False-positive share of feedback | `feedback` collection (verdicts) | Category, source (rule vs model) |
| DR-7 | Windows truncated share (units at the 8-window cap) | `ml_windows_per_unit` (bucket 8) | Model set |
| DR-8 | Skipped-model share | `ml_model_skipped_total{model,reason}` | Model |

No code and no per-user data are used: only aggregate statistics (UCH-3).

## 2. Baselines

At each model-set release, the benchmark job stores a **baseline** for DR-1 – DR-5 computed on a reference sample: Devign validation + DS-4 sanity sets, plus the first 14 days of production aggregates after release (the production baseline replaces the offline one once ≥ 1,000 units are scored). Stored in `models/{model_set}/drift-baseline.json`.

## 3. Metrics and Thresholds

Population Stability Index over 10 fixed bins (probabilities) or decile bins from the baseline (features/lengths):

`PSI = Σ (a_i − e_i) · ln(a_i / e_i)` with ε = 1e-4 for empty bins.

| Signal | Metric | Notify | Investigate | Window | Minimum volume |
|---|---|---|---|---|---|
| DR-1 | PSI | > 0.1 (watch) | **> 0.2 → `PredictionDrift`** | Weekly | 500 units |
| DR-2 | PSI per language; language share change | > 0.2 | > 0.3 | Weekly | 500 units |
| DR-3 | PSI per feature | > 0.2 on ≥ 3 features | > 0.3 on any top-3 feature | Weekly | 500 units |
| DR-4 | Absolute change in flag rate | > 5 points | > 10 points | Weekly | 500 units |
| DR-5 | Change in disagreement rate | > 5 points | > 10 points | Weekly | 500 units |
| DR-6 | FP share | — | **> 50% over 7 d → `FalsePositiveRise`** | 7 d rolling | 30 verdicts |
| DR-7, DR-8 | Share | > 5% | > 15% | Daily | 100 units |

Below minimum volume, the job reports "insufficient data" instead of alerting (demo traffic may be low).

## 4. Jobs

| Job | Where | Schedule | Output |
|---|---|---|---|
| `drift-weekly` | Gateway `maintenance` queue (reads Prometheus range queries + Mongo aggregates) | Monday 03:17 UTC | `drift_psi{signal,language}` gauges; report `reports/drift/<yyyy-ww>.md` (committed by owner) |
| `fp-share` | Same | Daily | `feedback_fp_share` gauge |
| Alert rules | Prometheus/Grafana | Continuous | `PredictionDrift`, `FalsePositiveRise` (LOGGING_MONITORING §6.2) |

## 5. Response Playbook

| Situation | Likely cause | Action |
|---|---|---|
| DR-2 shift (e.g. many Python users) and DR-1 shift together | Input mix changed, model fine | Report per language; no action unless per-language flag rate changes |
| DR-1 shift with stable DR-2/DR-3 | Pipeline or dependency change | Compare with release date; run golden + regression tests on the deployed image; roll back if a bug ([ROLLBACK_PLAN](../operations/ROLLBACK_PLAN.md)) |
| DR-6 high for one rule | Noisy rule | Adjust or disable the rule (rule pack release) |
| DR-6 high for model findings | Threshold too low for real code | Recompute policy thresholds on feedback (analysis only), ship as a new model set via the regression gate |
| DR-7 high | Longer functions than expected | Review window cap; document |
| DR-8 high | Member failing | Treat as incident ([FAILURE_HANDLING](../operations/FAILURE_HANDLING.md)) |

Every investigation ends with a dated note in `reports/drift/` and, if thresholds or the model set change, a DECISIONS entry and a [MODEL_CARD](MODEL_CARD.md) update.

## 6. Commands

| Task | Command |
|---|---|
| Run drift job now | `pnpm --filter gateway ops:drift --week current` |
| Compute PSI offline from exported aggregates | `cd ml-research && uv run python eval/drift.py --baseline models/<set>/drift-baseline.json --current reports/drift/<week>.json` |
| Create baseline at release | `uv run python eval/drift.py --make-baseline --bundle build/bundle/<set>` |
