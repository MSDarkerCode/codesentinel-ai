## Handoff: T-INF-004 CI pipeline: lint, typecheck, test per app with Turborepo affected graph
- **From:** DA-INFRA (session 2026-12-17) → **To:** HU-OWNER (branch protection), DA-SEC (T-SEC-001), DA-INFRA (T-INF-003, T-INF-007), DA-QA (T-QA-001), all agents
- **Status:** done (pending DA-SEC review of `.github/**`, owner PR review and squash-merge)
- **Branch / PR:** task/T-INF-004-ci-pipeline-lint-typecheck-test-per-app- · #10

### What was done
- `.github/workflows/ci.yml`: six jobs named as in CI_CD_PIPELINE §2, on `pull_request` (including `labeled`/`unlabeled`) and `push` to `main`. A concurrency group cancels superseded runs.
  - `static`: `build_delivery.py --check`, actionlint 1.7.12 (binary checked against its sha256; it runs shellcheck on `run:` scripts), `pnpm format:check`, `turbo run lint typecheck`, Ruff and mypy for `apps/ml` and `ml-research`.
  - `contracts`: `pnpm --filter contracts lint` (ESLint and Redocly), `check:generated`, and the oasdiff breaking-change gate for `gateway.yaml` and `ml.yaml` against the PR base.
  - `unit`: `turbo run test`, pytest `apps/ml/tests/unit`, pytest `ml-research`.
  - `integration`: `turbo run test:int test:contract` (the runner's Docker serves Testcontainers), pytest `apps/ml/tests/{api,contract}`.
  - `golden-ml`: pytest `apps/ml/tests/golden` once the folder exists.
  - `ownership`: takes the task ID from the branch (`task/<ID>-slug` or `owner/<ID>`) and runs `tools/delivery/check_ownership.py --base origin/<base>`.
- Every job always runs and reports a status, so all six can be required checks. Work inside a job is narrowed instead:
  - `turbo --affected` on PRs. Every package runs on pushes to main and when `.github/**` changes.
  - Path groups in `.github/filters.yml` (dorny/paths-filter) for the Python steps and the oasdiff gate. A `.github/**` change counts for every group.
- Hardening:
  - Every action is pinned by commit SHA to a release at least 1 day old.
  - Workflow `permissions: contents: read`, plus `pull-requests: read` only for jobs that run paths-filter.
  - Checkouts use `persist-credentials: false`.
  - Untrusted values (`head_ref`, `base_ref`, labels) reach scripts only through `env:`.
  - oasdiff runs with `review: "false"` and `github-token: ""`, so no spec is uploaded to oasdiff.com and nothing is posted to the PR.
- `tools/delivery/ownership.yaml` `open_to_all` now also covers `docs/delivery/handoffs/**`, `docs/delivery/CHANGELOG.md` and the generated `tasks.json`, `TASKS.md`, `PROGRESS.md`, `SPRINT_PLAN.md` and `AGENT_ASSIGNMENTS.md`. `**` already works: `fnmatch`'s `*` crosses `/`. (Owner-approved.)
- `tools/dev/verify.sh`: adds `research:ruff` (check and format check), `research:mypy` (`mypy tests`) and `research:test` (`pytest -q`), skipped while `ml-research/pyproject.toml` is absent. (Owner-approved, from the T-INF-002 handoff.)
- `docs/architecture/DEPENDENCIES.md` §6: one line for the actions and actionlint. Licences are MIT, except oasdiff-action, which is Apache-2.0. (Owner-approved.)

### Evidence
- `tools/dev/verify.sh full`:
  - passed: task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract secrets
  - failed: none
  - skipped: ml:golden (no tests/golden)
- actionlint 1.7.12 with shellcheck 0.12.0 locally: clean. `prettier --check .github`: clean.
- CI on PR #10, head `ac8b6bc` ([run 50047027673](https://github.com/MSDarkerCode/codesentinel-ai/actions/runs/50047027673)): `static`, `contracts`, `unit`, `integration` and `golden-ml` pass. Each job takes under 1 minute, well inside the CI_CD_PIPELINE ≤ 12 min budget.
- `ownership` fails on this PR, as expected. The three files it flags are the owner-approved DA-LEAD edits: `DEPENDENCIES.md`, `ownership.yaml` and `verify.sh`.
- Negative checks, each reverted in a new commit (no force-push):
  - A deliberate ESLint error in `packages/config` (`0c1724e`) made `static` fail on `no-unused-vars`.
  - A new required query parameter on `GET /me` in `gateway.yaml` (`4bc659a`, [run 50046839818](https://github.com/MSDarkerCode/codesentinel-ai/actions/runs/50046839818)) made `contracts` fail. oasdiff reported "added the new required `query` request parameter `ciDemo`" at ERR, and the gate printed the API_CONTRACTS §7 message. Lint and generated-types steps stayed green.
  - After the revert, `contracts` passes and the gate step is skipped.
- `turbo --affected` scope was checked in the logs: root only on a tools-only diff, and all five packages when `.github/**` changes.
- Acceptance "PRs show required checks": PR #10 shows the six checks. Making them *required* is an owner-only change to branch protection (MERGE_STRATEGY §8); the steps are in Next steps.

### Interfaces produced or changed
- Check names, which are stable and are the branch-protection contexts: `static`, `contracts`, `unit`, `integration`, `golden-ml`, `ownership`.
- PR labels that only the owner sets:
  - `breaking-change-approved` overrides the oasdiff gate. It goes with an approved ADR (API_CONTRACTS §7).
  - `ownership-approved` overrides the ownership check.
  - Agents never add, remove or suggest these labels.
- Branch naming is now enforced by `ownership`: `task/<ID>-slug` or `owner/<ID>`, where the ID matches `T-[A-Z]+-[0-9]+`.
- `.github/filters.yml` path groups: `ci`, `ml`, `ml_research`, `contracts`.

### Decisions made (and why)
- **Jobs always run; steps are skipped inside them.** A job skipped by `needs`/`if` shows as "skipped", which GitHub treats as passing a required check. That would let a broken filter hide failures.
- **`TURBO_SCM_BASE=origin/<base>`.** In Actions, turbo looked for a local `main` the checkout doesn't have, and silently fell back to "all files changed".
- **CI changes run every Node package.** Otherwise a workflow-only PR proves nothing about the jobs it changes until it reaches main.
- **oasdiff-action v0.2.7, not v0.2.8.** v0.2.8 was less than 1 day old (release-age rule).
- **oasdiff uploads turned off.** The action's default uploads specs to oasdiff.com and needs `pull-requests: write`; both are unnecessary.
- **actionlint as a checksum-verified release binary.** The project ships no extra action for it, and the binary keeps the dependency surface small.

### Known issues / limitations
- Deferred jobs:
  - `security-fast` (CodeQL, Semgrep, gitleaks, osv-scanner, licence scan) belongs to T-SEC-001.
  - `build` and `e2e-smoke` belong to T-INF-003 and T-INF-007.
  - Coverage gates belong to T-QA-001.
  - Each must reuse its CI_CD_PIPELINE §2 name.
- `env-names` (CI_CD_PIPELINE §2) has no owning task. See the proposals below.
- Branches without a task ID, such as a docs fix on `fix/...`, fail `ownership` unless the owner labels the PR.
- Any task that legitimately edits another lane's file fails `ownership` until the owner decides.
- MERGE_STRATEGY §2 asks for PR titles in the form `<type>(<scope>): <summary> [<TASK-ID>]`, while CLAUDE.md and the `/finish-task` skill use `T-XXX-nnn: <title>`. CI doesn't check titles. DA-LEAD should pick one.
- `.ci-base/` (base specs) is written only inside the CI workspace and is never committed.

### Next steps
1. Owner, after the squash-merge: make the six checks required in branch protection (MERGE_STRATEGY §8). This step is owner-only; agents must not change branch protection (CI-6).
2. T-SEC-001 adds the `security-fast` job, and T-INF-003/T-INF-007 add `build` and `e2e-smoke`. Each then asks the owner to add its check to branch protection.
3. T-QA-001 adds coverage thresholds to the `unit` and `integration` steps.

### Watch out for
- Adding a new job means adding a branch-protection context; renaming a job breaks the required check.
- Bumping an action: pin the full SHA with the tag in a comment, and wait at least 1 day after the release.
- `run:` scripts are shellchecked by actionlint on the runner. Install shellcheck locally, or CI-only findings will surprise you.
- When `apps/ml/tests/golden` appears, `golden-ml` starts running it automatically. Golden tests must stay deterministic and offline.
- `labeled`/`unlabeled` events re-run the whole workflow (concurrency cancels the older run).

### Proposed new tasks (out of scope here)
- **`env-names` CI check:** compare `.env.example` names with each service's env schema (CI_CD_PIPELINE §2). Suggested agent: DA-INFRA.
- **Renovate for actions and lockfiles** (CI-1), with a minimum release age of 1 day. Suggested agent: DA-INFRA.
- **Resolve the PR-title format conflict** between MERGE_STRATEGY §2 and CLAUDE.md / `/finish-task`. Suggested agent: DA-LEAD.
