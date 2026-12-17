---
name: build-all
description: Loop the /autopilot procedure task after task in planned order, auto-merging each green PR with gh pr merge --squash --auto, until a stop condition (owner task, owner decision, ownership check, repeated CI failure, milestone, usage limit). Owner-invoked only.
disable-model-invocation: true
---

Runs `/autopilot` repeatedly. The `/autopilot` skill (`.claude/skills/autopilot/SKILL.md`) defines each iteration, including its owner-decision rule; this skill adds merging and looping. Everything in AGENTS.md and CLAUDE.md still applies.

## Never

Add or remove labels, use `--admin`, `--merge` or `--rebase`, push to `main`, force-push, create accounts, read `.env*` files, handle secrets, or change budget.

## Each iteration

1. Sync: if the working tree has uncommitted changes, stop and report. Otherwise `git switch main && git pull --ff-only`.
2. Pick the recommended ready task from `python3 tools/delivery/next_task.py` (planned order). Do not reorder.
3. Run the full `/autopilot` steps 2 to 5: plan into `docs/delivery/handoffs/<ID>.md`, implement with tests, `/review` subagents in the foreground for size M, L, XL, `tools/dev/verify.sh full` (plus `e2e` when `apps/**` changed), finish, push the task branch, open the PR.
4. Merge: `gh pr merge <PR> --squash --auto --delete-branch`. Then poll `gh pr view <PR>` every 60 s, up to 30 min, until it is merged.
   - If the PR is out of date: `gh pr update-branch <PR>`.
   - If a check fails: read the log (`gh run view <run> --log-failed`), fix on the task branch, re-run `verify.sh full`, push. At most 3 attempts per PR.
5. After the merge: `git switch main && git pull --ff-only`, append one line for the task to today's daily log in `docs/delivery/handoffs/`, and continue with the next task. Run `/compact` between tasks when the context is large.

## Skip and record

A task blocked only by a pending owner (`T-HUM-*`) task: skip it, add it to the "Waiting for owner" list with the owner task it needs, and continue with other ready tasks.

## Stop the whole loop and report when

1. The only ready tasks are owner tasks: print their checklists (`/owner-task` steps).
2. A plan needs an owner decision (owner-decision rule in the autopilot skill): state the question and options.
3. `check_ownership.py` or the `ownership` check fails: the PR needs the owner's label. Leave it open and do not enable auto-merge on it.
4. A check still fails after 3 attempts.
5. A milestone (M0, M1, M2, ...) is completed: stop for an owner checkpoint. Summarise what now works and how to try it locally.
6. The usage limit is near: finish or pause cleanly (`/pause-task`) first.

## Final report

1. Tasks completed, with PR links.
2. Tasks waiting for the owner, and why.
3. Current milestone.
4. The exact next step for the owner.
