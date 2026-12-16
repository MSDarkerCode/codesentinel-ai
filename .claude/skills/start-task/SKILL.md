---
name: start-task
description: Start one CodeSentinel task from tasks.json - read its card and specs, create the branch, plan, and implement with tests after approval.
argument-hint: <TASK-ID>
disable-model-invocation: true
---

Task: $ARGUMENTS

## 1. Load context (read, don't skim)
1. `python3 tools/delivery/next_task.py --show $ARGUMENTS`. If it prints `NOT READY`, stop and tell the owner which dependency blocks it.
2. If the task ID starts with `T-HUM-`, stop and tell the owner to run `/owner-task $ARGUMENTS` instead.
3. Read every handoff note it lists, then each referenced doc. Read only the sections relevant to this task, and say which you read.
4. Read the role reading list docs that apply, and the test plan(s) in `docs/testing/` for the code you will touch.
5. If `docs/delivery/handoffs/$ARGUMENTS.md` exists, this is a resumed task: continue from its "Next steps".

## 2. Branch and status
1. `git switch main && git switch -c <branch printed by --show>` (or `git switch <branch>` if it exists).
2. `python3 tools/delivery/task_status.py $ARGUMENTS in_progress`.

## 3. Plan, then wait
Write a plan with: files to create/change (with owner roles from tools/delivery/ownership.yaml), contract changes first, the tests to add (IDs from docs/testing), commands to prove acceptance, risks and open questions. Map every acceptance line of the task card to a test or command. For size S tasks you may proceed; otherwise STOP and wait for the owner to reply "approved" (or edits).

## 4. Implement
- Work in small steps; after each step run `tools/dev/verify.sh quick` and fix failures before moving on.
- Commit after each green step: `git add -A && git commit -m "$ARGUMENTS: <what>"`.
- Stay inside the paths this task's role owns; if you must touch another owner's path, note it for the handoff.
- If a spec is ambiguous or contradicts another, stop and ask; record the answer later in the handoff note.

## 5. When implementation is complete
Run `/verify` behaviour (`tools/dev/verify.sh full`, plus `e2e` when `apps/**` changed) and then tell the owner to run `/finish-task $ARGUMENTS`.
