## Handoff: T-MLD-002 Dedup + split pipeline (normalization, hashing, leakage assertion)
- **From:** DA-ML (session 2026-12-18) → **To:** HU-OWNER (PR review), then DA-ML (T-MLD-003 and later)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-MLD-002-dedup-split-pipeline-normalization-hash-

**Big-Vul deferred (D-013); revisit before T-MLD-004 finishes; S-B ready behind sources.yaml**

### What was done
- `apps/ml/app/pipeline/normalize.py` (+ 21 unit tests): leaf tokens minus comments, identifiers → `ID`, strings → `STR`, numbers → `NUM`, chars → `CHR`; iterative walk; Python `INDENT`/`DEDENT` markers; `unit_hash = sha256(language + "\n" + normalized)`. Built here because no task owned it. For hashing only, never model input.
- `ml-research/data/`: `_schema.py` (typed Parquet readers, fixed columns, size caps, `DataError`), `_digest.py` (digest, 5-gram hashes, own MinHash, 128 permutations, seed 42, `hashlib` only), `_dedup.py` (LSH 32×4 + exact Jaccard ≥ 0.9, exhaustive scan), `_report.py` (public-safety validation), `prepare.py` (`--setup S-A|S-B`, `--check-licences`).
- `sources.yaml`: Devign `approved: true` at the pinned 40-char revision `69bd48c0…`, three resolve URLs; `checksums.json` recorded (21.3 MiB), re-verified from a clean `raw/`.
- `ml-research/pyproject.toml` + `uv.lock`: `pyarrow==26.0.1` (Apache-2.0, released 2026-11-03), `numpy==2.5.5` (permissive, vendored parts beyond the strict allow-list, noted in DEPENDENCIES.md). Research only. pip-audit is not installed locally; it runs in CI `security-fast`.
- Real S-A run committed: `ml-research/data/manifests/data-2026.12.1.json`, `ml-research/reports/data-2026.12.1.md`.
- Acceptance rewritten (owner-approved) to "No Big-Vul training unit duplicates a Devign valid/test unit (asserted, MLT-22); Devign official train-vs-test overlap reported". T-MLS-009 logged. T-SEC-001 handoff annotated (security-fast required check and private vulnerability reporting, verified by the owner 2026-12-18 via gh api). Delivery docs regenerated (139 tasks).
- Docs: DATASET_SPECIFICATION §5.6a (as built), MODEL_TRAINING §3, `ml-research/data/README.md`, DEPENDENCIES.md rows, CHANGELOG.

### Evidence
- Real run, `uv run python data/prepare.py --setup S-A` (about 56 s wall clock; read and digest 45.7 s, overlap report 9.41 s): 27,318 rows read. Splits: train 20,556 (46.32% positive), valid 2,732 (43.45%), test 2,732 (45.94%). Train drops: 782 exact duplicates, 516 label-conflict rows. Flags: 840 partial parses, 0 unparsed, 1,439 unsegmented.
- Devign official-split overlap (reported, not removed): train vs test 335 exact / 377 near rows; train vs valid 374 / 402; valid vs test 29 / 45.
- Reproducibility: re-runs with `PYTHONHASHSEED` 1 and 987654 gave identical `outputs_fingerprint` (`a6461ba9…ccaa`) and `signature_fingerprint` (`a84cdcdd…15ac`). Test `test_dedup_is_identical_across_processes_with_different_pythonhashseed` (subprocesses, seeds 0/1/4242).
- Tests: `ml-research` pytest 81 passed; `apps/ml` 215 passed; ruff and mypy clean.
- 15 mutation checks, all caught: Devign train-vs-test removal (Q1 violation), Big-Vul near/exact-in-Devign and internal-near checks off, label conflicts kept, exact dedup off, leakage exact/near assertions off, checksum / split-size / licence gate off, built-in `hash()` in gram hashes and in MinHash params, report validation off, Big-Vul trivial filter off.
- MLT-20 (checksums), MLT-21 (split sizes), MLT-22 (leakage), MLT-23 (positive-rate drift warnings) covered; public-safety marker tests for manifest/report; hostile-function tests.
- `git status`: nothing under `data/raw`, `interim`, `processed` (git-ignored; 0 tracked).
- `check_ownership.py` and `verify.sh quick/full`: see the PR body (run after this note was written).

### Interfaces produced or changed
- `normalize.normalized_tokens / normalize / unit_hash / hash_unit` in `app.pipeline.normalize`.
- `processed/{setup}/{train,valid,test}.meta.parquet`; manifest `data-YYYY.MM.n.json` and report `data-YYYY.MM.n.md` (keys: counts, overlap, assertions, `outputs_fingerprint`, `signature_fingerprint`, `pipeline.commit`, grammars, minhash, timings).

### Decisions made (and why)
- Q1 (owner): Devign official train-vs-test overlap is reported, not removed (DATASET_SPECIFICATION §5.4 / MLT-22).
- Big-Vul parse filter: drop when byte-coverage of ERROR/MISSING nodes > 0.10 (the metric adopted in T-MLS-002).
- Own MinHash/LSH, all hashes via `hashlib` (never built-in `hash()`), so results do not depend on `PYTHONHASHSEED`.
- Unparsable or unsegmented Devign rows are kept (whole text hashed, flagged), per DATA_PREPROCESSING §8.

### Known issues / limitations
- 1,439 Devign rows are `UNSEGMENTED`, mostly macro-wrapped headers (`FUNC(name)(args)` parses as `parenthesized_declarator` with no name field, so `segment.py` emits no unit). Not changed here; proposed follow-up below.
- S-B is tested on synthetic data only. The Big-Vul CSV column map in `_schema.py` is unverified against the real file. Real-scale S-B timing is unmeasured.
- DATASET_SPECIFICATION §7 feature checks belong to T-MLD-003.
- Open owner item: T-HUM-009 (Atlas custom roles).

### Next steps
1. Owner reviews and squash-merges the PR.
2. T-MLD-003 builds features on `meta.parquet` and `unit_hash`.
3. Before T-MLD-004 finishes: revisit Big-Vul (D-013).

### Watch out for
- Never put code in manifests, reports or logs; `validate_public` enforces it.
- Never use built-in `hash()` in anything that feeds a fingerprint.
- Re-running S-A rewrites the manifest only for a new version; check `git status` for raw/interim/processed before every commit.

### Expected ownership flags (owner-approved)
`docs/architecture/DEPENDENCIES.md` (DA-LEAD) and the regenerated `docs/delivery/**` files.

### Proposed new tasks (out of scope here)
- Logged as T-MLS-010 (DA-ML, S3, S; a dependency of T-MLD-004, so training does not start on the current 5% unsegmented): `segment.py` emits a unit for `parenthesized_declarator` macro-wrapped headers; re-run S-A and report the new UNSEGMENTED count.
- T-MLD-006 scope extended: also report test accuracy/F1 on the clean test subset (test rows with no exact or near copy in train), next to the official full-test numbers.
- `TECH_STACK.md` line 104 is already in T-DOC-003.
