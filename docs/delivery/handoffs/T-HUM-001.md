## Handoff: T-HUM-001 Create accounts: GitHub repo, MongoDB Atlas, Redis provider, Vercel; invite agents' bot identity
- **From:** HU-OWNER (recorded by Claude Code, session 2026-12-17) → **To:** DA-INFRA (T-INF-001, T-INF-004, T-INF-005), HU-OWNER (T-HUM-003)
- **Status:** done
- **Branch / PR:** owner/T-HUM-001

### What was done
- GitHub repo `MSDarkerCode/codesentinel-ai` (public): squash merge only, head branches auto-deleted.
- Classic branch protection on `main`: PR required (0 approvals), status checks required + up to date (list empty), linear history, admin bypass disallowed, no force pushes or deletions.
- No bot identity: owner is the sole committer; agents use the owner's `gh` login ([D-009](../DECISIONS.md)).
- MongoDB Atlas: org `Manav`, project `codesentinel`, no cluster. Vercel: Hobby account, repo not imported. Redis provider: deferred to T-HUM-003.
- Docs: D-009 in `docs/delivery/DECISIONS.md`; `docs/delivery/MERGE_STRATEGY.md` §8 updated to match.

### Evidence
- `gh repo view` (2026-12-17): `visibility PUBLIC`, `squashMergeAllowed true`, `mergeCommitAllowed false`, `rebaseMergeAllowed false`, `deleteBranchOnMerge true`.
- `gh api graphql` branchProtectionRules: pattern `main` matches `main`; `requiredApprovingReviewCount 0`, `requiresStrictStatusChecks true`, `requiredStatusCheckContexts []`, `requiresLinearHistory true`, `isAdminEnforced true`, `allowsForcePushes false`, `allowsDeletions false`. `branches/main` → `protected: true`.
- Accounts recorded in the owner's private vault (owner-confirmed; not verifiable by agents).

### Decisions made (and why)
- D-009: single identity and 0 approvals, because GitHub does not let a PR author approve their own PR.

### Known issues / limitations
- Required status checks are empty until CI exists.
- Nothing technically stops an agent from running `gh pr merge`; "agents never merge" is rule-enforced.

### Next steps
1. T-INF-001 can start (monorepo scaffold).
2. After T-INF-004's CI has run once, the owner adds its job names to the `main` rule's required checks (MERGE_STRATEGY §2).
3. T-HUM-003 picks the host region; then create the Atlas cluster and Redis database in that region.

### Watch out for
- Direct pushes to `main` are rejected for everyone, including the owner: every change goes through a PR.
- Agents pushing changes to `.github/workflows/` need the `workflow` scope on the `gh` login.

### Proposed new tasks (out of scope here)
- Owner: add required status checks to `main` protection after T-INF-004 · otherwise CI is not enforced · HU-OWNER
