# Blockers: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DEL-09 |
| Owner | DA-LEAD (triage) · Manav Sharma (resolution of owner items) |
| Last updated | 2026-12-17 |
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
| B-008 | ⚪ Watch | T-KB-001, T-KB-002, T-AI-001 – T-AI-016, T-WEB-017, T-WEB-019, T-HUM-013, T-HUM-016 (all `blocked`) | AI track deferred by owner decision: budget ₹0 and AI spend cap USD 0, LLM features off, embeddings and similar-code search deferred ([D-010](DECISIONS.md)). Not a defect: no release depends on these tasks | HU-OWNER | Revisit only if the owner changes D-010; on re-enable start with T-HUM-013 (embeddings via local voyage-4-nano) | — | 2026-12-17 |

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
| B-006 | 2026-12-17 | OQ-24 answered by D-010 (AI off); T-HUM-011 folded into D-010; OQ-26 moved to T-HUM-013 (deferred, B-008) | [D-010](DECISIONS.md) |
| B-007 | 2026-12-17 | Superseded: no Anthropic or Atlas model API key while the AI track is deferred (B-008) | [D-010](DECISIONS.md) |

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
