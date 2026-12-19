## Handoff: T-MLD-005 CodeBERT fine-tuning script: resumable checkpoints, windowing, class weights, notebook wrapper
- **From:** DA-ML (session 2026-12-19) → **To:** HU-OWNER (PR review, then T-HUM-007 GPU sessions), then DA-ML (T-MLD-006, T-MLD-007)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-MLD-005-codebert-fine-tuning-script-resumable-ch

### What was done
- `apps/ml/app/pipeline/tokenize.py` (shared with serving, pure Python): `model_text(parsed, unit, units)` (DATA_PREPROCESSING §7: comments and Python docstrings removed, nested units replaced by a `...` stub, whitespace collapsed, `None` = `EMPTY_AFTER_CLEANING`) and `windows` / `window_starts` (510 tokens, stride 256, at most 8, last window ends at the final token, `windows_truncated` flag). Tests: `tests/unit/pipeline/test_tokenize.py` (MLT-06, MLT-07).
- `ml-research/data/`:
  - `download_codebert_tokenizer.py`: the 5 tokenizer files of `microsoft/codebert-base` at the pinned revision `3b0952fe…`, through the existing licence gate and `checksums.json` (`sources.yaml` source `codebert_base`, L-03). The 498 MB weights file is not downloaded locally; `sources.yaml` records its URL and sha256 for the notebook.
  - `_tokens.py` and `tokens.py`: the model text of the unit the T-MLD-004 rule picks (`_features.select_unit`, refactored out of `featurize` with no behaviour change), tokenized, `<s>` + first 510 tokens + `</s>` → `processed/S-A/{train,valid}.tokens.arrow`. **The test split is never tokenized.** New data version `data-2026.12.5` (counts only).
  - `upload_bundle.py`: copies exactly the upload set (two token files and the manifest, checked against the fingerprints) to `processed/S-A/upload-data-2026.12.5/`.
- `ml-research/train/codebert.py` (plain PyTorch loop), `_codebert_data.py` (torch-free inputs and bookkeeping), `_metrics.py` (valid scores and `TrainError`, now shared with `trees.py`; no behaviour change).
- `ml-research/notebooks/codebert_finetune.ipynb`: settings first, licence and storage rule in the first cell, GPU stop, clone at a fixed commit, pinned installs, sha256-checked base model, trainer call, results zip.
- Tests: `test_tokens_stage.py` (18), `test_codebert.py` (20), `test_notebook.py` (7).
- Dependencies (`ml-research` only): torch 2.15.0 and transformers 5.27.1, exact; the Linux torch wheel comes from the PyTorch CPU index (`explicit = true`).
- Docs: MODEL_TRAINING §4 as built, DATASET_SPECIFICATION §5.7, DATASET_LICENSES L-03, DEPENDENCIES, `ml-research/data/README.md`, CHANGELOG.

### Evidence
- **Dry run on the real token files** (tiny random model, CPU, clean tree), 8.7 s: `uv run python train/codebert.py --setup S-A --data data/processed/S-A/upload-data-2026.12.5 --data-version data-2026.12.5 --tiny --subset 256 --epochs 1 --out build/cb-dry`.
- **Resume on the real token files:** the same command with `--epochs 2 --checkpoint-every 2 --no-mlflow --threads 1`, once straight and once stopped after step 5 (no save) then rerun. It resumed from `step-0000004-e0-m16`; `best/model.safetensors` and `history.json` are identical to the straight run. Tests prove the same for crashes at steps 5 and 8 (`test_resume_after_a_crash_gives_exactly_the_uninterrupted_run`).
- **Token stage** (`uv run python data/tokens.py --setup S-A`, 23 s):

| Split | Rows in (features kept) | Rows out | Empty after cleaning | Cut to the first window | Tokens p50 / p95 / max |
|---|---|---|---|---|---|
| train | 19,233 | 19,233 | 0 | 6,012 (31.3%) | 299 / 1,880 / 12,103 |
| valid | 2,524 | 2,524 | 0 | 771 (30.5%) | 284 / 1,970 / 8,340 |

- **Mutation checks: 25 of 25 caught.**
  - `tokenize.py`: stride, final window, cap, comments kept, nested unit not stubbed, whitespace not collapsed.
  - Token stage: rows outside the features set, test split tokenized, window off by one, empty rows not counted, other reasons accepted, special ids unchecked.
  - Trainer: resume position lost, RNG not restored, scheduler not restored, epoch order ignores the epoch, no warm-up, labels flipped, test files allowed, config mismatch accepted, patience ignored, best saved as pickle, base weights unchecked, CPU allowed for the base model, fingerprint unchecked.
