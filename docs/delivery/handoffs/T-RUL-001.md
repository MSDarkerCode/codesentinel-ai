## Handoff: T-RUL-001 Licence review of Semgrep rule sets and Bandit; recommend rule sources
- **From:** DA-SEC (session 2026-12-17) → **To:** HU-OWNER (T-HUM-004), then DA-ML (T-MLD-002, T-MLS-003, T-MLS-007)
- **Status:** done (pending owner PR review). The memo itself is **Proposed** until T-HUM-004
- **Branch / PR:** task/T-RUL-001-licence-review-of-semgrep-rule-sets-and-

### What was done
- `ml-research/LICENCE_MEMO.md`: licence memo, terms read 2026-12-17, not legal advice.
  - §2–§5 rule sources: R-1 Semgrep registry/`semgrep-rules` (Semgrep Rules License v1.0) **not allowed**; R-2 Semgrep Pro rules and R-6 other vendors' packs **not allowed** (not reviewed, default deny); R-3 Bandit (Apache-2.0) **allowed**; R-4 Semgrep engine (LGPL-2.1) **allowed** as a separate executable with `--config` pointing at our own rules only; R-5 own rules **allowed**.
  - §6 datasets (owner-approved scope extension): L-01 Devign via CodeXGLUE (C-UDA) allowed for computational use, no redistribution; L-02 Big-Vul (MIT on the repo, no data terms) allowed for training only if the owner accepts the residual risk, else Devign-only (LIC-6).
  - §8 decision table for T-HUM-004.
- `docs/delivery/CHANGELOG.md`: one Docs line.

### Evidence
- `tools/dev/verify.sh full`: passed `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract secrets`; skipped `ml:golden` (no `tests/golden`). `apps/**` unchanged, so no e2e.
- Acceptance "each candidate rule source has licence + allowed/not allowed": the table in memo §2 has a licence and an allowed/not-allowed verdict for R-1 – R-6, with source URLs and the retrieval date; §6 does the same for L-01 and L-02.
- `check_ownership.py --task T-RUL-001 --base main`: one flag, `ml-research/LICENCE_MEMO.md` is owned by DA-ML and the task is DA-SEC. **Owner-approved exception (2026-12-17):** the path is the one LIC-1 and DATASET_LICENSES name. Reviewers beyond DA-LEAD + owner: none.

### Interfaces produced or changed
- None in code. `ml-research/LICENCE_MEMO.md` is the file `prepare.py --check-licences` and LIC-1 refer to; nothing parses it.

### Decisions made (and why)
- Cautious reading of the Semgrep Rules License: "make them available to others as a service" is taken to cover a hosted tool that shows findings to users. Not legal advice; counsel could read it differently.
- Items that could not be read default to not allowed (R-2, R-6) or are listed under "Not verified".
- Dataset scope extension and the memo path: both owner-approved 2026-12-17.

### Known issues / limitations
- Not verified: Semgrep registry pack pages and the `docs.semgrep.dev` rules-licence page (404/empty); licences of `semgrep-rules` subdirectories; the Devign authors' own data licence (none stated); CC0 versus C-UDA conflict in CodeXGLUE (`Data_LICENCE` holds CC0 text, README says C-UDA); whether Big-Vul's MIT covers the data; CVE Details terms; the MSR 2020 paper's data statement (ACM returned 403).
- `DATASET_LICENSES.md` rows L-01, L-02, L-09 still say "Verify". They are updated only after the owner approves the memo (the register is the owner's gate).

### Next steps
1. HU-OWNER (T-HUM-004): read memo §8 and approve or change each line; the owner may also ask Semgrep in writing about R-1.
2. After approval, DA-SEC/DA-ML update the L-01, L-02, L-09 rows in `docs/ml/DATASET_LICENSES.md` and `THIRD_PARTY_NOTICES.md`.
3. DA-ML: fill `ml-research/data/sources.yaml` (file lists, Devign commit revision), set `approved: true` for approved sources, run `download_*.py --record`, commit `checksums.json`, then start T-MLD-002.

### Watch out for
- Semgrep must never run with `--config p/...`, `auto` or any registry config; use only our own rules directory and `--metrics=off`.
- If an image containing Semgrep is ever distributed publicly, LGPL source-offer terms apply.

### Proposed new tasks (out of scope here)
- Enforcement test for T-MLS-007: fail if a rule file lacks an approved-source tag or the Semgrep command line contains a registry config · DA-ML
- Update `DATASET_LICENSES.md` register rows and `THIRD_PARTY_NOTICES.md` after T-HUM-004 · DA-SEC
