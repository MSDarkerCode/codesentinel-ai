## Handoff: T-MLS-002 Language detection, tree-sitter parsing and unit segmentation
- **From:** DA-ML (session 2026-12-18) → **To:** HU-OWNER (PR review), then DA-ML (T-MLS-003 and later)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-MLS-002-language-detection-tree-sitter-parsing-a

### What was done
- `apps/ml/app/pipeline/`: `errors.py` (`PipelineError`: `PARSE_ERROR`, `UNSUPPORTED_LANGUAGE`, `LANGUAGE_AMBIGUOUS`, `PAYLOAD_TOO_LARGE`; messages hold only codes, reasons, numbers and language names, never code), `sanitize.py`, `parse.py`, `detect.py`, `segment.py`, `__init__.py` (`prepare(text, hint, filename)`), `bench.py`.
- Parse: py-tree-sitter 0.27.0 with four pinned grammar wheels (`tree-sitter-c` 0.24.2, `-cpp` 0.23.4, `-python` 0.25.0, `-javascript` 0.25.0; MIT, tree-sitter org). `tree-sitter-language-pack` was rejected: it downloads grammars at runtime. 2 s cap through `progress_callback` on an injectable `Deadline`; a cancelled parser is `reset()`. `grammar_versions()` feeds the manifest `pipeline.grammars`.
- Detect: hint, then extension (`.h` re-checked for C++), then scoring: `score = 1 − byte coverage of ERROR/MISSING nodes`, all four parses under one shared 2 s budget. Ties within 0.1: C vs C++ by C++-only nodes, then marker hits counted in each candidate's own tree outside ERROR/comment/string nodes, then fewest error nodes, else `LANGUAGE_AMBIGUOUS`.
- Segment: one iterative walk with a context stack; units per DATA_PREPROCESSING §5, `<module>` unit at ≥ 3 top-level statements, `parent_id` for nesting, ids `u_{start}-{end}` with `_2`, `_3` suffix on same lines, `TOO_SMALL` under 2 statements, `UNIT_CAP` and `units_truncated` above 500. CLI: `python -m app.pipeline.segment --file f.py`.
- Docs: DATA_PREPROCESSING §3, §4, §5; ML_ARCHITECTURE runtime line; MODEL_REGISTRY comment; DEPENDENCIES rows. `ml-research/uv.lock` and `apps/ml/uv.lock` updated.
- T-DOC-003 scope extended with TECH_STACK line 104 (owner-approved); delivery docs regenerated.

### Evidence
- `tools/dev/verify.sh full` and `e2e`: passed `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract ml:golden secrets`; `e2e` skipped (no e2e harness yet). `uv run mypy app tests` also passes.
- Acceptance "Golden tests for C, C++, Python, JS incl. macros": `tests/golden/test_segment_golden.py` (40 files, 10 per language: macros, `#ifdef`, qualified and in-class C++ methods, lambdas, templates, namespaces, `extern "C"`, decorators, nested functions, arrows, object and class methods, anonymous callbacks, module code, syntax errors; each expected JSON reviewed by hand). Five deliberate breakages of the segmenter were all caught. Detection: `tests/golden/test_detect_golden.py`.
- **Detection accuracy, two numbers (A-11 is not claimed as measured):**
  - Tuned set: 206/206. This is a regression set, not an accuracy measure: its first run was 173/205 before I tuned the detector (family tie-break, more markers, error-node fallback) and I moved 5 inherently ambiguous snippets to `tests/golden/detect/ambiguous_cases.py` (the first run listed 4 as hard; a fifth, a bare C `switch`, joined them).
  - Held-out: **39/40 = 97.5%** (`tests/golden/detect/heldout_cases.py`, written before the detector was run on it, run once, detector and snippets not changed afterwards; regression threshold 0.97). The one miss: C code using `new` and `class_id` as identifiers is read as C++.
