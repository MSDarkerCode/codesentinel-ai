# Inference Pipeline: From Code to Findings

| Field | Value |
|---|---|
| Document ID | ML-14 |
| Version | 1.0 (Draft) |
| Owner | DA-ML |
| Date | 2026-12-16 |
| Code | `apps/ml/app/pipeline/`, `app/models/`, `app/findings/` |
| Related | [MODEL_SERVING](MODEL_SERVING.md) · [DATA_PREPROCESSING](DATA_PREPROCESSING.md) · [FEATURE_ENGINEERING](FEATURE_ENGINEERING.md) · [ML_MODEL_SPECIFICATION §6–§7](ML_MODEL_SPECIFICATION.md) · [BUSINESS_LOGIC §1](../backend/BUSINESS_LOGIC.md) (what the Gateway does with the result) · [ADR-0015](../architecture/ADR/0015-issue-fingerprints.md) · [ADR-0016](../architecture/ADR/0016-risk-score-formula.md) |

This is the step-by-step prediction workflow inside one `/v1/analyze` call. `/v1/analyze/batch` runs the same steps per file with shared batching (§8).

---

## 1. Overview and Budgets

```mermaid
flowchart TB
    A[1 Validate + sanitize] --> B[2 Detect language]
    B --> C[3 Parse + segment]
    C --> D[4 Fast rules]
    D --> E[5 Features]
    C --> F[6 Tokenize + windows]
    E --> G[7a XGBoost + GB]
    F --> H[7b CodeBERT ONNX]
    G --> I[8 Calibrate]
    H --> I
    I --> J[9 Ensemble + agreement]
    J --> K[10 Risk]
    D --> K
    J --> L[11 Findings + fingerprints]
    D --> L
    K --> M[12 Response]
    L --> M
```

| # | Step | Module | p95 budget (typical snippet: ≤ 200 lines, ≤ 10 units) † |
|---|---|---|---|
| 1 | Validate + sanitize | `core/limits.py`, `pipeline/sanitize.py` | < 1 ms |
| 2 | Detect language | `pipeline/detect.py` | 10 ms |
| 3 | Parse + segment | `pipeline/parse.py`, `segment.py` | 20 ms |
| 4 | Fast rules | `pipeline/rules/fast.py` | 30 ms |
| 5 | Features | `pipeline/features.py` | 20 ms |
| 6 | Tokenize + windows | `pipeline/tokenize.py` | 10 ms |
| 7a | Tree models (vectorized) | `models/xgb.py`, `gbm.py` | 5 ms |
| 7b | CodeBERT (batched windows) | `models/codebert_onnx.py` | ≤ 250 ms per window (NFR-PERF-03) |
| 8–10 | Calibrate, ensemble, risk | `models/calibrate.py`, `ensemble.py`, `risk.py` | < 5 ms |
| 11 | Findings + fingerprints | `findings/*` | < 5 ms |
| — | **Total ML time** | | ≈ 0.4–1.5 s for a typical snippet, within the 3 s end-to-end target (NFR-PERF-01) |

Each step records its duration in `timings_ms` and a trace span.

---

## 2. Steps 1–3: Input to Units

Per [DATA_PREPROCESSING](DATA_PREPROCESSING.md): sanitize (BOM, CRLF, NUL), detect (`language`, `language_confidence` or `UNSUPPORTED_LANGUAGE` / `LANGUAGE_AMBIGUOUS`), parse with timeout, segment into units, compute `unit_hash`. Units smaller than 2 statements are kept for rules but not model-scored.

---

## 3. Step 4: Fast Rules

| Item | Rule |
|---|---|
| Engine | tree-sitter queries compiled at startup from the rule pack ([ADR-0012](../architecture/ADR/0012-static-analysis-engine.md)) |
| Packs | `rule_packs` from the request, else the core pack for the language |
| Output per hit | `rule_id`, `cwe`, `category`, `severity`, `confidence`, `message`, `remediation`, `range`, `anchor_node` |
| Attach | Each hit is attached to the innermost unit containing its range (or `<module>`) |
| Async-only engines | Semgrep and Bandit run only for `engine: "full"` batches; their hits are findings but never features |

