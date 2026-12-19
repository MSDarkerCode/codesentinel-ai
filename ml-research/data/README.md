# ml-research/data: dataset acquisition

Raw third-party data is never committed (LIC-2, C-BUS-04): `raw/`, `interim/` and `processed/` are git-ignored by `data/.gitignore`. Only scripts, `sources.yaml`, `checksums.json` and manifests are committed. See [DATASET_SPECIFICATION §5.1](../../docs/ml/DATASET_SPECIFICATION.md) and [DATASET_LICENSES](../../docs/ml/DATASET_LICENSES.md).

| File | Purpose |
|---|---|
| `download_devign.py` | Devign (CodeXGLUE) from a pinned Hugging Face commit revision |
| `download_bigvul.py` | Big-Vul from the authors' release |
| `_acquire.py` | Shared gate, size guard, streaming sha256 verification |
| `sources.yaml` | Allowed sources: licence ID, `approved` flag, pinning, file list (JSON syntax, which is valid YAML) |
| `checksums.json` | Recorded sha256 and size per file |

## Run (from `ml-research/`)

```
uv run python data/download_devign.py          # verify against checksums.json
uv run python data/download_devign.py --record # first approved download only: store the hashes
uv run python data/download_bigvul.py
```

- Both scripts refuse while the source is `"approved": false` in `sources.yaml` (LIC-1). Devign (L-01) is approved at the pinned Hugging Face revision with recorded checksums. Big-Vul (L-02) stays unapproved (D-013, LIC-6).
- Each script prints the expected size first. Downloads over 1 GiB, or of unknown size, need `--yes`.
- `--record` stores the hash of files that have no entry yet; it never overwrites an existing checksum. A mismatch deletes the partial file and fails.
- **Limitation:** the Big-Vul authors' release has no revision to pin. Integrity relies on the sha256 recorded at the first approved download, so a later change at the source is detected but not reproducible.

## Dedup and split (T-MLD-002)

```
uv run python data/prepare.py --setup S-A                   # Devign only (the comparable setup)
uv run python data/prepare.py --setup S-A --check-licences  # gate only
uv run python data/prepare.py --setup S-B                   # refused until Big-Vul is approved
```

Verifies checksums, digests every function with the shared pipeline, drops label conflicts and exact duplicates from the Devign training split, reports (does not remove) the Devign official-split overlap, and for S-B removes Big-Vul functions that match Devign or each other, then asserts that no Big-Vul training unit duplicates a Devign valid or test unit (MLT-22).

| Output | Where | Committed |
|---|---|---|
| Split meta files | `processed/{setup}/{train,valid,test}.meta.parquet` | No (git-ignored) |
| Manifest | `manifests/data-YYYY.MM.n.json` | Yes: counts, rates, hashes, versions, timings only |
| Report | `../reports/data-YYYY.MM.n.md` | Yes: same rule |

`git status` must show nothing under `raw/`, `interim/` or `processed/` before any commit. The manifest and report writers refuse code-like values.

## Features and tokens (T-MLD-004, T-MLD-005)

```
uv run python data/features.py --setup S-A                  # FEATURE_SPEC v1 matrices, new data version
uv run python data/download_codebert_tokenizer.py --record  # once: 5 tokenizer files, pinned revision
uv run python data/tokens.py --setup S-A                    # CodeBERT tokens (train, valid), new data version
uv run python data/upload_bundle.py --setup S-A             # the files for the GPU notebook (never test)
```

| Output | Where | Committed |
|---|---|---|
| Feature matrices and excluded uids | `processed/{setup}/{split}.features.parquet`, `{split}.excluded.parquet` | No (git-ignored) |
| Token files (train and valid only) | `processed/{setup}/{train,valid}.tokens.arrow` | No (git-ignored) |
| Upload set | `processed/{setup}/upload-{version}/`: the two token files and the manifest | No. Private storage only (Devign C-UDA) |
| Tokenizer files and `tokenizer.json` | `raw/codebert_base/` | No (git-ignored) |
