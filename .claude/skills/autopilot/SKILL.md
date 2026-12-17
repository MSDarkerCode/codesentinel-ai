---
name: autopilot
description: Run ONE CodeSentinel task end to end (pick, start, plan, implement, review, verify, finish, PR, CI) without waiting for plan approval, stopping only for owner decisions. Owner-invoked only.
disable-model-invocation: true
---

Runs exactly one task, then stops and reports. Never chain into a second task.

## Owner-decision rule (stop and ask instead of continuing)

Stop, state the question and the options, and wait if the task or its plan involves any of:

1. a change to budget, or anything that needs a card or payment;
2. a new external account or secret;
3. security posture: stop only for weakening or relaxing a security control, exposing a new public endpoint, or changing auth, token or secret handling. Adding scanners, tests, CI security checks or stricter rules does NOT need a stop;
4. scope or requirements docs (`docs/requirements/**`), or a change to scope;
5. accepting or changing an ADR;
6. deleting data;
7. a breaking contract change.

For any other doc conflict: pick the documented recommendation, continue, and list it under **Assumptions (owner may override)** in the handoff note and in the PR body. Code-versus-doc conflicts that are not covered above still follow AGENTS.md section 9: state the assumption, do not silently pick.

## Never

Merge PRs, add or remove labels, push to `main`, force-push, create accounts, read `.env*` files, enter or handle secrets. Everything in AGENTS.md and CLAUDE.md still applies.

## 1. Pick

1. Sync first: if the working tree has uncommitted changes, stop and report them. Otherwise `git switch main && git pull --ff-only` before reading any task data.
2. Run the `/next-task` logic: `python3 tools/delivery/next_task.py` and `--progress`. If a task is `in_progress`, `review` or `blocked`, the recommendation is to finish or unblock it first; otherwise take the single recommended ready task.
3. If the task ID starts with `T-HUM-`: do NOT start it. Print its owner checklist (the `/owner-task` steps: `next_task.py --show <ID>`, referenced docs, numbered checklist, what to report back) and stop.
4. If `--show` prints `NOT READY`, stop and name the blocking dependency.

## 2. Start

1. Follow `/start-task` section 1 (load the card, handoffs of dependencies, relevant specs and `docs/testing/` plans; resume from `docs/delivery/handoffs/<ID>.md` if it exists).
2. `git switch main && git switch -c <branch printed by --show>`, then `python3 tools/delivery/task_status.py <ID> in_progress`.
3. Write the plan (files with owner roles, contract changes first, tests with IDs from `docs/testing`, proof commands, risks, assumptions) into `docs/delivery/handoffs/<ID>.md`. Map every acceptance line to a test or command.
4. Check the plan against the owner-decision rule. If it trips, stop and ask. Otherwise continue WITHOUT waiting for approval, whatever the task size.

## 3. Implement

- Small steps, tests with the code. Run `tools/dev/verify.sh quick` after each step and fix failures before moving on.
- Commit after each green step: `git add -A && git commit -m "<ID>: <what>"` (with the attribution line from the session reminder).
- Stay in the role's paths. If an out-of-lane file is unavoidable, note it for the handoff.
- If a new owner-decision item surfaces mid-task, stop and ask.

## 4. Review (size M, L, XL only)

1. Run the `/review` subagents in the foreground (never in the background): the `code-reviewer` subagent on `git diff main...HEAD`, plus `security-reviewer` when the diff touches auth, uploads, webhooks, AI guardrails, secrets or analyzers.
2. Fix every blocker and every should-fix item. Nits are optional.
3. Re-run `tools/dev/verify.sh quick`, then `tools/dev/verify.sh full`, plus `tools/dev/verify.sh e2e` when `apps/**` changed. Everything must pass; fix and repeat, or stop and report if it cannot be fixed.

For size S, skip the subagents but still run `verify.sh full` (and `e2e` when `apps/**` changed).

## 5. Finish

1. Follow `/finish-task` steps 2 to 6: acceptance evidence line by line, `python3 tools/delivery/check_ownership.py --task <ID> --base main`, `.env.example` and docs, the CHANGELOG line under Unreleased ending with the task ID, `docs/delivery/handoffs/<ID>.md` (HANDOFF §3 template, including an **Assumptions (owner may override)** section) and the daily handoff line, then `python3 tools/delivery/task_status.py <ID> done`.
2. Commit: `git add -A && git commit -m "<ID>: finish (handoff, changelog)"`.
3. `git push -u origin HEAD` (the task branch only), then `gh pr create` with the title `<ID>: <title>` and a body containing: task ID and title, summary, acceptance checklist with evidence, docs changed, contract changes, the handoff note, and **Assumptions (owner may override)**.
4. Wait for CI: `gh pr checks <PR> --watch`, or poll `gh pr checks` and `gh run view` until every check has finished. If a check fails, read its log (`gh run view <run> --log-failed`), fix on the task branch, re-run `verify.sh full`, commit, push, and wait again. Stop and report if the same check fails twice for a reason you cannot fix, or if the fix would trip the owner-decision rule.
5. Labels are the owner's. If `ownership` or `contracts` fails, report it factually (which files or changes) and leave the decision to the owner. Do not add, remove or apply any label.

## 6. Report (exactly 5 lines)

1. PR link.
2. Checks status (each check: pass, fail or pending).
3. Whether the `ownership-approved` label is needed and why (state it from the `check_ownership.py` result and the `ownership` check: which out-of-lane files, if any). Report only; never apply it.
4. Owner decisions or assumptions to confirm (the **Assumptions (owner may override)** list, and any stop-and-ask items).
5. Next task: the ID and title `/next-task` would now recommend, and the command to run. Do not start it.