---

## 4. Steps 5–6: Model Inputs

- **Features:** `X = features.extract(units_to_score)` → `float32 (n, 49)` ([FEATURE_ENGINEERING §4](FEATURE_ENGINEERING.md)); `features_digest` per row.
- **Tokens:** model text → token IDs → windows (≤ 8 per unit, ≤ 128 per request) ([CODEBERT_SPECIFICATION §3](CODEBERT_SPECIFICATION.md)).

---

## 5. Steps 7–9: Scores, Calibration, Ensemble

```python
# app/models/ensemble.py (sketch)
p_raw = {
  "xgboost":  xgb.predict(X),                                   # (n,)
  "gboost":   gbm.predict(X),
  "codebert": codebert.unit_probs(windows, unit_index),         # max over each unit's windows
}
p_cal = {m: calibrators[m](p) for m, p in p_raw.items() if p is not None}

def ensemble(p_cal_unit: dict[str, float | None], w: dict[str, float]) -> tuple[float, dict[str, float]]:
    avail = {m: wt for m, wt in w.items() if p_cal_unit.get(m) is not None}
    if not avail:
        return None, {}                                         # rules-only unit
    z = sum(avail.values())
    used = {m: wt / z for m, wt in avail.items()}               # re-normalized weights
    return sum(used[m] * p_cal_unit[m] for m in used), used
```

| Item | Rule |
|---|---|
| Per-model thresholds | Each model also has its own Balanced threshold (from validation) used only for **agreement** |
| Agreement | `agree = count(p_cal,m ≥ t_m)` over available models (0–3); `agreement_ratio = agree / available` |
| Partial units | If any model is missing for a unit ⇒ `partial: true`, re-normalized `weights_used` returned |
| All models missing | Unit has `ensemble: null`; risk from rules only |
| Request-level failure | A model failing for the whole request is listed in `skipped: [{ model, reason }]` |

---

## 6. Steps 10–11: Risk and Findings

### 6.1 Risk (ADR-0016)

```
s_max(u)  = max weight of rule hits in u, excluding kind = quality   (critical .95, high .80, medium .50, low .20; 0 if none)
risk_u    = round(100 × max(p_ens(u) or 0, s_max(u)))
risk_file = round(0.6 × LOC-weighted mean(risk_u) + 0.4 × max(risk_u))
```

The ML service computes risk **without** suppressions; the Gateway recomputes after removing suppressed and false-positive findings (BR-1.7).

### 6.2 Findings

| Source | Created when | Key fields |
|---|---|---|
| `rule` | Every fast-rule hit (and Semgrep/Bandit hits on `engine: full`) | Rule metadata, exact range |
| `ensemble` (candidate) | `p_ens ≥ t_recall` for a model-scored unit | `min_policy` = strictest policy passed (`precision` if ≥ t_precision, else `balanced` if ≥ t_balanced, else `recall`); severity high/medium/low accordingly; `confidence = p_ens`; range = unit; `category` from the top positive XGBoost contribution group, else `defect-risk`; message lists the top 3 features by display label |

The Gateway keeps only candidates whose `min_policy` passes the user's active policy ([BUSINESS_LOGIC BR-1.7](../backend/BUSINESS_LOGIC.md)), so policy switches never need a new inference. For experimental languages (Python, JavaScript) candidates are still emitted with `experimental: true`; the Gateway applies OQ-29.

### 6.3 Dedupe

Rule findings with the same `rule_id` and overlapping range in the same unit merge into one (highest severity, combined range). Different rules on the same line stay separate. Ensemble findings are one per unit.

### 6.4 Fingerprints (ADR-0015)

```
fingerprint = "fp1_" + base32(sha256(fp_category ‖ source_key ‖ unit_shape ‖ anchor))[:26]
  rule findings:     fp_category = category, source_key = rule_id, anchor = abstracted tokens of the matched node
  ensemble findings: fp_category = "defect-risk" (fixed), source_key = "model", anchor = ""
  unit_shape = abstracted token sequence of the enclosing unit (DATA_PREPROCESSING §6)
```

