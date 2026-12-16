---
name: owner-task
description: Prepare a human-owner (T-HUM) task for the owner - a precise checklist, links to the relevant docs, and what to record when done. Claude does not perform account, payment or secret steps.
argument-hint: <TASK-ID>
disable-model-invocation: true
---

1. `python3 tools/delivery/next_task.py --show $ARGUMENTS`; read the referenced docs (e.g. docs/operations/DEPLOYMENT.md §1, ENVIRONMENT_CONFIGURATION.md, DATASET_LICENSES.md, OPEN_QUESTIONS.md).
2. Write a numbered checklist for the owner: each account/console step, which values to create, where each secret goes (secret store or local `.env`, never git), and what decision text to record.
3. You MUST NOT create accounts, enter payment details, read `.env` files, or ask the owner to paste secrets into chat.
4. List what the owner should tell you afterwards (non-secret facts only: chosen host, region, decision outcome).
5. When the owner says it is done: record non-secret outcomes (DECISIONS.md entry, OPEN_QUESTIONS status, `.env.example` names), then `python3 tools/delivery/task_status.py $ARGUMENTS done` and commit on a branch `owner/$ARGUMENTS`.
