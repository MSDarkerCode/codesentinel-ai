## Handoff: T-MLS-003 Fast rules engine (tree-sitter queries) and the R1 rule pack
- **From:** DA-ML (session 2026-12-18) → **To:** HU-OWNER (PR review), then DA-ML (T-MLS-005, T-MLD-004, T-MLD-009, T-RUL-002, T-RUL-003)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-MLS-003-fast-rules-engine-tree-sitter-queries-to

### What was done
- Engine `apps/ml/app/pipeline/rules/`: `model.py` (pydantic `RuleFile`, `extra=forbid`), `loader.py` (compile once per language, fail at start-up), `fast.py` (`run_rules`, `Hit`, `RuleRun`), `_index.py` (iterative parent index; no `Node.parent` anywhere), `predicates*.py` (named pure predicates in a registry), `lint.py`, `run.py`, `bench.py`.
- Pack `2026.12` (`packs/pack.yaml`): c-core 20 (16 security, 4 bug; C and C++), cpp-core 1, py-core 20, js-core 19. All `origin: own`, `confidence: 0.60`, `confidence_basis: prior`.
- Fixtures: `apps/ml/tests/unit/rules/fixtures/{rule-id}/pos_*|neg_*` (at least 2 positive and 2 negative per rule), run by `pytest tests/unit/rules` (not `tests/rules` as the old doc said).
- Tests: `test_fixtures.py` (MLT-05), `test_lint.py`, `test_engine.py`, `test_hostile.py` (UCH-3 marker, UCH-7 depth, long line, many matches, rule-signal features for every language).
- Docs: STATIC_ANALYSIS_DESIGN (§2, §5, §6, §8), VULNERABILITY_DETECTION and BUG_DETECTION tables, FEATURE_ENGINEERING §3.2, DEPENDENCIES (pyyaml), CHANGELOG. `tasks_data.py` additions (owner-approved): T-MLD-009, T-RUL-003, scope of T-MLS-005 and T-DOC-003.

### Evidence
- `tools/dev/verify.sh full`: passed `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract ml:golden secrets`; `e2e` skipped itself (no harness yet). Gitleaks flagged vendor-shaped fake tokens in two hardcoded-secret fixtures; they were replaced with neutral values before the first push.
- Acceptance "positive/negative fixtures per rule pass": `pytest tests/unit/rules` (all rules; lint with `check_predicates=True` runs in the same file).
- Mutation check: removing the predicate from each of the 45 predicate rules makes at least one negative fixture fire, so every predicate is exercised.
- Timing (command: `uv run python -m app.pipeline.rules.bench --dir DIR --language L`; Devign numbers come from a scratch script over the kept train rows): see the PR body.
- Pack ships in the image: the built wheel holds 60 rule files and `pack.yaml`; `infra/scripts/smoke.sh --working-tree` passed.

### Interfaces produced or changed
- `run_rules(prepared, *, packs=None, deadline=None, rules=None) -> RuleRun(hits, skipped, truncated)`; `Hit.to_rule_hit()` feeds `contexts_for` and feature rows 42-45. `rules_for(language)`, `load_pack`, `pack_version()`.
- `Hit.unit_id` is `None` when the hit lies outside every unit (T-MLS-005 must still report it as a finding). Columns are 1-based characters; `end_col` is exclusive.
- Caps: 100 hits per rule, 1,000 per file (`truncated`), match limit 1,000. Timeout: `PipelineError("PARSE_ERROR", "TIMEOUT", stage="rules")`. A rule that raises is skipped and logged by `rule_id` and exception class only.
- New runtime dependency `pyyaml>=6.0.5,<7` (`safe_load` only; owner-approved).

### Decisions made (and why)
- **Confidence does not feed the risk score.** `s_max` uses severity weights (critical 0.95, high 0.80, medium 0.50, low 0.20), so the 0.60 prior has no effect: a critical `gets()` gives its unit risk 95. T-MLS-005 should not scale by confidence unless the owner changes ADR-0016.
- Confidence is an unmeasured prior until T-MLD-009 builds the DS-3/DS-4 suites. T-DOC-003 changes the CONFIDENCE_SCORING wording.
- Predicates that need a captured name use the same capture names everywhere (`arg`, `key`, `idx`, `pat`, `name`, `value`).
- A pack release creates a new model set (rule-signal features change), as MODEL_VERSIONING §2 says.

### Deviations (owner may override)
- `cpp.strcpy-in-class` dropped: `c-core` already targets C++ and would report the same call twice, doubling the rule-signal counts. Pack is 60 rules, not 61.
- Deferred to T-RUL-003: `c.signed-length`, `c.fopen-no-fclose`, `c.malloc-no-free`, `c.uninitialized-local`, `c.int-overflow-alloc`, `c.toctou-access`, `py.shadowed-builtin`, and `setTimeout(string)` for `js.eval`. Added beyond the docs: `js.parseint-no-radix`.
- Rule docs `rules/docs/{id}.md` are T-RUL-002; lint checks them only when a docs folder is given.

### Known issues / limitations
- Predicates are local heuristics (no cross-function flow); false positives are expected until DS-3 measures them.
- 582 of 20,556 Devign train rows do not parse (`SYNTAX`) and 43 exceed the line cap; the rules never see them.

### Next steps
1. Owner reviews and squash-merges the PR.
2. T-MLD-004 (features parquet with the rule pack, MLT-07 parity), T-MLS-005 (findings, quality pack, `unit_id=None`), T-MLD-009 (measured confidence), T-RUL-002, T-RUL-003.

### Watch out for
- Any change to a rule file, predicate or the pack version changes the rule-signal features, so retrain or version the model set.
- Predicates must stay iterative and must not use `Node.parent` (O(depth)); use `TreeIndex`.
- Never put matched code in a log or error message (UCH-3); messages copy only identifier-shaped captures up to 40 characters.

### Proposed new tasks (out of scope here)
- None beyond T-MLD-009 and T-RUL-003 already added.
