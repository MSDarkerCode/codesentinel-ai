---
name: finish-task
description: Finish a CodeSentinel task - final verification, ownership check, docs/CHANGELOG, handoff note, status update and PR.
argument-hint: <TASK-ID>
disable-model-invocation: true
---

Task: $ARGUMENTS

1. Run `tools/dev/verify.sh full` (and `tools/dev/verify.sh e2e` if `apps/**` changed). Everything must pass; if not, fix and repeat, or stop and report.
2. Check acceptance: print the task card (`python3 tools/delivery/next_task.py --show $ARGUMENTS`) and show, line by line, the evidence that each acceptance item is met.
3. `python3 tools/delivery/check_ownership.py --task $ARGUMENTS --base main`. Explain any violation or fix it.
4. Update docs the task touched: `.env.example` for new variables, the CHANGELOG line under Unreleased ending with the task ID (docs/delivery/CHANGELOG.md), contracts regenerated.
5. Write `docs/delivery/handoffs/$ARGUMENTS.md` using the template in docs/delivery/HANDOFF.md §3 (status, what was done with paths, evidence = verify summary, interfaces, decisions, known issues, next steps, watch-outs). Append one line to `docs/delivery/handoffs/<today YYYY-MM-DD>.md`.
6. `python3 tools/delivery/task_status.py $ARGUMENTS done` (the owner's PR review and merge is the final gate; if the owner rejects the PR, set it back with `task_status.py $ARGUMENTS in_progress`).
7. Commit: `git add -A && git commit -m "$ARGUMENTS: finish (handoff, changelog)"`.
8. Ask the owner before pushing. If they approve and `gh` is available: `git push -u origin HEAD` then `gh pr create --fill --title "$ARGUMENTS: <title>"`. Otherwise print the exact merge commands for the owner.
9. Remind the owner: review the PR, merge it on GitHub (squash), then `git switch main && git pull` and `/clear` before the next task.
