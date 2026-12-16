# Blockers: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DEL-09 |
| Owner | DA-LEAD (triage) · Manav Sharma (resolution of owner items) |
| Last updated | 2026-12-16 |
| Related | [PROGRESS](PROGRESS.md) · [HANDOFF](HANDOFF.md) · [DECISIONS](DECISIONS.md) · [requirements/OPEN_QUESTIONS](../requirements/OPEN_QUESTIONS.md) |

---

## 1. Definitions

| Term | Meaning |
|---|---|
| **Blocker** | Something that stops a task from progressing and that the assigned agent cannot resolve within its permissions |
| **Risk** | Something that *may* block later; tracked in plan/architecture risk tables, not here |
| **Severity** | 🔴 **Critical**: blocks a critical-path task or a milestone · 🟠 **High**: blocks a task this sprint · 🟡 **Medium**: blocks a later task · ⚪ **Watch**: expected blocker if not handled by a date |

Rules:
- Log within the same working session the blocker is found; set the task to `blocked`.
- Every blocker has **one owner** and a **next action with a date**.
- Critical blockers are raised to the owner immediately (not at the next review window).
- Resolved blockers move to §4 with the resolution and a link (PR, decision, ADR).

---

## 2. Active Blockers

| ID | Severity | Blocked tasks | Description | Owner | Next action | Due | Opened |
|---|---|---|---|---|---|---|---|
| B-001 | ⚪ Watch | T-INF-001 and everything after it | Accounts and repository not created yet (GitHub repo with branch protection, Atlas, Redis provider, Vercel) | HU-OWNER | Complete T-HUM-001 on day 1 of S1 | 2026-12-21 | 2026-12-16 |
| B-002 | ⚪ Watch | T-AUTH-001 | Google OAuth clients and consent screen (testing mode) not created | HU-OWNER | T-HUM-005 early in S2 | 2026-12-28 | 2026-12-16 |
| B-003 | ⚪ Watch | T-MLD-002, T-MLS-003, T-MLS-007 | Dataset and rule-set licences not yet approved (A-12, C-BUS-04) | HU-OWNER (DA-SEC prepares memo) | T-RUL-001 memo → T-HUM-004 approval | 2026-12-27 | 2026-12-16 |
| B-004 | ⚪ Watch | T-INF-006, T-INF-007 and deploys | Container host not chosen (OQ-09) | HU-OWNER | Hosting spike T-INF-005 → decision T-HUM-003 | 2026-12-27 | 2026-12-16 |
| B-005 | ⚪ Watch | T-MLD-006, T-MLD-007 → M1 | Free GPU notebook access/quota for CodeBERT training unconfirmed (A-06) | HU-OWNER | Confirm notebook account + quota before S3; plan sessions | 2027-01-03 | 2026-12-16 |
| B-006 | ⚪ Watch | T-KB-001, T-AI-* (S7–S9) | AI scope (OQ-24) and KB licences (OQ-26) undecided | HU-OWNER | T-HUM-011 at start of S7 | 2027-02-01 | 2026-12-16 |
| B-007 | ⚪ Watch | T-AI-002 onward | Anthropic API credits/key and Atlas model API key not set up | HU-OWNER | T-HUM-013 in S7 (minimum credit purchase applies) | 2027-02-03 | 2026-12-16 |

No blockers are currently stopping work (implementation has not started). B-001 becomes 🔴 if not cleared on 2026-12-21.

---

## 3. Blocker Template

```markdown
| B-0xx | 🔴/🟠/🟡/⚪ | T-…, T-… | <what is blocked and why, 1–2 sentences; no secrets> | <DA-xx or HU-OWNER> | <concrete next action> | <YYYY-MM-DD> | <YYYY-MM-DD> |
```

Agents also add a short note to the task's handoff log:

```text
BLOCKED T-XXX-nnn since <time>: <reason>. Tried: <what>. Need: <decision/access/info> from <owner>. Logged as B-0xx.
```

---

## 4. Resolved Blockers

| ID | Resolved | Resolution | Link |
|---|---|---|---|
| — | — | — | — |

---

## 5. Common Blocker Playbook

| Blocker type | First response |
|---|---|
| Missing access / secret | Owner task `T-HUM-*`; agent continues with mocks if possible |
| Contract disagreement between agents | DA-LEAD convenes; DA-BE owns the contract PR; dependants pause or mock |
| Failing upstream (provider outage) | Use fallbacks/mocks; switch to non-dependent ready task |
| Spec ambiguity | Check docs + ADRs; if still unclear, propose an answer in the PR and ask the owner (don't guess silently) |
| Flaky test | Quarantine with an issue and owner; never delete the test |
| Dependency licence/audit failure | DA-SEC review; alternative package or ADR |
| Scope creep found mid-task | Note as proposed new task in handoff; don't expand the PR |
