## Handoff: T-MLS-010 Segment macro-wrapped and type-less C/C++ headers
- **From:** DA-ML (session 2026-12-18) → **To:** HU-OWNER (PR review), then DA-ML (T-MLS-003, T-MLD-004)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-MLS-010-segment-py-emit-a-unit-for-macro-wrapped-c-f

### What was done
- `apps/ml/app/pipeline/segment.py`:
  - `_declarator_name` reads `MACRO(name)`: a `parenthesized_declarator` without an inner declarator takes the identifier inside the parentheses (the `fd[parenthesized_declarator]` rows).
  - `_header_pairs` finds top-level `header` + `compound_statement` pairs in C/C++ that the grammar could not read as a function: an `expression_statement` holding a call whose `;` is a **MISSING** node (`name(args) {`, and `MACRO(name)(args) {` named after the macro argument), or a `macro_type_specifier`. The pair is one function unit (header start to block end); the header is not a statement, the block's statements are the unit's. A real `foo(1); { ... }` is not a unit.
- Tests: 10 new cases in `apps/ml/tests/unit/pipeline/test_segment.py` (hand-computed lines and statement counts; one of them pins the `END_TEST` limitation below); golden files `tests/golden/segment/c/11_macro_headers.c`, `c/12_typeless_headers.c`, `cpp/11_typeless_header.cpp` with expected JSON reviewed by hand; their entries in `tests/golden/features/digests.json`.
- New S-A run: `ml-research/data/manifests/data-2026.12.2.json`, `ml-research/reports/data-2026.12.2.md`. Docs: DATA_PREPROCESSING §5 (as built), CHANGELOG.

### Evidence
- `tools/dev/verify.sh full`: passed `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract ml:golden secrets`; `e2e` skipped (no harness yet).
- Acceptance "Macro-wrapped headers give a unit": the unit tests and three golden files above.
- Shapes found in the validation and test splits before the change (283 unsegmented rows): 96 call plus block (`name(args) {`), 26 `MACRO(name)` function with a bare `(name)` declarator, 6 macro type plus block, 2 function declarator over `(name)`; the rest are error trees (51 `static int f(args)` pieces, 38 ERROR roots, 15 `type declarator declaration` pieces, 12 declaration runs and others). The change segmented 132 of them (130 from these four shapes, 2 others).
- Acceptance "new UNSEGMENTED count reported": **1,439 → 782 of 27,318 rows (5.27% → 2.86%)**, `uv run python data/prepare.py --setup S-A` (about 56 s), report `data-2026.12.2`. A diagnostic on the validation and test splits (not committed) went 283 → 151 of 5,464. Splits, label counts, drops and the overlap table did not change; the output fingerprints changed (`outputs_fingerprint` `8014e6ce…cd771`, `signature_fingerprint` `ffef7663…1a26`) because the `unit_hash` of 8 of the 27,318 rows changed (compared by running the digest with the old and the new `segment.py`: 657 rows are newly segmented, but for 649 of them the unit has the same tokens as the whole text, so the hash is identical; the flags, which are not part of the fingerprint, are what changed). No dedup decision moved.
- Acceptance "segmentation golden and held-out detection do not regress": all 40 existing segmentation expected files and all existing feature digests are unchanged (only additions); `tests/golden` passes (detection tuned 206/206 and held-out 39/40 are untouched, `segment.py` is not in the detector).
- `check_ownership.py --task T-MLS-010 --base main`: see the PR body.

### Interfaces produced or changed
- None public. `segment()` returns more units for the shapes above; unit ids, names and kinds follow the existing rules (`function`, name from the callee or the macro argument).

### Decisions made (and why)
- The real shapes are broader than the task title: the biggest group (96 of 283 in the diagnostic) is an ordinary function whose text starts at its name with no return type, read as a call plus a block; the `parenthesized_declarator` case is 28, `macro_type_specifier` 6.
- A call counts as a header only when its `;` is MISSING. This keeps real statements out.
- The header pair is looked up only at the top level of C and C++ (dataset rows are single functions); Python and JavaScript are unchanged.

### Known issues / limitations
- **782 rows (2.86%) are still UNSEGMENTED. Owner decision: accepted, no follow-up task.** Most are functions whose body contains something the grammar cannot parse: the root is an error tree and the header (`static int f(args)`), `{` and body are loose top-level pieces. No clean unit boundary exists without a heuristic.
- Features of the new units: they have no function node, so `n_params` is 0 and the last `return` counts as early. Owner decision: logged as **T-MLS-011** (DA-ML, S3, S; a dependency of T-MLD-004), an owner-approved v1 correction before any model is trained, to be recorded in FEATURE_ENGINEERING §3.2 with the golden digests updated and the reason in the commit.
- `END_TEST`-style macros on the line before a function attach to it as its type: the unit starts on that line and is named after the function-like macro (`DISAS_INSN`), not the function. Not changed; pinned by `test_t_mls_010_known_limitation_a_macro_line_before_a_function_is_read_as_its_type`, so any change shows up.

### Next steps
1. Owner reviews and squash-merges the PR.
2. T-MLS-011 (feature correction for header-pair units), T-MLS-003 (fast rules), then T-MLD-004 (training; its first step is the features parquet stage).

### Watch out for
- Update a golden expected file only with a reason in the commit message; the new golden files were added, not changed.
- A new walker over root children must stay iterative; `_header_pairs` is linear in the root's children.

### Proposed new tasks (out of scope here)
- None. T-MLS-011 was logged on the owner's decision; recovering functions from error trees was declined.
