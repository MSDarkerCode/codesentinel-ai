# Model Registry: Model Sets, Metadata and Storage

| Field | Value |
|---|---|
| Document ID | ML-08 |
| Version | 1.0 (Draft) |
| Owner | DA-ML (bundles) · Manav Sharma (publishing) |
| Date | 2026-12-16 |
| Code | `ml-research/registry/` (build, verify, publish) · `apps/ml/app/models/registry.py` (load) · `packages/contracts/ml/manifest.schema.json` |
| Related | [MODEL_VERSIONING](MODEL_VERSIONING.md) · [MODEL_TRAINING §7](MODEL_TRAINING.md) · [MODEL_SERVING §2](MODEL_SERVING.md) · [API_CONTRACTS C-11](../architecture/API_CONTRACTS.md) · NFR-ML-05 · NFR-ML-07 |

---

## 1. What the Registry Is

A small, file-based registry. The unit of registration is a **model set**: one immutable bundle with all three models, their calibrators, the ensemble configuration, thresholds, feature spec, rule-pack version and reports. There is no separate registry server; the record of truth is:

| Part | Location | Content |
|---|---|---|
| **Bundles** | Model store (§3) | `model-set-{version}.tar.zst` + `.sha256` |
| **Index** | `ml-research/registry/index.json` (committed) | One entry per model set: version, status, hashes, links, dates, approver |
| **Reports** | `ml-research/reports/` (committed) | Benchmark, gate, data report per model set |
| **Experiment history** | MLflow file store (backed up) | Runs that produced each artefact |

---

## 2. Bundle Layout

```
model-set-2027.01.0/
├── manifest.yaml                  # §4, the only file the service reads first
├── features/v1.json  features/api_lists.v1.json
├── rules/pack-2027.01/            # fast rule pack used for rule-signal features (same as served)
├── codebert/1.0.0/                # CODEBERT_SPECIFICATION §9
├── xgboost/1.0.0/                 # XGBOOST_SPECIFICATION §6
├── gboost/1.0.0/                  # GRADIENT_BOOSTING_SPECIFICATION §6
├── ensemble.json                  # weights, thresholds, target_met, method
├── reports/benchmark.json  reports/gate.json  reports/data-manifest.json
├── cards/                         # model cards (copied from each model dir) + set card
└── LICENSES.md                    # base model and dataset licence notes
```

Bundles are **immutable**: a changed file means a new model-set version ([MODEL_VERSIONING](MODEL_VERSIONING.md)).

---

## 3. Storage

| Environment | Store | Access |
|---|---|---|
| Local development | `ml-research/build/bundle/` or fixture models in `apps/ml/tests/models/` | Developer |
| Release | **GitHub Release** on the (private) project repository, tag `model-set-2027.01.0`, asset `model-set-2027.01.0.tar.zst` + `.sha256` | Owner publishes (`gh release create`), CI reads with a read-only token |
| Backup | Owner's personal storage (second copy of each published bundle) | Owner |

GitHub release assets support files far larger than a bundle (~300–700 MB with the FP32 PyTorch checkpoint for IG); if size becomes a problem, the FP32 checkpoint moves to a separate `-explain` asset loaded only by `ml-explain`.

---

## 4. Manifest (`manifest.yaml`)

