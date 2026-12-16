---
name: review
description: Review the current task branch against the specs with fresh eyes before finishing - correctness, tests, security, ownership.
disable-model-invocation: true
---

1. Get the diff: `git diff main...HEAD --stat` and `git diff main...HEAD`.
2. Use the code-reviewer subagent on the diff with the task ID and its referenced docs. If the diff touches auth, uploads, webhooks, AI guardrails, secrets or analyzers, also use the security-reviewer subagent.
3. Collect findings as a list: severity (blocker / should-fix / nit), file:line, the spec reference, the fix.
4. Fix blockers and should-fix items, re-run `tools/dev/verify.sh full`, and report what changed.
