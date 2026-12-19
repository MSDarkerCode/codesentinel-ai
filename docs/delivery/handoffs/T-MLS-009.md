## Handoff: T-MLS-009 Detector: C code that uses C++ keywords as identifiers
- **From:** DA-ML (session 2026-12-19) → **To:** HU-OWNER (PR review)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-MLS-009-detector-c-code-that-uses-c-keywords-as- · PR number in the PR list

### What was done
- `apps/ml/app/pipeline/detect.py`: new `keyword_identifiers(c_tree)` returns the start offsets of C++ keywords that the C tree reads as `identifier` or `field_identifier` (not in comments, strings or error nodes). `marker_hits` takes `skip_starts`; the C versus C++ tie-break ignores C++-only nodes that start at such an offset.
- `docs/ml/DATA_PREPROCESSING.md` §3 step 6 describes the rule. CHANGELOG line added.
- Tests: `apps/ml/tests/unit/pipeline/test_detect.py` (UT-ML-02): 15 new cases (6 C snippets with keyword names, 7 C++ guards, the keyword scan, comments and strings, a mixed case).

### Evidence
- `tools/dev/verify.sh full` and `e2e`: passed `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract ml:golden secrets`; `e2e` skipped (no e2e harness yet).
- Held-out detection (`tests/golden/test_detect_heldout.py`): 40/40, up from 39/40; the missed C snippet (`new`, `class_id`) is now C. Held-out and golden files were not changed. Tuned set: 206/206 (unchanged). Both are synthetic regression sets, not A-11.
- Mutation checks, 2 of 2 caught: removing the skip fails 2 C tests; counting `type_identifier` as a name fails 3 tests (including `delete p;`).
- `check_ownership.py --task T-MLS-009 --base main`: no violations; required reviewer DA-DOC.

### Interfaces produced or changed
- `detect.marker_hits(parsed, markers=None, *, skip_starts=frozenset())` (new keyword argument) and `detect.keyword_identifiers(c)`. `detect()` signature and results are unchanged.

### Decisions made (and why)
- Only `identifier` and `field_identifier` count as names. A first version that also counted `type_identifier` made `class A { int x; };` and `delete p;` read as C (both found on probe snippets before any commit), so type names are excluded.
- The fix is a skip rule at the tie-break, not a change to scoring, so detection by score is untouched.

### Known issues / limitations
- Real C++ that calls `delete(p)` with no other C++ construct now reads as C. The snippet is valid in both languages.
- A-11 (real-repository detection accuracy) is still unmeasured; it needs DS-5.
- The held-out set was read after its first run (39/40 = 97.5%) and the fix was written with that miss in view, so 40/40 is a regression result, not an unbiased accuracy figure. The honest estimate is still 97.5% until DS-5 (A-11) exists.
- The first entry of `C_KEYWORD_NAMES` in `tests/unit/pipeline/test_detect.py` is the same snippet as the held-out miss; the other five are new.

### Next steps
1. Owner reviews and squash-merges the PR.
2. Add a real-repository detection check when DS-5 exists (A-11).

### Watch out for
- If a keyword is added to `_CPP_KEYWORDS`, check that C++ snippets using it as a real keyword stay C++ (see `CPP_WITH_KEYWORD_ONLY_EVIDENCE` in the tests).
