## Handoff: T-HUM-004 Approve dataset and rule-source licences
- **From:** HU-OWNER (session 2026-12-17) → **To:** DA-ML (T-MLD-002 and the Devign acquisition follow-up), DA-SEC (notices), DA-ML (T-MLS-003, T-MLS-007)
- **Status:** done. Decision recorded as D-013.
- **Branch / PR:** owner/T-HUM-004

### What was done
- D-013 added to `docs/delivery/DECISIONS.md`; ADR table and pending-decisions list updated.
- `ml-research/LICENCE_MEMO.md` status set to approved, with an owner-decision table. L-02 is deferred.
- `docs/ml/DATASET_LICENSES.md` rows L-01 (approved), L-02 (Verify, deferred by owner), L-09 (approved: own rules only).
- ADR-0012 set to Accepted (third-party rule sets not allowed); ADR index updated.
- OQ-12 marked decided; A-12 marked validated; CHANGELOG line added.

### Evidence
- `tools/dev/verify.sh full`: passed `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract secrets`; skipped `ml:golden` (no `tests/golden`). `apps/**` unchanged, so no e2e.
- Acceptance "Approved list recorded": D-013 in `docs/delivery/DECISIONS.md` lists every approved, rejected and deferred source.
- `check_ownership.py --task T-HUM-004 --base main`: no violations; required reviewers: DA-DOC.

### Interfaces produced or changed
- None in code. `ml-research/data/sources.yaml` and `checksums.json` are untouched.

### Decisions made
- R-1, R-2, R-6 not allowed; R-3 Bandit, R-4 Semgrep engine (own rules dir, `--metrics=off`), R-5 own rules allowed.
- L-01 Devign allowed for computational use only.
- L-02 Big-Vul deferred: not approved, Devign-only training (LIC-6) until the owner decides.

### Known issues / limitations
- Memo "Not verified" items remain open. The memo is a technical reading, not legal advice.
- `sources.yaml` was not touched and nothing was downloaded, as instructed.

### Next steps
1. DA-ML: fill the Devign file list and 40-character revision in `ml-research/data/sources.yaml`, set `devign` to `approved: true`, run `download_devign.py --record` (twice, from a clean `raw/`), commit `checksums.json`. `bigvul` stays `approved: false`.
2. DA-SEC: update `THIRD_PARTY_NOTICES.md` (Bandit, Semgrep engine; no registry rules).
3. DA-ML: T-MLS-007 enforces the rule-source allow-list (no registry config on the Semgrep command line).

### Watch out for
- Semgrep must never run with `--config p/...` or `auto`; own rules directory and `--metrics=off` only.
- `bigvul` must stay `approved: false` until a new decision entry exists.
- The owner's PR review and squash-merge is the final gate.

### Proposed new tasks (out of scope here)
- Revisit L-02 Big-Vul when the owner decides; record a new decision entry.
