# Model Output Schema: Standard Output of All Detectors

| Field | Value |
|---|---|
| Document ID | CA-08 |
| Version | 1.0 (Draft), schema version **analysis-result v1** |
| Owner | DA-ML (producer) · DA-BE (consumer) |
| Date | 2026-12-16 |
| Machine-readable | `packages/contracts/ml/analysis-result.schema.json` (JSON Schema 2020-12), referenced by `ml.yaml` |
| Related | [INFERENCE_PIPELINE §7](../ml/INFERENCE_PIPELINE.md) · [architecture/API_SPECIFICATION §8](../architecture/API_SPECIFICATION.md) · [API_RESPONSE_FORMAT](../backend/API_RESPONSE_FORMAT.md) · [DATABASE_SCHEMA §6.4, §6.15](../architecture/DATABASE_SCHEMA.md) · [CONFIDENCE_SCORING](CONFIDENCE_SCORING.md) |

Every detector (fast rules, deep rules, CodeBERT, XGBoost, Gradient Boosting, ensemble) reports through the same structures below. The ML service emits them in **snake_case**; the Gateway converts to camelCase and stores them; the public API returns camelCase.

---

## 1. Object Overview

```mermaid
classDiagram
    class AnalysisResult { language; language_confidence; model_set; units[]; findings[]; skipped[]; units_truncated; timings_ms }
    class UnitResult { id; file; name; kind; start_line; end_line; unit_hash; scored; partial; experimental; scores; ensemble; risk; metrics; features_digest }
    class ModelScore { prob_raw; prob_cal; latency_ms; windows; top_window }
    class EnsembleScore { prob; weights_used; thresholds; agreement; agreement_ratio }
    class Finding { source; engine; rule_id; kind; category; cwe; severity; confidence; min_policy; experimental; message; remediation; range; unit_id; fingerprint }
    AnalysisResult "1" --> "*" UnitResult
    AnalysisResult "1" --> "*" Finding
    UnitResult "1" --> "0..3" ModelScore
    UnitResult "1" --> "0..1" EnsembleScore
```

---

## 2. Field Definitions

### 2.1 `ModelScore` (one per model per unit; `null` if the model didn't score the unit)

| Field | Type | Meaning |
|---|---|---|
| `prob_raw` | number [0,1] | Model's uncalibrated probability of class "vulnerable" |
| `prob_cal` | number [0,1] | Calibrated probability (temperature / isotonic); **the number to use** |
| `latency_ms` | number ≥ 0 | Model time for this unit (CodeBERT: share of batched time) |
| `windows` | int ≥ 1 | CodeBERT only: windows scored |
| `top_window` | int ≥ 0 | CodeBERT only: index of the max-probability window (for IG) |

### 2.2 `EnsembleScore` (`null` when no model scored the unit)

| Field | Type | Meaning |
|---|---|---|
| `prob` | number [0,1] | Calibrated weighted average of available models |
| `weights_used` | map model → number | Weights after re-normalization (sum = 1) |
| `thresholds` | `{ balanced, precision, recall }` | From the model set |
| `agreement` | int 0–3 | Models above their own Balanced threshold |
| `agreement_ratio` | number [0,1] | `agreement / available models` |

### 2.3 `UnitResult`

| Field | Type | Meaning |
|---|---|---|
| `id` | string | `u_{start}-{end}` or `{path}:u_{start}-{end}` |
| `file` | string \| null | Path for files; null for snippets |
| `name`, `kind` | string, `function\|method\|module` | Unit identity |
| `start_line`, `end_line` | int ≥ 1 | 1-based inclusive |
| `unit_hash` | hex string | Normalized-token hash ([DATA_PREPROCESSING §6](../ml/DATA_PREPROCESSING.md)) |
| `scored` | bool | False ⇒ `scores` all null; `unscored_reason` set (`TOO_SMALL`, `EMPTY_AFTER_CLEANING`, `WINDOW_BUDGET`, `UNIT_CAP`) |
| `partial` | bool | At least one model missing |
| `experimental` | bool | Python/JS/TS |
| `scores` | `{ codebert, xgboost, gboost }` of `ModelScore \| null` | Per-model outputs |
| `ensemble` | `EnsembleScore \| null` | Combined output |
| `risk` | int 0–100 | ADR-0016, before suppressions |
| `metrics` | `{ loc, sloc, cc, nesting, params, mi }` | [CODE_QUALITY_METRICS §2](CODE_QUALITY_METRICS.md) |
| `features_digest` | string | Hash of the feature row (reuse for SHAP) |

### 2.4 `Finding`

