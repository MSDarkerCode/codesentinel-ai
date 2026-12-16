# ADR-0016: Risk score formula (0–100)

| Field | Value |
|---|---|
| Status | **Proposed** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | OQ-11, FR-ML-09 |

## Context

Users need one understandable number per unit, file and scan that combines model probability and rule severity.

## Decision

**Unit:** `risk_u = round(100 × max(p_ens, s_max))` where `p_ens` = calibrated ensemble probability and `s_max` = weight of the worst non-suppressed rule finding in the unit (critical 0.95, high 0.80, medium 0.50, low 0.20; 0 if none). **File:** `risk_f = round(0.6 × mean_LOC_weighted(risk_u) + 0.4 × max(risk_u))`. **Scan:** the same formula over files (snippets: over units). Suppressed and false-positive findings are excluded. Bands: 0–24 Low, 25–49 Moderate, 50–74 High, 75–100 Critical. The formula version is stored with the model set.

## Alternatives Considered

- Mean only: one very risky function gets averaged away.
- Max only: every non-trivial repo looks critical.
- Learned risk regressor: no ground truth for 'risk'.

## Consequences

- (+) Explainable in one sentence; sensitive to hot spots without saturating.
- (−) Weights are judgement calls, revisited after beta feedback.

## Related

[DESIGN_SYSTEM §2.6](../DESIGN_SYSTEM.md), [SYSTEM_DESIGN §2.2](../SYSTEM_DESIGN.md)
