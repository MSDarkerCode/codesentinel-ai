# Model Training Pipeline

| Field | Value |
|---|---|
| Document ID | ML-11 |
| Version | 1.0 (Draft) |
| Owner | DA-ML (pipeline) · Manav Sharma (GPU runs T-HUM-007, approval T-HUM-008) |
| Date | 2026-12-16 |
| Code | `ml-research/` |
| Related | [DATASET_SPECIFICATION](DATASET_SPECIFICATION.md) · [MODEL_EVALUATION](MODEL_EVALUATION.md) (methodology, metrics, gates) · [CODEBERT_SPECIFICATION](CODEBERT_SPECIFICATION.md) · [XGBOOST_SPECIFICATION](XGBOOST_SPECIFICATION.md) · [GRADIENT_BOOSTING_SPECIFICATION](GRADIENT_BOOSTING_SPECIFICATION.md) · [MODEL_REGISTRY](MODEL_REGISTRY.md) |
| Tasks | T-MLD-001 – T-MLD-008, T-HUM-007, T-HUM-008 |

[MODEL_EVALUATION](MODEL_EVALUATION.md) defines *how results are judged*. This document defines *how models are produced*: stages, scripts, inputs/outputs, commands and reproducibility rules.

---

## 1. Pipeline Overview

```mermaid
flowchart LR
    S0[0 Setup] --> S1[1 Data<br/>download + prepare]
    S1 --> S2[2 Tree models<br/>tune + fit]
    S1 --> S3[3 CodeBERT<br/>fine-tune on GPU]
    S3 --> S4[4 Export<br/>ONNX + INT8]
    S2 --> S5[5 Calibrate]
    S4 --> S5
    S5 --> S6[6 Ensemble<br/>weights + thresholds]
    S6 --> S7[7 Freeze<br/>bundle candidate]
    S7 --> S8[8 Test once<br/>benchmark]
    S8 --> S9[9 Gate]
    S9 --> S10[10 Publish<br/>owner approval]
```

| Stage | Script | Input | Output (`build/`) | Where it runs | Time (estimate) |
|---|---|---|---|---|---|
| 1 Data | `data/download_*.py`, `data/prepare.py` | Public datasets | `data/processed/{S-A,S-B}/`, data manifest | Laptop | 30–60 min |
| 2 Trees | `train/trees.py` | Features parquet | `xgboost/`, `gboost/` | Laptop / CI runner | 30–90 min |
| 3 CodeBERT | `notebooks/codebert_finetune.ipynb` or `train/codebert.py` | Tokens arrow | Checkpoint | Free GPU notebook | 2–4 h (S-A) |
| 4 Export | `export/onnx_export.py`, `parity.py`, `quantize.py` | Checkpoint | `codebert/` ONNX FP32 + INT8 | Laptop | 10 min |
| 5 Calibrate | `calibrate/fit.py` | Valid predictions | Calibrators | Laptop | minutes |
| 6 Ensemble | `ensemble/weights.py`, `ensemble/thresholds.py` | Calibrated valid predictions | `ensemble.json` | Laptop | minutes |
| 7 Freeze | `registry/build_bundle.py` | All of the above | `bundle/{model_set}/` + manifest | Laptop | minutes |
| 8 Test | `eval/benchmark.py --final` | Bundle + test split | `reports/benchmark-{model_set}.md/json` | Laptop | 15 min |
| 9 Gate | `eval/gate.py` | Report + previous set | `reports/gate-{model_set}.md` | Laptop | minutes |
| 10 Publish | `registry/publish.py` | Bundle | Release asset ([MODEL_REGISTRY §3](MODEL_REGISTRY.md)) | Owner | minutes |

Times are planning estimates, replaced by measured times in the first run.

---

## 2. Setup and Reproducibility