| Field | Type | Required | Meaning |
|---|---|---|---|
| `source` | `rule \| ensemble` | yes | Who produced it (`model` is reserved for single-model findings, not emitted in v1) |
| `engine` | `fast \| semgrep \| bandit \| ensemble` | yes | Concrete engine |
| `rule_id` | string | rules | `{lang}.{slug}` |
| `kind` | `security \| bug \| quality` | yes | [CODE_ANALYSIS_SPECIFICATION §3](CODE_ANALYSIS_SPECIFICATION.md) |
| `category` | enum §4 | yes | Taxonomy category |
| `cwe` | `CWE-n` | no | Rules only |
| `severity` | `low \| medium \| high \| critical` | yes | Rule severity or policy band |
| `confidence` | number [0,1] | yes | Rule precision or `p_ens` ([CONFIDENCE_SCORING](CONFIDENCE_SCORING.md)) |
| `min_policy` | `recall \| balanced \| precision` | ensemble | Strictest policy the finding passes |
| `experimental` | bool | ensemble | Experimental language |
| `message` | string ≤ 300 | yes | Plain language |
| `remediation` | string ≤ 500 | rules | Fix guidance |
| `range` | `{ start_line, start_col, end_line, end_col }` | yes | 1-based lines, 1-based columns (characters) |
| `unit_id` | string | yes | Enclosing unit |
| `fingerprint` | `fp1_…` | yes | ADR-0015 ([INFERENCE_PIPELINE §6.4](../ml/INFERENCE_PIPELINE.md)) |
| `top_features` | `[{ name, label, contribution }]` ≤ 3 | ensemble | XGBoost contributions used in the message |

### 2.5 `AnalysisResult`

| Field | Type | Meaning |
|---|---|---|
| `language`, `language_confidence` | string, number | Detected language |
| `model_set` | string | Version of everything that produced the result |
| `units`, `findings` | arrays | As above |
| `skipped` | `[{ model, reason }]` | Models that failed for the whole request |
| `units_truncated` | bool | Unit cap reached |
| `timings_ms` | map stage → ms | Per stage |

---

## 3. Invariants (validated in tests and by the Gateway's response schema)

| ID | Invariant |
|---|---|
| MO-1 | Every `finding.unit_id` exists in `units` |
| MO-2 | `range` lies within its unit's lines |
| MO-3 | `ensemble.prob` equals `Σ weights_used[m] × scores[m].prob_cal` within 1e-6 |
| MO-4 | `sum(weights_used) = 1` within 1e-9 |
| MO-5 | An ensemble finding exists iff `ensemble.prob ≥ thresholds.recall` (and the unit is scored) |
| MO-6 | `min_policy` is consistent with thresholds: `precision` ⇔ `prob ≥ t_precision`; `balanced` ⇔ `t_balanced ≤ prob < t_precision`; `recall` otherwise |
| MO-7 | Quality findings never affect `risk` ([CODE_QUALITY_METRICS §4](CODE_QUALITY_METRICS.md)) |
| MO-8 | Same input + same `model_set` ⇒ identical output except `latency_ms` and `timings_ms` |

---

## 4. Enumerations

| Enum | Values |
|---|---|
| `category` | `memory-safety`, `injection`, `path-traversal`, `insecure-deserialization`, `crypto-misuse`, `information-exposure`, `resource-management`, `error-handling`, `correctness`, `concurrency`, `maintainability`, `defect-risk` |
| `kind` ← `category` | security: first six + `defect-risk`; bug: `resource-management`, `error-handling`, `correctness`, `concurrency`; quality: `maintainability` |
| `severity` (rank) | `low` 1 · `medium` 2 · `high` 3 · `critical` 4 (`sevRank` in storage) |
| `language` | `c`, `cpp`, `python`, `javascript` (+ `typescript` R2) |

---

## 5. Mapping to Storage and API

| ML field | Stored in | API field (camelCase) |
|---|---|---|
| `UnitResult` | `scan_units` (one document per unit) | `scan.units[]` (`include=models`) |
| `scores[m].prob_cal` | `scan_units.scores[m].prob` | `units[].models[m].prob` (+ `confidence = |2p − 1|`, `label` under the scan's policy) |
| `EnsembleScore` | `scan_units.ensemble` + `scans.ensembleConfig` | `units[].ensemble` (`agreement` rendered as `"3/3"`) |
| `Finding` | `issues` (+ `status`, `suppressed`, `sevRank`) | `issues.items[]` |
| `min_policy` | `issues.minPolicy` | Used by the Gateway to filter by policy; not exposed |
| `model_set` | `scans.modelSet` | `scan.modelSet` |

Derived display fields (`label`, `confidence`, `agreement` string) are computed by the Gateway at read time from stored values, so policy switches need no new inference.

---

## 6. Versioning

The schema is versioned with the ML API (`/v1`, additive changes only). A breaking change creates `analysis-result v2` alongside a new API version ([API_CONTRACTS §7](../architecture/API_CONTRACTS.md)). Fields are added with defaults so stored older scans remain readable.
