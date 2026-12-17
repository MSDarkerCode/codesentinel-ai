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

- Both scripts refuse while the source is `"approved": false` in `sources.yaml` (LIC-1). The owner approves licences in T-HUM-004; then the file lists, the Devign commit revision and the checksums are filled in.
- Each script prints the expected size first. Downloads over 1 GiB, or of unknown size, need `--yes`.
- `--record` stores the hash of files that have no entry yet; it never overwrites an existing checksum. A mismatch deletes the partial file and fails.
- **Limitation:** the Big-Vul authors' release has no revision to pin. Integrity relies on the sha256 recorded at the first approved download, so a later change at the source is detected but not reproducible.
