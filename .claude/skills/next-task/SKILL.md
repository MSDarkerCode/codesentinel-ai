---
name: next-task
description: Show which CodeSentinel tasks are ready to start and recommend one. Use when the owner asks what to do next.
disable-model-invocation: true
---

1. Run `python3 tools/delivery/next_task.py` and `python3 tools/delivery/next_task.py --progress`.
2. If any task is `in_progress`, `review` or `blocked`, recommend finishing or unblocking it first.
3. Otherwise recommend ONE ready task: owner (`T-HUM-*`) tasks that unblock others first, then the earliest sprint, then the task on the critical path (docs/delivery/TASK_DEPENDENCIES.md).
4. Reply with: the recommended task ID and title, why, its size, and the exact next command for the owner (`/start-task <ID>` or `/owner-task <ID>`). Do not start it.
