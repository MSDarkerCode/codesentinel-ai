# ADR-0010: Ensemble = calibrated weighted average with policy thresholds

| Field | Value |
|---|---|
| Status | **Proposed** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | FR-ML-07, FR-ML-08, FR-MOD-03, OQ-05, OBJ-3 |

## Context

Three models produce probabilities on different scales. Users must see how the final verdict was made (FR-MOD-03) and choose a precision/recall trade-off (FR-ML-08).

## Decision

Calibrate each model on the validation split (temperature scaling for CodeBERT; isotonic regression for XGBoost and Gradient Boosting). Combine with a **weighted average** `p = Σ wᵢ·pᵢ`, weights found by grid search (step 0.1, Σw = 1) maximizing validation F1. Derive three thresholds on validation: **Balanced** (max F1), **Precision** (lowest threshold with precision ≥ 0.80), **Recall** (highest threshold with recall ≥ 0.80). Thresholds and weights live in the model manifest. A logistic-regression **stacker** is evaluated and adopted only if it improves validation F1 by ≥ 1 point *and* remains explainable in the UI. If a model fails for a unit, weights are re-normalized over the remaining models.

## Alternatives Considered

- Majority vote: ignores confidence; no threshold control.
- Stacking by default: less transparent for FR-MOD-03.
- Single best model only: fails OBJ-3's ensemble goal.

## Consequences

- (+) Transparent: the UI can show each term of the sum.
- (+) Policies are just thresholds: switching needs no re-inference (US-021).
- (−) Weighted averages can underperform stacking slightly; measured and reported honestly.

## Related

[SYSTEM_DESIGN §7.5](../SYSTEM_DESIGN.md), [requirements/SUCCESS_METRICS SM-07/SM-09](../../requirements/SUCCESS_METRICS.md)