- Hostile input (`tests/unit/pipeline/test_hostile.py`): 10k nested `(`, `[`, `{` in all four languages, 800-deep JS functions, 150-deep Python, 2,000+ char line, NUL byte, bidi characters. No `RecursionError`; typed errors only; marker test (`str`, `repr`, `details`, captured logs) finds no code.
- Time budget: injected-clock tests for parse timeout, parser reuse after a cancel, and the shared detection budget.
- Local p95 (`uv run python -m app.pipeline.bench`, this laptop, not the 2-vCPU target), 200-line snippet, prepare end to end: with hint 1.2–1.4 ms, auto-detect 6.7–11.3 ms.
- `infra/scripts/smoke.sh --working-tree` passed (ML image 238 MB, up in 68 s). The pipeline was also run inside the built Linux ML image (detects Python, finds the unit, reports the five grammar versions).
- `check_ownership.py --task T-MLS-002 --base main`: flags `docs/architecture/DEPENDENCIES.md` (DA-LEAD, owner-approved). Required reviewers DA-DOC, HU-OWNER.

### Interfaces produced or changed
- `prepare(text, hint=None, filename=None, *, deadline=None) -> Prepared(clean, detection, parsed, segmentation)`; `Unit(id, name, kind, start_line, end_line, start_byte, end_byte, parent_id, statements, scored, unscored_reason)`; `Segmentation(units, units_truncated)`; `grammar_versions()`; `PipelineError(code, reason, **details)`.
- Reasons used: `PARSE_ERROR` → `NUL_BYTE`, `ENCODING`, `EMPTY`, `BINARY_OR_ENCODING`, `MINIFIED`, `TIMEOUT`, `PARSE_FAILED`, `SYNTAX` (with `line`); `PAYLOAD_TOO_LARGE` → `BYTES`, `LINES`.

### Decisions made (and why)
- Byte-coverage score instead of the spec's node ratio (owner-approved): the ratio barely separates the languages.
- Marker hits are read from each candidate's own tree. Consequence: a foreign grammar's tree can show real-looking nodes for another language's comment text; this only matters inside a tie.
- Unit names for C++ methods defined out of class are `A.f`; kind `method`. Nested units keep their own name (`inner`), not `outer.inner`.
- `compound_statement` is not counted as a statement; C/C++ prototypes do not count toward `<module>`.
- Golden segmentation fixtures are excluded from ruff and mypy (`pyproject.toml`); golden detection data files ignore E501.

### Known issues / limitations
- The detector reads C code that uses C++ keywords as identifiers (`new`, `class_id` style) as C++ (held-out miss). Follow-up: a `type_identifier`/keyword-as-identifier check on the C tree. Not tuned here, on purpose.
- Snippets valid in several languages with no distinguishing token remain ambiguous; two of the five in `ambiguous_cases.py` are guessed as C++ although they are JS (`try/catch` with `console.error`, `new Foo().bar()`).
- Python and JS lambdas/anonymous callbacks are not units; Python `<module>` counts only statement nodes.
- The ML service does not call the pipeline yet (T-MLS-005 maps `PipelineError` to the error envelope).
- `docs/architecture/TECH_STACK.md` line 104 still names `tree-sitter-language-pack` (moved to T-DOC-003).
- No real-repository validation: A-11 is still unmeasured.

### Next steps
1. Owner reviews and squash-merges the PR.
2. T-MLS-003 and the feature/normalization stages build on `Prepared.segmentation` and `Unit` ranges (bytes are included).
3. T-MLS-005: map `PipelineError.code` and `details` to the ML error envelope.
4. T-DOC-003: TECH_STACK line 104.

### Watch out for
- Never put code in `PipelineError` messages or details (UCH-3); the marker test enforces it.
- Keep traversals iterative; add a hostile fixture with any new walker.
- After a cancelled parse the parser must be `reset()` (done in `parse()`).
- Update a golden expected file only with a reason in the commit message.

### Proposed new tasks (out of scope here)
- Follow-up: detection fix for C code with C++ keywords as identifiers; add real-repository detection check when DS-5 exists (A-11).
