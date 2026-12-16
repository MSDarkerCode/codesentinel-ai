---
name: pause-task
description: Pause a CodeSentinel task safely when the session or usage window is ending - commit work in progress and write a pause handoff.
argument-hint: <TASK-ID>
disable-model-invocation: true
---

1. Run `tools/dev/verify.sh quick` and note the result (it may fail mid-task; record that).
2. Write or update `docs/delivery/handoffs/$ARGUMENTS.md` with status "in progress (≈N%)", what is done, what is half-done (file paths and function names), the exact next 3 steps, and failing tests if any.
3. `git add -A && git commit -m "$ARGUMENTS: WIP (paused)"`. Do not push unless the owner asks.
4. Tell the owner: run `/clear`, then `/start-task $ARGUMENTS` to resume in a fresh session.
