## Handoff: T-MLD-003 Feature extractor v1 (FEATURE_SPEC), shared by training and service
- **From:** DA-ML (session 2026-12-18) → **To:** HU-OWNER (PR review), then DA-ML (T-MLS-003, T-MLS-010, T-MLD-004)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-MLD-003-feature-extractor-v1-feature-spec-shared

### What was done
- `apps/ml/app/pipeline/features/` (a package, not `features.py` plus a folder, because both cannot coexist): `__init__.py` (`extract`, `digest`, `FEATURE_SPEC`, `load_spec`, `validate_spec`, `contexts_for`, `whole_text_context`, `FeatureError`, CLI `main`), `__main__.py`, `_view.py` (`UnitContext`, `RuleHit`, the single pre-order walk `UnitView`), `_tables.py` (per-language node tables), `_ast.py`, `_api.py`, extractors `size.py`, `complexity.py`, `control.py`, `memory.py`, `risky_api.py`, `lexical.py`, `rule_signal.py`, `language.py`, `bench.py`, data files `v1.json` (49 features, order, languages, labels ≤ 40 chars) and `api_lists.v1.json`.
- `numpy==2.5.5` added to `apps/ml` (`pyproject.toml`, `uv.lock`); `ml-research/uv.lock` follows (editable path dependency).
- Tests: `apps/ml/tests/unit/features/` (96 tests), `apps/ml/tests/golden/test_features_golden.py` + `tests/golden/features/digests.json`.
- Docs: `docs/ml/FEATURE_ENGINEERING.md` (header paths, rows 7 and §3 complexity text, new §3.2 "As built", §4 and §8 notes), CHANGELOG.
- Owner-approved `tasks_data.py` edits (first commit): T-MLS-003 is a dependency of T-MLD-004; T-MLD-004's scope starts with writing `processed/{setup}/{split}.features.parquet` via `extract()` and the MLT-07 parity test. Delivery docs regenerated; the critical path is unchanged (17 tasks, 102 h). T-HUM-004 is done.

### Evidence
- `tools/dev/verify.sh full`: passed `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract ml:golden secrets`; `e2e`: see the PR body (no e2e harness yet).
- Acceptance "Deterministic": MLT-03 `test_mlt_03_five_hundred_units_re_extract_to_identical_bytes` (500 units, fresh parses), FI-2 order and neighbour independence, golden files re-extract to identical bytes, digests pinned for the 40 segmentation files (58 units; the digests were not reviewed value by value, the hand-computed unit tests are the check on values).
- Acceptance "Unit tests per feature group": one test file per group (`test_size`, `test_complexity`, `test_control`, `test_memory`, `test_risky_api`, `test_lexical`, `test_rule_signal` incl. language one-hot), values computed by hand before running; all matched except two of my own expectations (a Halstead case I had wrong, float32 rounding in comparisons). `test_spec.py` covers MLT-04 and FI-1 (renamed, reordered, extra and missing columns fail validation). MLT-24: all values finite on the 500 units.
- 17 mutation checks, all caught: logical operators ignored, else-if adds a level, `sloc` counts comment rows, every return early, stored result always unchecked, update expressions not pointer arithmetic, index never checked, `shell=True` not required, `SafeLoader` not excluded, 100 not magic, quality hits counted, language mask off (first missed, then a JavaScript test added), strings not atomic tokens, deadline between extractors removed, non-finite check removed, recursion ignores the name, delimiters counted as Halstead operators.
- Hostile input (`test_hostile.py`): 1,000 nested `if`, a 3,000-term expression, 1,500 nested subscripts, 100 nested Python blocks: no `RecursionError`. Deadline tests: expired budget between extractors, and inside the walk on a unit of more than 1,024 nodes. Marker test: no code in exceptions, `details` or captured logs; the slow-unit log holds the unit hash, language and seconds only (FI-3).
- Speed (FE-4), `uv run python -m app.pipeline.features.bench` on this laptop, not the 2-vCPU target: small function p95 0.14–0.17 ms; 200-line unit p95 2.86–3.26 ms. Not a quality metric.
- ML image: 238.4 MB before, 325.0 MB after (numpy and numpy.libs about 64 MB); NFR-PORT-05 allows 2.5 GB. The image runs `python -m app.pipeline.features`.
- `check_ownership.py --task T-MLD-003 --base main`: flags `docs/delivery/TASK_DEPENDENCIES.md` only (DA-LEAD, regenerated). `DEPENDENCIES.md` is not edited.

