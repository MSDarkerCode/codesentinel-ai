# Merge Strategy: Integration and Merging Rules

| Field | Value |
|---|---|
| Document ID | DEL-16 |
| Version | 1.0 (Draft) |
| Owner | DA-LEAD · DA-INFRA (CI) · Manav Sharma (merges) |
| Date | 2026-12-16 |
| Related | [IMPLEMENTATION_PLAN §6](IMPLEMENTATION_PLAN.md) · [CODE_OWNERSHIP](CODE_OWNERSHIP.md) · [TESTING_STRATEGY §7](TESTING_STRATEGY.md) · [DATA_MIGRATION](../data/DATA_MIGRATION.md) · [API_CONTRACTS §8](../architecture/API_CONTRACTS.md) · [MODEL_VERSIONING](../ml/MODEL_VERSIONING.md) |

---

## 1. Model: Trunk-Based with Short-Lived Task Branches

| Item | Rule |
|---|---|
| Trunk | `main`: always releasable, protected (no direct pushes, linear history) |
| Branches | `task/<TASK-ID>-<slug>` from `main`; one task per branch; lifetime ≤ 3 days (rebase daily) |
| Contract branches | `contract/<TASK-ID>-<slug>` when a task starts with a contract change |
| Hotfix | `hotfix/<short-desc>` from `main`, same checks, owner merges |
| Release | Tags on `main`: `v0.1.0` (R1), `v0.2.0` (R2), `v0.3.0` (R3); model sets tagged `model-set-YYYY.MM.p` |
| Long-lived feature branches | **Not used**; unfinished features merge behind feature flags |

---

## 2. Pull Request Requirements

| Requirement | Detail |
|---|---|
| Title | `<type>(<scope>): <summary> [<TASK-ID>]` (Conventional Commits) |
| Size | ≤ 400 changed lines excluding generated files, fixtures and lockfiles; larger ⇒ split (TASK_BREAKDOWN rules) |
| Description | Task ID, summary, acceptance checklist with evidence, docs changed, contract changes, migration notes, handoff note |
| Labels | `contract`, `migration`, `security-review`, `model-release`, `docs` as applicable |
| Required checks | Static, unit/component, integration/contract, fast security scans, image build, E2E smoke for `apps/**` changes, ownership, generated-files-up-to-date ([TESTING_STRATEGY §7](TESTING_STRATEGY.md)) |
| Reviews | DA-LEAD + required reviewers from [CODE_OWNERSHIP §2](CODE_OWNERSHIP.md) + owner approval (owner may delegate S-size tasks to DA-LEAD) |
| Up to date | Rebased on current `main` before merge (merge queue or "require branch up to date") |

---

## 3. Merge Method

| Rule | Detail |
|---|---|
| Squash-merge only | One commit per task on `main`; message = PR title + task ID; co-authors preserved |
| Who merges | Owner (or DA-LEAD under delegation); agents never merge |
| Merge queue | Enabled when > 3 PRs wait at once; otherwise "require up to date" |
| After merge | Delete branch; task status `done` (already in the PR); handoff log line; CHANGELOG entry if user-visible |

---

## 4. Merge Order

Dependencies decide order ([TASK_DEPENDENCIES](TASK_DEPENDENCIES.md)). Within a sprint DA-LEAD publishes the order in the daily log. Standard patterns:

| Situation | Order |
|---|---|
| New endpoint used by the UI | 1 contract PR → 2 backend implementation → 3 frontend (built against mocks in parallel, merged last) |
| ML contract change | 1 `ml.yaml` PR → 2 ML implementation → 3 Gateway client |
| Schema change | 1 migration (expand) + code that tolerates both → 2 code using new fields → 3 contract migration in a later release ([DATA_MIGRATION §1](../data/DATA_MIGRATION.md)) |
| Model set | 1 bundle approved (owner) → 2 PR bumping `infra/ml/MODEL_SET` with gate report ([MODEL_VERSIONING §8](../ml/MODEL_VERSIONING.md)) |
| Rule pack | Part of a model-set release (rules feed features) |
| Prompt / KB version | DA-AI PR with eval report; flag-gated |

**Stacked PRs** (PR B based on PR A's branch) are allowed for at most 2 levels; B is retargeted to `main` after A merges and must pass checks again.

---

## 5. Feature Flags

Incomplete user-facing work merges with its flag **off** (`FLAGS` env; [FRONTEND_ARCHITECTURE §7](../frontend/FRONTEND_ARCHITECTURE.md)). Rules: the flag is checked server-side; flag removal is its own small PR after release; no flag lives longer than 2 releases.

---

## 6. Conflict Resolution

| Conflict | Resolution |
|---|---|
| Two agents need the same file | Prevented by ownership; if it happens, DA-LEAD serializes the tasks (second rebases after the first merges) |
| Generated files (`tasks.json`, `types.gen.ts`, GENERATED sections, ADR index) | Never merge by hand: take `main`'s version, rerun the generator, commit |
| `tasks_data.py` | Keep both status changes; rerun `build_delivery.py --check` |
| Lockfiles | Take `main`'s lockfile, re-run `pnpm install` / `uv lock`, commit |
| Migration numbers | The later PR renumbers its migration to the next free number |
| Contract | Rebase on the merged contract; regenerate types; fix compile errors in own code only |
| Semantic conflict (both compile, behaviour clashes) | Caught by tests; DA-LEAD decides with the owning roles; record in DECISIONS if behaviour changes |

---

## 7. Reverts and Hotfixes

| Case | Action |
|---|---|
| `main` broken (CI red after merge) | Revert the offending PR immediately (`git revert`), then fix forward in a new PR |
| Production incident | Roll back the deployment (previous image / model set); hotfix branch; post-incident note in DECISIONS/CHANGELOG |
| Migration involved | Roll forward with a fixing migration; restore from backup only for data loss ([DATA_MIGRATION §8](../data/DATA_MIGRATION.md)) |

---

## 8. Branch Protection Settings (owner configures, T-HUM-001)

| Setting | Value |
|---|---|
| Require PR before merge | On |
| Required approvals | 0: the owner is the only GitHub identity and cannot approve their own PRs; owner review = owner merge ([D-009](DECISIONS.md)) |
| Required status checks | As §2 (added to the rule after T-INF-004 creates CI) |
| Require branches up to date | On |
| Require linear history | On (squash) |
| Do not allow bypassing (applies to admins) | On (agents act through the owner's admin identity) |
| Allow force pushes / deletions | Off |
| Restrict who can merge | Owner, by agent rules (single identity, D-009) |

---

## 9. Commands

| Task | Command |
|---|---|
| Start a task | `git switch -c task/T-GW-005-orchestrator origin/main` |
| Daily rebase | `git fetch origin && git rebase origin/main` |
| Regenerate after rebase | `python3 tools/delivery/build_delivery.py && pnpm --filter contracts build` |
| Pre-PR checks | `pnpm lint && pnpm typecheck && pnpm test` · `cd apps/ml && uv run ruff check . && uv run pytest` · `python3 tools/delivery/check_ownership.py --task T-GW-005 --base origin/main` |
| Open PR | `gh pr create --fill --label contract` (labels as needed) |
| Revert a merged PR | `gh pr revert <number>` or `git revert <sha>` on a branch + PR |
