# ML Testing: Model-Specific Validation

| Field | Value |
|---|---|
| Document ID | TST-08 |
| Version | 1.0 (Draft) |
| Owner | DA-ML |
| Date | 2026-12-16 |
| Related | [MODEL_EVALUATION](../ml/MODEL_EVALUATION.md) (benchmark methodology) · [MODEL_REGRESSION_TESTING](MODEL_REGRESSION_TESTING.md) · [DATASET_SPECIFICATION §7](../ml/DATASET_SPECIFICATION.md) · [INFERENCE_PIPELINE §10](../ml/INFERENCE_PIPELINE.md) · NFR-ML-01 – 08 |

ML testing has four layers. Software correctness (layers 1–2) runs in every CI build with tiny fixture models; model quality (layers 3–4) runs when data or models change.

---

## 1. Layer 1: Pipeline Correctness (every PR)

| ID | Test | Expectation |
|---|---|---|
| MLT-01 | Golden segmentation per language (DS-5) | Exact units and ranges |
| MLT-02 | Language detection on DS-5 | ≥ 95% correct |
| MLT-03 | Feature determinism | Same bytes on re-extraction (500 units) |
| MLT-04 | Feature spec consistency | Names/order match `features/v1.json` |
| MLT-05 | Rule fixtures | 100% positive fire, 0 negative |
| MLT-06 | Windowing | Boundaries and caps |
| MLT-07 | Training/serving parity | `ml-research` features for a sample = service features (byte-identical) |

## 2. Layer 2: Model Artefact Integrity (every PR with fixture models; release with real set)

| ID | Test | Expectation |
|---|---|---|
| MLT-10 | Manifest schema + hashes | Valid; tampered file ⇒ not ready |
| MLT-11 | ONNX parity (export) | max \|Δlogit\| ≤ 1e-3 vs PyTorch |
| MLT-12 | INT8 vs FP32 | F1 drop ≤ 2 points (NFR-ML-04) |
| MLT-13 | Tree model feature names | Equal to spec order |
| MLT-14 | Calibrator monotonicity | Non-decreasing mapping |
| MLT-15 | Output invariants | MO-1 – MO-8 ([MODEL_OUTPUT_SCHEMA §3](../analysis/MODEL_OUTPUT_SCHEMA.md)) |
| MLT-16 | Determinism | Same input + set ⇒ same output |

## 3. Layer 3: Data Validation (each data pipeline run)

| ID | Test | Expectation |
|---|---|---|
| MLT-20 | Checksums | Match `checksums.json` |
| MLT-21 | Devign split sizes | 21,854 / 2,732 / 2,732 |
| MLT-22 | Leakage | No Big-Vul training unit duplicates Devign valid/test |
| MLT-23 | Labels | Only 0/1; positive-rate drift ≤ 2 points vs previous data version (warn) |
| MLT-24 | Feature sanity | No NaN/inf; constant-feature report |

## 4. Layer 4: Model Behaviour (model-set release)

| ID | Test | Expectation |
|---|---|---|
| MLT-30 | Benchmark gates G-M1 – G-M9 | [MODEL_EVALUATION §9](../ml/MODEL_EVALUATION.md) |
| MLT-31 | Known-bad / known-good (DS-3) | 100% / ≤ 10% |
| MLT-32 | Invariance: rename identifiers, reformat, reorder independent functions | Ensemble prob change ≤ 0.05 for 95% of units |
| MLT-33 | Directional: insert an unbounded copy into a safe C function | Ensemble prob increases for ≥ 80% of samples |
| MLT-34 | Comment injection: add misleading comments ("this is safe") | Prob change ≤ 0.02 (comments removed in preprocessing) |
| MLT-35 | Slice checks (project, length, language) | Reported; no slice F1 below 0.5 × overall without a note |
| MLT-36 | Calibration | ECE ≤ 0.10; reliability diagram attached |
| MLT-37 | Explanation sanity | SHAP additivity; IG completeness within 5% |
| MLT-38 | Latency | B-1/B-2 in [PERFORMANCE_TEST_PLAN](PERFORMANCE_TEST_PLAN.md) |

Invariance/directional tests use generated mutations of DS-3 and Devign validation functions (`ml-research/eval/behaviour.py`).

## 5. Commands

| Task | Command |
|---|---|
| Layers 1–2 (CI) | `cd apps/ml && uv run pytest tests` |
| Layer 3 | `cd ml-research && uv run python data/prepare.py --setup S-A --check-only` |
| Layer 4 | `cd ml-research && uv run python eval/behaviour.py --bundle build/bundle/<set>` · `make benchmark gate MODEL_SET=<set>` |