- `pip-audit` on the `ml-research` export (macOS, `torch==2.15.0` from PyPI): no known vulnerabilities, including torch, transformers, tokenizers, safetensors and huggingface-hub.
- `tools/dev/verify.sh full`: see the PR body (run after this note was written).

### Interfaces produced or changed
- `app.pipeline.tokenize`: `model_text`, `window_starts`, `windows`, `with_special_tokens`, `EMPTY_AFTER_CLEANING`, `CHILD_STUB`, `CLS_ID=0`, `PAD_ID=1`, `SEP_ID=2`, `WINDOW_SIZE=510`, `WINDOW_STRIDE=256`, `MAX_WINDOWS=8`.
- Token file: Arrow IPC with `uid`, `label` (int8), `commit_id`, `input_ids` (list<int32>, with `<s>`/`</s>`), `n_tokens` (int32, the full length). Fingerprint: sha256 over `uid\nlabel\n` + int32 little-endian ids per row, in the manifest under `tokens.fingerprints`.
- `tokenizer.json` (exported from the pinned files; sha256 `ca596321…` in the manifest as `tokens.bpe_json_sha256`). **Serving (T-MLD-007, T-MLS-004) can ship this file and encode with `tokenizers`**: same ids as `transformers` (tested), and no torch in the main image.
- Trainer outputs: `best/` (safetensors + config), `metrics.json`, `history.json`, `valid_pred.parquet`, `stage.json`, `mlruns.zip`.