Ensemble findings use a **fixed** `fp_category` (not the displayed category) so that a user's suppression survives model-set changes that alter the top contributing feature. Line numbers and paths are excluded, so moves and renames keep fingerprints.

---

## 7. Step 12: Response Assembly

```json
{
  "language": "c", "language_confidence": 0.98, "model_set": "2027.01.0",
  "units": [{
    "id": "u_1-5", "name": "copy", "kind": "function", "start_line": 1, "end_line": 5, "unit_hash": "…",
    "scored": true, "partial": false,
    "scores": { "codebert": { "prob_raw": 0.91, "prob_cal": 0.88, "latency_ms": 41, "windows": 1, "top_window": 0 },
                "xgboost":  { "prob_raw": 0.83, "prob_cal": 0.79, "latency_ms": 2 },
                "gboost":   { "prob_raw": 0.77, "prob_cal": 0.74, "latency_ms": 3 } },
    "ensemble": { "prob": 0.83, "weights_used": { "codebert": 0.5, "xgboost": 0.3, "gboost": 0.2 },
                  "thresholds": { "balanced": 0.47, "precision": 0.66, "recall": 0.31 },
                  "agreement": 3, "agreement_ratio": 1.0 },
    "risk": 83, "features_digest": "…", "experimental": false
  }],
  "findings": [ { "source": "rule", "rule_id": "c.unsafe-strcpy", "…": "…" },
                { "source": "ensemble", "min_policy": "precision", "severity": "high", "category": "memory-safety",
                  "confidence": 0.83, "unit_id": "u_1-5", "fingerprint": "fp1_…", "…": "…" } ],
  "skipped": [], "units_truncated": false,
  "timings_ms": { "detect": 3, "parse": 6, "rules": 12, "features": 4, "trees": 2, "codebert": 41, "post": 2, "total": 72 }
}
```

The numbers in this example are **illustrative only** (adapted from the contract example in [architecture/API_SPECIFICATION §8.1](../architecture/API_SPECIFICATION.md)); real thresholds and weights come from the deployed manifest.

---

## 8. Batch Mode (`/v1/analyze/batch`)

| Difference | Detail |
|---|---|
| Inputs | Up to 64 units across files; each file processed through steps 1–6 independently |
| Shared batching | Feature rows of all files go into one tree-model call; windows of all files into shared CodeBERT batches (sorted by length) |
| Per-file errors | `PARSE_ERROR`, `UNSUPPORTED_LANGUAGE`, `MINIFIED`, `BINARY_OR_ENCODING` become `files[i].error`; the batch continues |
| Full engine | `engine: "full"` adds Semgrep/Bandit on the batch's files in a sandboxed subprocess (async path only) |
| Output | `{ files: [ { path, language, units, findings, error? } ], model_set, timings_ms }` |

---

## 9. Related Flows

| Endpoint | Pipeline |
|---|---|
| `/v1/segment` | Steps 1–3 only; returns units with ranges and `unit_hash` (no scores) |
| `/v1/explain` | Steps 1–6 for the given unit, then SHAP (trees) and IG (CodeBERT, top window) |
| `/v1/verify-patch` | Steps 1–11 on the original and patched unit; compare per [TOOL_DEFINITIONS](../ai/TOOL_DEFINITIONS.md) checks (parses, same unit, target resolved, no new serious findings, banned constructs, diff size) |

---

## 10. Determinism and Testing

| Property | How it is checked |
|---|---|
| Same input + same model set ⇒ identical response (except `latency_ms`, `timings_ms`) | Golden tests: `uv run pytest tests/golden -k analyze` |
| Re-normalized ensemble when a model is removed | `uv run pytest tests/unit/models/test_ensemble.py` |
| Fingerprint stability (rename, move, reformat) | `uv run pytest tests/unit/findings/test_fingerprint.py` |
| Risk formula | `uv run pytest tests/unit/models/test_risk.py` |
| End-to-end budget on target host | `uv run python bench/bench_inference.py --pipeline --n 200` |
| Contract | `uv run pytest tests/contract` |