### Interfaces produced or changed
- `extract(units: Sequence[UnitContext], *, deadline=None, clock=...) -> float32 (n, 49)` in `v1.json` order; `digest(row) -> 16 hex`; `contexts_for(prepared, rule_hits=(), scored_only=True)`; `whole_text_context(parsed, rule_hits=())`; `UnitContext(parsed, start_byte, end_byte, name, kind, rule_hits)`; `RuleHit(severity, kind, start_byte, end_byte)` (kinds `security`, `bug`, `quality`; only the first two count).
- Errors: `PipelineError("PARSE_ERROR", "TIMEOUT", stage="features")` on an overrun (T-MLS-005 maps it); `FeatureError` (`NON_FINITE`, `SPEC_MISMATCH`) is an internal 500.
- `v1.json` `index` is the 1-based row of FEATURE_ENGINEERING §2; the matrix column is `index - 1`.

### Decisions made (and why)
- Owner: no lizard; cyclomatic and nesting from the tree-sitter tree, one table per language, one definition for every unit. DEPENDENCIES.md still lists lizard and radon but v1 uses neither (for T-DOC-003; not edited here).
- Owner: rule-signal features read `UnitContext.rule_hits`; the training matrix is built only after T-MLS-003 (Q1 a). The parquet stage and MLT-07 parity are T-MLD-004's first step (Q2 a).
- `v1.json` and `api_lists.v1.json` live inside the package; T-MLD-008 copies them into the model bundle.
- The spec left several definitions open; they are fixed in FEATURE_ENGINEERING §3.2 (rows 17, 22, 26, Halstead operators and operands, statements, tokens). **v1 is frozen at merge**; any change is v2.
- `api_lists.v1.json` gained `format_arg_index` and `file_open`, which §3.1 lacked.
- Row 22 reads at most 256 nodes of an index or condition and climbs at most 64 enclosing nodes (keeps nested input linear). `Node.parent` is O(depth) in tree-sitter, so extractors climb the walk's own parent index list.
- Module units start after the imports (segmentation behaviour), so `loc` of a module unit excludes them.

### Known issues / limitations
- Rows 42–45 are zero everywhere until T-MLS-003; training must not run before it.
- C/C++ data are the only training data (ADR-0025); Python and JS rows are mostly zero in training, so those predictions stay out-of-distribution.
- 1,439 Devign rows are unsegmented (whole text as a module unit); T-MLS-010 reduces that before T-MLD-004.
- Heuristics are name-based, no data flow: `child_process` aliases, `cp.exec`, and `obj.method` receivers other than the listed names are not matched.
- `is_recursive` counts `other.f()` inside `f` (callee last name only).
- The distribution checks of FEATURE_ENGINEERING §5 (constant features, correlation, drift) belong to the data report (T-MLD-004).

### Next steps
1. Owner reviews and squash-merges the PR.
2. (T-MLD-004 scope, owner-approved) Feature-extraction failures (TIMEOUT, PAYLOAD_TOO_LARGE, PARSE_ERROR) are counted per split and source in the data report; no row is dropped silently.
3. T-MLS-010 (macro-wrapped headers), T-MLS-003 (fast rules, produces the `RuleHit`s), then T-MLD-004 (first step: `features.parquet` and the MLT-07 parity test).
4. T-DOC-003: lizard/radon rows in DEPENDENCIES.md.

### Watch out for
- Never edit a table, list or the column order without a v2 plan; the golden digests will fail, and updating them needs a reason in the commit message.
- Any new walker must be iterative and call `view.check()` in long loops; avoid `Node.parent`.
- Never put code in `FeatureError` or log fields (UCH-3); the marker test enforces it.

### Proposed new tasks (out of scope here)
- None beyond T-MLS-010 and the T-DOC-003 note, both already logged.