| Rule | Detail |
|---|---|
| R-1 | `ml-research` has its own `uv.lock`; it depends on `../apps/ml` as a path dependency for pipeline code |
| R-2 | Every run requires a clean git tree (scripts refuse otherwise) and logs the commit, data version, seeds and library versions to MLflow |
| R-3 | Seeds: `42` everywhere (`random`, `numpy`, `torch`, `xgboost`, `sklearn`, Optuna sampler) |
| R-4 | Test split is loaded only by `eval/benchmark.py --final`, which writes a lock file `reports/.test-used-{model_set}`; a second final run for the same model set fails |
| R-5 | All stage outputs carry `stage.json` (inputs with hashes, params, timings) so any artefact can be traced |
| R-6 | MLflow tracking: local file store `ml-research/mlruns/` (git-ignored, backed up with the owner's storage); experiment names `codesentinel/{stage}` |

```bash
cd ml-research
uv sync
export MLFLOW_TRACKING_URI=file:./mlruns
```

---

## 3. Stage 1: Data

```bash
uv run python data/download_devign.py   # verifies checksums.json
uv run python data/download_bigvul.py   # only after the licence is approved (T-HUM-004)
uv run python data/prepare.py --setup S-A
uv run python data/prepare.py --setup S-B
```

Outputs: `data/processed/{setup}/{train,valid,test}.{features.parquet,tokens.arrow,meta.parquet}` (T-MLD-002 writes `meta.parquet`; T-MLD-004 writes `features.parquet` with `uv run python data/features.py --setup S-A`, then a new data version; tokens follow with T-MLD-005), `data/manifests/data-YYYY.MM.n.json`, `reports/data-{version}.md`. Rules: [DATASET_SPECIFICATION §5–§7](DATASET_SPECIFICATION.md).

---

## 4. Stage 3: CodeBERT Fine-Tuning (GPU)

| Step | Action |
|---|---|
| 1 | Owner uploads `processed/{setup}/{train,valid}.tokens.arrow` + data manifest to the notebook's drive (never the test split) |
| 2 | Open `notebooks/codebert_finetune.ipynb`; set `SETUP`, `DATA_VERSION`, `RUN_NAME` |
| 3 | The notebook checks GPU type, installs pinned versions, and resumes from the latest checkpoint if one exists |
| 4 | Trains per [CODEBERT_SPECIFICATION §4](CODEBERT_SPECIFICATION.md); writes `best/` and `trainer_state.json`; exports MLflow run data as a zip |
| 5 | Owner downloads `best/` + MLflow zip into `ml-research/runs/{RUN_NAME}/`; `uv run python train/import_run.py runs/{RUN_NAME}` registers it locally |

Budget plan: S-A first (needed for M1). S-B only if free GPU quota remains; otherwise S-B is trained with a subsample of Big-Vul negatives and the report states it (A-06).

**As built (T-MLD-005).**

| Topic | Detail |
|---|---|
| Tokens | `uv run python data/download_codebert_tokenizer.py --record` (once; the 5 tokenizer files of `microsoft/codebert-base` at the pinned revision, checked against `checksums.json`), then `uv run python data/tokens.py --setup S-A`. It writes `processed/S-A/{train,valid}.tokens.arrow` (uid, label, commit_id, input_ids, n_tokens) and a new data version. The **test split is never tokenized** by this stage |
| Rows | The rows the features stage kept (same unit, T-MLD-004 rule); a row whose model text is empty after cleaning is excluded and counted (`EMPTY_AFTER_CLEANING`). Text: `app.pipeline.tokenize.model_text`, the function serving calls (MLT-07) |
| Tokenizer | `transformers` exports the fast tokenizer to `tokenizer.json` once, in a child process; the stage encodes with `tokenizers`. Torch never loads in the same process as xgboost (their OpenMP runtimes crash together on macOS), so every test that needs torch runs the trainer as a child process |
| Window | Training uses the first window: `<s>` + the first 510 tokens + `</s>`. Windowing for inference is `app.pipeline.tokenize.windows` (MLT-06) |
| Upload set | `uv run python data/upload_bundle.py --setup S-A` copies the two token files and the data manifest (never test) to `processed/S-A/upload-{version}/`, checked against the manifest fingerprints. They go to private storage only (Devign C-UDA) |
| Trainer | `train/codebert.py`, a plain PyTorch loop with the §4 settings: AdamW lr 2e-5, weight decay 0.01 (not on biases and LayerNorm), linear decay with 10% warm-up, batch 8 x 4, gradient norm 1.0, fp16 autocast on CUDA only, seed 42, at most 5 epochs, early stopping on valid F1 at 0.5 with patience 1, `--class-weights none` for S-A (`balanced` = `[1, neg/pos]`) |
| Resume | A checkpoint every 500 optimizer steps and at each epoch end, written atomically (model in safetensors; optimizer, scheduler, scaler, torch RNG states, step, position in the epoch, best F1, early-stop counter in `trainer_state.pt`, loaded with `weights_only=True`). The epoch order is a permutation seeded with `seed + epoch`, so a resumed run is identical to an uninterrupted one (tested). A checkpoint from another configuration is refused |
| Refusals | No GPU for the real base model (unless `--allow-cpu`); a dirty git tree (R-2); a token file that does not match the manifest fingerprint; a `test*` file in the data folder; a base weights file whose sha256 differs from `sources.yaml` |
| Outputs | `best/` (safetensors and config), `metrics.json` (valid metrics, optimistic, with the no-skill baselines), `history.json` (per epoch), `valid_pred.parquet`, `stage.json` (commit, data version, fingerprints, run settings, libraries, device), `mlruns/` and `mlruns.zip`. The time per epoch is estimated after the first 50 steps |
| Notebook | `notebooks/codebert_finetune.ipynb`: settings first (Colab: Google Drive; Kaggle: `/kaggle/input` and `/kaggle/working`), stops without a GPU, clones the repository at a fixed commit, installs the pinned libraries, downloads the base model and checks every file's sha256, runs the trainer (resumes automatically) and zips the results |

---

## 5. Stage 2: Tree Models

```bash
uv run python train/trees.py --model xgboost --setup S-A --trials 50 --out build/xgboost
uv run python train/trees.py --model gboost  --setup S-A --trials 30 --out build/gboost
```

| Item | Rule |
|---|---|
| CV | `StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)` with `groups = commit_id` on the training split |
| Objective | Mean PR-AUC across folds |
| Pruning | Optuna `MedianPruner` after 2 folds |
| Output | Final model, `params.json`, `cv_results.csv`, Optuna study DB (`optuna.db`), valid predictions `valid_pred.parquet` |
| Setups | Run S-A and S-B; the better setup on **validation** F1 is chosen per model and recorded (S-B is deferred with Big-Vul, D-013) |

**As built (T-MLD-004).**

| Topic | Detail |
|---|---|
| Inputs | Only `train` and `valid` features; the loader refuses `test` (EP-1). It checks the FEATURE_SPEC v1 column order, the fingerprint recorded in the data manifest, and that no split has more than 10% excluded rows |
| Pruner | `MedianPruner(n_startup_trials=5, n_warmup_steps=1)`: a fold score is reported after each fold and a trial can be pruned after its second fold |
| Threads | Tuning fits use all cores (`--jobs 0`, XGBoost `hist` is deterministic on CPU; two runs with all cores gave identical outputs). The final fit uses one thread |
| Resume | The study is `optuna.db`; `--trials N` means N finished trials in total, so a rerun continues |
| Early stopping (XGBoost) | PR-AUC (`aucpr`), 50 rounds, on the fold's validation part during tuning and on the valid split in the final fit. `n_trees = best_iteration + 1`; serving predicts with `iteration_range=(0, n_trees)` |
| Valid metrics | Optimistic: early stopping (and later calibration and thresholds) use the valid split. The unbiased number is the single test run of T-MLD-006. `metrics.json` carries this note, the no-skill PR-AUC (the valid positive rate p) and the no-skill F1 `2p/(1+p)` (flag everything), plus MCC and the flagged share at the best-F1 threshold, so a threshold that flags almost every row is visible |
| Tracking | MLflow file store `ml-research/mlruns` through `mlflow-skinny`; the file store needs `MLFLOW_ALLOW_FILE_STORE=true`, which the script sets (MLflow marks the file store as maintenance mode) |
| Refusals | Dirty git tree (R-2), features that do not match the manifest fingerprint, more than 10% excluded rows, any `test` request |
| Files | `model.ubj` or `model.joblib`, `params.json`, `metrics.json`, `importance.json` (gain or impurity), `cv_results.csv`, `optuna.db`, `valid_pred.parquet`, `stage.json` (inputs with hashes, library versions, timings). `calibrator.json`, SHAP importance and `card.md` come with T-MLD-006 and T-MLD-008 |
| scikit-learn | `model.joblib` loads only with the exact scikit-learn version in `stage.json` (1.10.0); serving must pin the same version |

---

## 6. Stages 4–6: Export, Calibrate, Ensemble

```bash
uv run python export/onnx_export.py --ckpt runs/codebert-sa/best --out build/codebert
uv run python export/parity.py   --dir build/codebert
uv run python export/quantize.py --dir build/codebert
uv run python calibrate/fit.py --model codebert --dir build/codebert --split valid
uv run python calibrate/fit.py --model xgboost  --dir build/xgboost  --split valid
uv run python calibrate/fit.py --model gboost   --dir build/gboost   --split valid
uv run python ensemble/weights.py    --models codebert,xgboost,gboost --out build/ensemble.json
uv run python ensemble/thresholds.py --ensemble build/ensemble.json
```

### 6.1 Ensemble weight search

```python
# ensemble/weights.py (sketch): validation split only
grid = [w for w in product(np.round(np.arange(0, 1.01, 0.1), 1), repeat=3) if abs(sum(w) - 1) < 1e-9]  # 66
def best_f1(p, y):                                        # max F1 over thresholds
    prec, rec, thr = precision_recall_curve(y, p); f1 = 2 * prec * rec / (prec + rec + 1e-12)
    i = np.nanargmax(f1[:-1]); return f1[i], thr[i]
scored = [(best_f1(P_cal @ np.array(w), y), w) for w in grid]
# choose max F1; ties within 0.002 → most even weights (min variance)
```

Thresholds (`ensemble/thresholds.py`): Balanced = best-F1 threshold; Precision = lowest threshold with precision ≥ 0.80; Recall = highest threshold with recall ≥ 0.80; record `target_met` ([ML_MODEL_SPECIFICATION §6](ML_MODEL_SPECIFICATION.md)). Stacker trial (E-08) runs here and is adopted only under the ADR-0010 rule.

---

## 7. Stages 7–10: Freeze, Test, Gate, Publish

```bash
uv run python registry/build_bundle.py --model-set 2027.01.0 \
    --codebert build/codebert --xgboost build/xgboost --gboost build/gboost \
    --ensemble build/ensemble.json --rule-pack 2027.01 --out build/bundle
uv run python registry/verify_bundle.py build/bundle/2027.01.0
uv run python eval/benchmark.py --bundle build/bundle/2027.01.0 --final        # test split, once
uv run python eval/gate.py --candidate 2027.01.0 --previous <deployed set or none>
uv run python registry/publish.py --bundle build/bundle/2027.01.0              # owner only
```

The benchmark report format and gates are in [MODEL_EVALUATION §9–§11](MODEL_EVALUATION.md); comparison tables in [MODEL_COMPARISON](MODEL_COMPARISON.md). Publishing requires the owner's approval (T-HUM-008) and follows [MODEL_VERSIONING §4](MODEL_VERSIONING.md).

---

## 8. One-Command Runs (Makefile)

`ml-research/Makefile` wraps the stages; each target is idempotent and skips work whose inputs are unchanged (`stage.json` hashes).

| Target | Runs |
|---|---|
| `make data SETUP=S-A` | Stage 1 |
| `make trees SETUP=S-A` | Stage 2 (both tree models) |
| `make export RUN=codebert-sa` | Stage 4 |
| `make calibrate ensemble` | Stages 5–6 |
| `make bundle MODEL_SET=2027.01.0` | Stage 7 |
| `make benchmark gate MODEL_SET=2027.01.0` | Stages 8–9 |
| `make smoke` | Whole pipeline on a 500-row sample with 2 trials and a tiny CodeBERT stand-in (CI check that scripts still work) |

---

## 9. Failure and Resume

| Failure | Recovery |
|---|---|
| GPU session ends mid-training | Re-open notebook; it resumes from the last checkpoint (≤ 500 steps lost) |
| Optuna interrupted | Study stored in `optuna.db`; rerun continues the study |
| Parity or quantization gate fails | [CODEBERT_SPECIFICATION §5](CODEBERT_SPECIFICATION.md) fallbacks |
| Gate fails | No publish; owner decides (retrain, fallback, or accept with disclosure), recorded in [DECISIONS](../delivery/DECISIONS.md) |

---

## 10. Retraining Policy

A new model set is trained when: the feature spec or rule pack changes; a dataset version changes; an error analysis suggests a fix; or the grammar/tokenizer versions change. Beta feedback (DS-7) is **not** used for training in this project ([DATASET_SPECIFICATION §8](DATASET_SPECIFICATION.md)).
