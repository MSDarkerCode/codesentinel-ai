## Handoff: T-MLD-001 Dataset acquisition scripts for Devign (CodeXGLUE) and Big-Vul; licence notes; checksums
- **From:** DA-ML (session 2026-12-17) → **To:** HU-OWNER (T-HUM-004), then DA-ML (T-MLD-002)
- **Status:** done (pending owner PR review). **Real-download evidence is pending T-HUM-004**; see Known issues.
- **Branch / PR:** task/T-MLD-001-dataset-acquisition-scripts-for-devign-c

### What was done
- `ml-research/data/_acquire.py`: shared logic (stdlib only). Licence gate on `sources.yaml` `approved`; revision check for pinned sources; per-file sha256 against `checksums.json`; atomic `.part` then rename; mismatch deletes the file and fails; `--record` stores hash and size only for files with no entry and never overwrites; expected size printed first; over 1 GiB or unknown size needs `--yes`, plus a streaming cap; https-only URLs and plain file names; downloaded content is never parsed or executed.
- `ml-research/data/download_devign.py`, `download_bigvul.py`: thin entry points (`--yes`, `--record`).
- `ml-research/data/sources.yaml` (JSON syntax, valid YAML): `devign` (L-01, pinning `revision`) and `bigvul` (L-02, pinning `sha256`). Both `approved: false`, empty file lists, Devign revision `null`.
- `ml-research/data/checksums.json` (empty), `ml-research/data/.gitignore` (`raw/`, `interim/`, `processed/`, `*.part`), `ml-research/data/README.md`.
- `ml-research/pyproject.toml`: `pythonpath = ["data"]` (pytest) and `mypy_path = "data"` (mypy).
- Tests: `ml-research/tests/unit/test_acquire.py`, `test_download_scripts.py` (30 tests, offline, synthetic bytes).

### Evidence
- `tools/dev/verify.sh full`: passed `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract secrets`; skipped `ml:golden` (no `tests/golden`). `apps/**` unchanged, so no e2e.
- MLT-20 (checksums) proven offline: match, mismatch (no file or `.part` left), verified re-run skips the download, corrupted local file is replaced, `--record` never overwrites.
- `check_ownership.py --task T-MLD-001 --base main`: no violations; reviewers beyond DA-LEAD + owner: none.
- Not run: any real download (LIC-1; owner chose option A).

### Interfaces produced or changed
- `ml-research/data/checksums.json`: `{"schema": 1, "files": {"<source>/<name>": {"sha256", "size"}}}`.
- `ml-research/data/sources.yaml`: `{"sources": {"<id>": {title, licence_id, approved, pinning, revision, files: [{name, url}]}}}`; read by T-MLD-002 / `prepare.py --check-licences` (LIC-3).
- Raw files land in `ml-research/data/raw/<source>/<name>` (git-ignored).

### Decisions made (and why)
- `sources.yaml` uses JSON syntax to avoid a PyYAML dependency; the name follows LIC-3. Switching to block YAML later is a one-line parser change.
- File lists and the Devign commit revision are left empty rather than guessed (AGENTS rule 9); filled when the licence is approved.
- Big-Vul has no revision to pin, so integrity rests on the sha256 recorded at the first approved download. A later change at the source is detected, not reproducible.
- Owner-approved (2026-12-17): option A (gate enforced, offline tests), authors' release for Big-Vul, `data/.gitignore`, 1 GiB `--yes` guard.

### Known issues / limitations
- **Acceptance "Scripts reproduce files with matching checksums" is proven offline only.** The real two-run reproduction waits for T-HUM-004.
- The licence memo `ml-research/LICENCE_MEMO.md` does not exist yet (T-RUL-001 / T-HUM-004).
- Drive-style hosts that need a confirmation token for large files are not handled; the guard would fail the download rather than save an HTML page (the hash check catches it).

### Next steps
1. HU-OWNER (T-HUM-004): approve L-01 and L-02 after the memo.
2. After approval (DA-ML or owner): fill `files` and the Devign 40-char revision in `sources.yaml`, set `approved: true`, run each script with `--record` (add `--yes` if over 1 GiB), run it again from a clean `raw/` to confirm identical hashes, commit `checksums.json`.
3. T-MLD-002 reads `sources.yaml` and `checksums.json`, and checks sizes 21,854 / 2,732 / 2,732 (MLT-21).

### Watch out for
- Run from `ml-research/`: `uv run python data/download_devign.py`.
- Never commit anything under `data/raw/`; `data/.gitignore` and the root `.gitignore` both block it.
- The scripts import `_acquire` as a sibling module, so keep them in `data/`.

### Proposed new tasks (out of scope here)
- Add `ml-research/data` to the mypy path in `tools/dev/verify.sh` (it checks only `tests` and reaches `data/` through imports) · DA-LEAD
- Record real checksums once T-HUM-004 is approved (fill `sources.yaml`, `--record`, commit `checksums.json`) · DA-ML
