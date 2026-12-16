---
name: verify
description: Run the CodeSentinel quality gate (lint, types, unit, integration, contract, e2e smoke) and fix what fails. Use before finishing any task or when asked to test.
argument-hint: "[quick|full|e2e]"
---

1. Run `tools/dev/verify.sh $ARGUMENTS` (if no level was given, run `tools/dev/verify.sh full`). If Docker is not running for `full`/`e2e`, ask the owner to start Docker Desktop.
2. On failure: read the failing output, fix the cause in code or test (never skip or delete a test to pass), re-run the same level. Repeat until green or until the same failure repeats 3 times; then stop and report what you tried.
3. If the change touches the acceptance criteria of the current task, also run the exact acceptance command from `python3 tools/delivery/next_task.py --show <ID>`.
4. Report the summary block from verify.sh (passed / failed / skipped) word for word; it goes into the handoff note. Explain every "skipped" item.