### Decisions made (and why)
- **Torch never loads next to xgboost.** On macOS the two ship different `libomp` copies; loading torch first and then training xgboost segfaults (reproduced). So the token stage encodes with `tokenizers` on a `tokenizer.json` that `transformers` exports in a child process, and every torch test runs the trainer as a child process. `test_torch_never_loads_in_the_test_process` guards it.
- Plain PyTorch loop (owner-approved), early stopping on valid F1 at 0.5 (the spec's "validation F1"), gradient clipping 1.0 (the `Trainer` default the spec refers to), no weight decay on biases and LayerNorm (the usual BERT setting).
- `codebert.py` and its helpers import only torch, transformers, safetensors, numpy, pyarrow, scikit-learn and MLflow (no `app.pipeline`), so the notebook needs just the clone and five pinned installs.
- Licence L-03: the HF model card states none; the `microsoft/CodeBERT` repository is MIT. Recorded as used under MIT (the plan you approved). You may still want the authors' confirmation; nothing ships before T-HUM-008.
- **History rewrite (owner-approved, 2026-12-19):** gitleaks flagged 4 generic-api-key false positives: public sha256 hashes of the public tokenizer files under manifest keys containing "token". The keys were renamed (`base_source`, `base_revision`, `base_files_digest`, `bpe_json_sha256`) and the regenerated `data-2026.12.5` (same token fingerprints) was folded into the unpushed data commit with `git commit --fixup` + `git rebase --autosquash main`. Nothing had been pushed. `test_the_manifest_has_no_hex_value_under_a_token_like_key` guards it.
- Transitive releases under two days old are held back (`regex<2026.12.19`, `filelock<4.7.0`, `typer<0.29.5`).

### Deviations (owner may override)
- The card says `training/train_codebert.py`; the docs say `ml-research/train/codebert.py`. The docs path is used, as for `trees.py`.
- Test-split tokens are not written by this stage (your rule). T-MLD-006 makes them on the laptop with the same functions when it needs them.

### Known issues / limitations
- **CI:** a cold `uv sync` of `ml-research` in a clean `linux/amd64` container (emulated) went from 22 s on `main` to 32 s, and the uv cache from about 0.85 GB to 1.75 GB. The `ml-research` tests went from about 12 s to about 95 s (the trainer runs as child processes). The PR body reports the real CI job times.
- **pip-audit skips torch on Linux CI:** `uv export` gives `torch==2.15.0+cpu` there, which pip-audit cannot find on PyPI, and the audit gate ignores skipped entries. The same upstream version is audited from the macOS export (clean today). Proposed follow-up for DA-INFRA below.
- The real `pytorch_model.bin` (transformers 5 loads it with `weights_only`) is first loaded in the notebook. Locally only a tiny `.bin` base was tested (`test_a_base_checkpoint_loads_after_its_sha256_is_checked`).
- No GPU here, so the time per epoch is an estimate (below), not a measurement. The trainer prints its own estimate after 50 steps.
- Valid metrics are optimistic (early stopping uses the valid split); the unbiased number is T-MLD-006's single test run. Big-Vul stays deferred (D-013); S-B runs only on synthetic data in tests.
- The excluded-row shift from T-MLD-004 applies here too (same rows): the excluded train rows lean positive (60.7% vs 46.3%).

### Next steps
1. Owner reviews and squash-merges the PR.
2. **T-HUM-007 (owner), step by step:**
   1. On the laptop, after `git switch main && git pull`: `cd ml-research && unset VIRTUAL_ENV && uv run python data/upload_bundle.py --setup S-A`. It prints three files in `data/processed/S-A/upload-data-2026.12.5/`: `train.tokens.arrow` (24.2 MiB), `valid.tokens.arrow` (3.1 MiB) and `data-2026.12.5.json`. **Never upload anything else** (no test file, no raw Devign).
   2. Upload those three files to **private storage only** (Devign C-UDA: computational use only, no redistribution).
      - Colab: Google Drive folder `MyDrive/codesentinel/data/S-A`.
      - Kaggle: a **private** dataset named `codesentinel-tokens-s-a`.
   3. Open `ml-research/notebooks/codebert_finetune.ipynb` in Colab (File → Upload notebook, or open it from GitHub) or Kaggle (Internet on, GPU accelerator).
   4. In the first cell set:
      - `PLATFORM`.
      - `REPO_COMMIT`: the merge commit of this PR on `main`, 40 characters, from `git rev-parse HEAD` after pulling.
      - The pin is `05d7759` (full hash `05d77597d8b3b65f92dde8aebf13fde52a194630`, the T-MLD-005 merge commit on `main`) and is already set in the notebook.
      - `DATA_VERSION = "data-2026.12.5"`.
      - `RUN_NAME`, for example `codebert-sa-lr2e-5`.
      - `LR`: start with 2e-5; the grid is 1e-5, 2e-5, 3e-5, one run name each.
   5. Runtime → Run all. The first cell stops if there is no GPU. Colab asks once to mount Drive. The base model (about 500 MB) downloads once into the checkpoint folder and every file is checked against its pinned sha256.
   6. **Resume:** if the session ends, reopen the notebook and Run all again with the same settings. On Colab it continues from the last checkpoint on Drive (at most 500 steps lost). On Kaggle, save the version, attach its output as a private dataset, and set `RESUME_FROM` to the run folder inside it.
   7. **Expected time (estimate, not measured):**
      - About 20–30 minutes per epoch on a T4: 19,233 rows, about 602 optimizer steps of 4 × 8 rows, almost every batch padded to 512 tokens, plus about 1 minute of validation. Training stops after at most 5 epochs, or earlier when valid F1 stops improving.
      - So about 1–2.5 hours per learning rate. Compare with the estimate the trainer prints after 50 steps.
   8. When it ends, download `RUN_NAME-results.zip` from the checkpoint folder and keep it private. Tell me (non-secret facts only): the run name, the learning rate, the best epoch, the valid F1 and PR-AUC printed at the end, the GPU type, and the measured time per epoch.
3. T-MLD-006 (calibration, thresholds, the single test run) and T-MLD-007 (ONNX export, INT8) consume `best/`.

### Watch out for
- Any change to `tokenize.py`, the unit rule, the tokenizer revision or the feature/token stages changes the inputs: make a new data version and retrain.
- The notebook needs `REPO_COMMIT` set to a commit that contains this code, and the data manifest next to the token files.
- Never move `torch` imports into modules the test process imports (macOS segfault with xgboost).

### Ownership flags actually reported
See the PR body: the result of `python3 tools/delivery/check_ownership.py --task T-MLD-005 --base main` is pasted there.

### Proposed new tasks (out of scope here)
- DA-INFRA: in CI `security-fast`, also audit `ml-research` with the `+cpu` suffix stripped (or audit a non-Linux export), so torch is checked on Linux too.
- DA-ML (T-MLD-007 or T-MLS-004): ship `tokenizer.json` in the bundle and encode with `tokenizers` in serving, keeping torch out of the main ML image (ADR-0017 option b).
