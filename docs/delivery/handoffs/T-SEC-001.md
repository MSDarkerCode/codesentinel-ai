## Handoff: T-SEC-001 Security baseline in CI: Gitleaks, pnpm audit, pip-audit, repo SECURITY.md
- **From:** DA-SEC (session 2026-12-18) → **To:** HU-OWNER (PR review, required check, enable reporting), then DA-INFRA / DA-LEAD (proposed tasks below)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-SEC-001-security-baseline-in-ci-gitleaks-pnpm-au

### What was done
- `.github/workflows/ci.yml`: new job **`security-fast`** (always runs, `contents: read`, 10 min). Installs gitleaks 8.30.1 from the release tarball after a sha256 check (no licence-key Action), scans the full git history (`fetch-depth: 0`) with `--redact`; runs `pnpm audit --json`, exports locked requirements for `apps/ml` and `ml-research`, runs `pip-audit==2.10.1`, and passes all three JSON files to the gate. Also runs the gate's unit tests.
- `tools/security/audit_gate.py` (stdlib only) and `test_audit_gate.py` (25 tests): fails only on high, critical or unknown severity; moderate and low are reported in stdout and `GITHUB_STEP_SUMMARY`. pnpm severity is native. pip-audit has no severity, so each advisory id and alias is looked up in OSV (no token): GitHub label first, else the CVSS v3 base score; highest wins. Unknown severity, a failed lookup, or missing or invalid audit JSON fails closed (exit 2 for bad input).
- `security/exceptions.yaml` (JSON syntax, empty list): entries need id, ecosystem, reason, added and expires (at most 30 days after added). Expired entries stop ignoring and are reported; unused entries are reported. `.prettierignore` lists it.
- `.gitleaks.toml`: extends the default rules, no allowlist.
- `SECURITY.md`: GitHub private vulnerability reporting, 72 h acknowledgement, fix targets, supported versions (latest `main`), the scans actually run. No email or phone number.
- `docs/architecture/SECURITY.md` §9 "Reporting" row now says GitHub private vulnerability reporting via `SECURITY.md`, no email (owner-approved one-line fix).
- CHANGELOG line (Security).

### Evidence
- `tools/dev/verify.sh full`: passed `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract secrets`; skipped `ml:golden` (no `tests/golden`). `e2e` not run: no `apps/**` change.
- Real findings today: none. `pnpm audit` clean; `pip-audit` clean for `apps/ml` (40 deps) and `ml-research`; gitleaks 83 commits, no leaks. Nothing was ignored.
- Acceptance "A planted fake secret fails CI": proven locally only, by owner decision (no CI demo PR). In a throwaway repo with the committed `.gitleaks.toml`, a clean commit exits 0 and a commit planting a fake `api_key` exits 1 (`leaks found: 1`). The CI step runs the same command and fails the job on a non-zero exit. It has not been seen failing on GitHub.
- Gate on a known-vulnerable sample (`jinja2==2.10`, real OSV lookups): 4 high, 8 moderate, exit 1. Local run of the CI audit step on the repo: passed. actionlint 1.7.12: clean.
- `check_ownership.py --task T-SEC-001 --base main`: six paths outside DA-SEC, all **owner-approved exceptions (2026-12-18)**: `.github/workflows/ci.yml` (DA-INFRA), `.gitleaks.toml`, `.prettierignore`, `security/exceptions.yaml`, `tools/security/audit_gate.py`, `tools/security/test_audit_gate.py` (DA-LEAD). Owner will add the `ownership-approved` label. The doc fix in `docs/architecture/SECURITY.md` is also owner-approved. Required reviewer: HU-OWNER.

### Interfaces produced or changed
- CI check name **`security-fast`** (now a required check: done, verified by the owner on 2026-12-18 via `gh api`).
- `python3 tools/security/audit_gate.py --pnpm FILE --pip FILE [--pip FILE] [--exceptions FILE]`; exit 0 pass, 1 gate failed, 2 bad input.
- `python3 -m unittest discover -s tools/security` runs the gate tests.

### Decisions made (and why)
- **Owner-approved:** no CI demo PR; local planted-secret proof is enough.
- Severity for pip-audit comes from OSV because pip-audit has none; unknown fails closed.
- No gitleaks allowlist: no fixtures exist yet, and an ignore needs a reason.
- Tools pinned: gitleaks 8.30.1 (sha256 in the workflow), pip-audit 2.10.1, existing action SHAs.

### Known issues / limitations
- ~~GitHub private vulnerability reporting is disabled on the repository, so the SECURITY.md link does not work until the owner enables it~~ **Done: enabled, verified by the owner on 2026-12-18 via `gh api`.** Secret scanning, push protection and Dependabot security updates are also disabled (owner decision).
- The job depends on api.osv.dev being reachable; if it is down, pip-audit findings become unknown and fail the job.
- `uvx pip-audit==2.10.1` pins only the tool, not its own dependencies.
- CVSS v4-only advisories without a GitHub label are treated as unknown (fail closed).
- The planted-secret behaviour in CI is untested on GitHub.

### Next steps
1. HU-OWNER: add the `ownership-approved` label, add **`security-fast`** to the required checks (done, verified 2026-12-18), enable private vulnerability reporting (done, verified 2026-12-18), review and squash-merge.
2. Proposed tasks: Semgrep on own code (own rules only, D-013) in `security-fast`; licence check; a nightly full-history and full-audit workflow (SECRET_DETECTION, DEPENDENCY_SECURITY); run the gate tests from `tools/dev/verify.sh`; Renovate or Dependabot config; decide on GitHub secret scanning and push protection.
3. Allowlist `tests/fixtures/hostile/secrets/**` in `.gitleaks.toml` when those fixtures arrive (SECRET_DETECTION).

### Watch out for
- Any new ignore must go through `security/exceptions.yaml` with a reason and an expiry, with owner approval.
- Do not rename the job `security-fast`: it breaks the required check.
- `.vscode/` is untracked and not part of this task; it is not committed.