```yaml
manifest_version: 1
model_set: "2027.01.0"
status: "approved"                      # candidate | approved | deployed | retired (informational; index is authoritative)
created_at: "2027-01-15T10:00:00Z"
approved_by: "owner"                    # set by publish.py after T-HUM-008
pipeline:
  ml_app_commit: "a1b2c3d"              # commit of apps/ml/app/pipeline used in training
  grammars: { c: "…", cpp: "…", python: "…", javascript: "…" }    # exact versions of the four grammar packages (`grammar_versions()`)
  feature_spec: "v1"
  rule_pack: "2027.01"
  risk_formula: "risk-1"
data: { version: "data-2027.01.1", setup: { codebert: "S-A", xgboost: "S-B", gboost: "S-B" }, manifest_sha256: "…" }
languages: ["c", "cpp", "python", "javascript"]
experimental_languages: ["python", "javascript"]       # ML_MODEL_SPECIFICATION §9
models:
  codebert:
    version: "1.0.0"
    format: "onnx-int8"
    files:
      model:     { path: "codebert/1.0.0/model.int8.onnx", sha256: "…", bytes: 0 }
      tokenizer: { path: "codebert/1.0.0/tokenizer/", sha256: "…(tree hash)" }
      pytorch:   { path: "codebert/1.0.0/pytorch/model.safetensors", sha256: "…", explain_only: true }
    params: { max_tokens: 512, stride: 256, max_windows: 8 }
    calibration: { method: "temperature", path: "codebert/1.0.0/temperature.json", sha256: "…" }
  xgboost:
    version: "1.0.0"
    format: "xgboost-ubj"
    library: "xgboost==3.4.*"
    files: { model: { path: "xgboost/1.0.0/model.ubj", sha256: "…", bytes: 0 } }
    params: { best_iteration: 0 }
    calibration: { method: "isotonic", path: "xgboost/1.0.0/calibrator.json", sha256: "…" }
  gboost:
    version: "1.0.0"
    format: "sklearn-joblib"
    library: "scikit-learn==1.10.*"
    files: { model: { path: "gboost/1.0.0/model.joblib", sha256: "…", bytes: 0 } }
    calibration: { method: "isotonic", path: "gboost/1.0.0/calibrator.json", sha256: "…" }
ensemble:
  method: "weighted_average"
  weights: { codebert: null, xgboost: null, gboost: null }            # filled from validation (MODEL_TRAINING §6.1)
  thresholds: { balanced: null, precision: null, recall: null }
  target_met: { precision: null, recall: null }
metrics_ref: "reports/benchmark.json"
```

`null` values above are placeholders in this document; a real manifest MUST have every value filled (the schema rejects nulls in `ensemble`).

---

## 5. Integrity and Loading

| Step | Rule |
|---|---|
| Build | `registry/build_bundle.py` computes sha256 and size of every file, writes the manifest, validates it against `manifest.schema.json`, packs `tar.zst`, writes `.sha256` |
| Image build | Dockerfile downloads the asset for `MODEL_SET`, checks the archive sha256, extracts to `/models` (read-only layer) |
| Startup | `registry.py` validates the manifest schema and `manifest_version`; verifies **every** file hash; checks library pins (`library` fields) against installed versions; checks `pipeline.feature_spec` and `pipeline.rule_pack` match the service build |
| Failure | Any mismatch ⇒ process stays **not ready** (`/readyz` 503 `MODELS_NOT_READY`) and logs the failing check; the previous deployment keeps serving |
| Runtime | Model directory mounted read-only; no reloading at runtime (a new model set = a new deployment) |

---

## 6. Index (`registry/index.json`)

```json
{
  "model_sets": [
    { "version": "2027.01.0", "status": "deployed", "created_at": "…", "approved_at": "…", "deployed_at": "…",
      "archive_sha256": "…", "release": "model-set-2027.01.0", "benchmark": "reports/benchmark-2027.01.0.md",
      "gate": "reports/gate-2027.01.0.md", "decision": "DECISIONS.md#d-0xx", "notes": "First model set (M1)" }
  ]
}
```

Status transitions are performed only by `registry/publish.py` (owner) and recorded with a date ([MODEL_VERSIONING §4](MODEL_VERSIONING.md)).

---

## 7. Metadata Exposed at Runtime

`GET /v1/models` returns a view of the manifest ([architecture/API_SPECIFICATION §8.4](../architecture/API_SPECIFICATION.md)): `model_set`, per-model `version` and `format`, ensemble weights and thresholds, rule-pack version, languages, experimental languages, and headline test metrics from `metrics_ref` (or `null` until measured). Hashes, paths and data details are **not** exposed. The Gateway shows this in the model-outputs view and admin models page.

---

## 8. Commands

| Task | Command |
|---|---|
| Build a bundle | `cd ml-research && uv run python registry/build_bundle.py --model-set 2027.01.0 … --out build/bundle` |
| Verify a bundle | `uv run python registry/verify_bundle.py build/bundle/2027.01.0` |
| List model sets | `uv run python registry/list.py` (reads `index.json`) |
| Publish (owner) | `uv run python registry/publish.py --bundle build/bundle/2027.01.0` → creates the GitHub release via `gh release create model-set-2027.01.0 …` and updates `index.json` |
| Download for local serving | `gh release download model-set-2027.01.0 -D /tmp/ms && tar --zstd -xf /tmp/ms/*.tar.zst -C ./models` |
| Check what a running service loaded | `curl -s -H "Authorization: Bearer $TOKEN" localhost:8000/v1/models` |
