## Handoff: T-MLS-011 Header-pair units get `n_params` and `n_early_returns` like functions
- **From:** DA-ML (session 2026-12-18) → **To:** HU-OWNER (PR review), then DA-ML (T-MLS-003, T-MLD-004)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-MLS-011-features-units-from-t-mls-010-header-pai

### What was done
- `apps/ml/app/pipeline/features/_view.py`: `UnitView` has two new fields, `header_body` (the block) and `header_params` (byte range of the header's last parenthesised group). `_header_pair` finds them for a C/C++ function or method unit with no function node: the top-level `expression_statement` or `macro_type_specifier` just before the top-level block (comments and a MISSING `;` skipped).
- `size.py`: for such a unit `n_params` = top-level commas at depth 1 plus one over the tokens of that group; `()` and `(void)` are 0.
- `control.py`: `n_early_returns` uses `header_body` as the function body when no function node encloses the return.
- Tests: 9 new cases in `apps/ml/tests/unit/features/test_size.py` and `test_control.py` (parameter counts incl. curried macro, pointer-to-function parameter, `()`, `(void)`, cpp; module unit unchanged; early return against the block; parity with the same function written with a return type).
- Golden: `apps/ml/tests/golden/features/digests.json`, 3 digests (reason in the commit message). Docs: FEATURE_ENGINEERING §3.2 (size and control-flow text, "v1 correction" paragraph), CHANGELOG.

### Evidence
- `tools/dev/verify.sh full`: passed `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract ml:golden secrets`; `e2e` skipped itself (no harness yet).
- Acceptance "n_params and n_early_returns like ordinary functions": `test_t_mls_011_header_pair_unit_matches_the_same_function_with_a_return_type` and the per-header count cases. Mutation checks: ignoring the header block fails 3 tests; breaking the depth-1 comma count fails 1.
- Acceptance "golden digests updated with the reason": the old and new vectors of all 61 golden units were compared; only `gen_code` (`n_params` 0 → 3, `n_early_returns` 1 → 0), `g_malloc` (0 → 1, 1 → 0) and `shutdown_hook` (0 → 1, 1 → 0) in `c/12_typeless_headers.c` changed, and only in columns 4 and 16. The other 58 digests are unchanged.
- Acceptance "recorded in §3.2": done.
- `check_ownership.py --task T-MLS-011 --base main`: see the PR body for the output.

### Interfaces produced or changed
- `UnitView.header_body`, `UnitView.header_params` (internal to the features package). `extract`, `digest`, the column order and `v1.json` are unchanged; the version stays v1 (owner-approved correction before any model is trained).

### Decisions made (and why)
- The count is token-based (commas at bracket depth 1), not a count of parser children, because the grammar reads `CPUState *cpu, bool search_pc` as an ERROR or an expression, so its child count is unreliable.
- Only units with no function node are affected; `function_definition` units (`MACRO(name)` forms) were already counted by the existing path.

### Known issues / limitations
- A comma inside a C++ template argument list in a header pair's parameters (`std::map<int, int> m`) is counted as a separator.
- `name(a, b) { … }` with only identifier arguments parses as an ERROR plus a block, not a header pair, so it is still unsegmented (T-MLS-010 limitation, accepted).

### Next steps
1. Owner reviews and squash-merges the PR.
2. T-MLS-003 (fast rules), then T-MLD-004 (first step: the features parquet and the MLT-07 parity test).

### Watch out for
- FEATURE_SPEC v1 is frozen again after this merge; any further change to a definition is v2.
- Updating golden digests needs a written reason in the commit message.

### Proposed new tasks (out of scope here)
- None.
