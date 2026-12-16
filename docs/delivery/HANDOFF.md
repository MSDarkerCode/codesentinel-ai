# Handoff Protocol: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DEL-10 |
| Owner | DA-LEAD |
| Applies to | Every development agent session, every task completion, every pause |
| Related | [TASK_TEMPLATE](TASK_TEMPLATE.md) · [AGENT_ASSIGNMENTS §4](AGENT_ASSIGNMENTS.md) · [BLOCKERS](BLOCKERS.md) |

---

## 1. Why Handoffs Matter

AI agents start each session without memory of earlier sessions. Everything the next agent (or the same role in a new session) needs must be **written down in the repository**. A good handoff lets the next agent start productive work within minutes, without re-reading the whole codebase or re-deriving decisions.

---

## 2. When a Handoff Is Required

| Event | Handoff type | Where |
|---|---|---|
| Task completed (PR opened) | **Completion handoff** (§3) | PR description + daily log |
| Session ends mid-task | **Pause handoff** (§3, status "in progress") | Task branch `HANDOFF.md` note + daily log |
| Task blocked | **Blocked handoff** + BLOCKERS entry | Same |
| Work passes to another role (e.g. API → UI) | **Interface handoff** (§5) | PR description + contract/mocks |
| Agent instance replaced or role reassigned | **Transfer handoff** (all open tasks) | Daily log + PROGRESS note |

---

## 3. Handoff Note Template

```markdown
## Handoff: T-XXX-nnn <title>
- **From:** DA-xx (session YYYY-MM-DD HH:MM IST) → **To:** DA-yy / next session / HU-OWNER
- **Status:** done | in review | in progress (≈ N% ) | blocked (B-0xx)
- **Branch / PR:** task/T-XXX-nnn-slug · #PR

### What was done
- <bullet per meaningful change, with paths>

### Evidence
- Tests: <commands run + results summary>
- Metrics / screenshots: <links>

### Interfaces produced or changed
- <endpoint / schema / event / file format + contract path + version>
- Mocks/fixtures for consumers: <paths>

### Decisions made (and why)
- <small implementation decisions; anything bigger → DECISIONS.md / Proposed ADR>

### Known issues / limitations
- <what doesn't work yet, edge cases, TODOs with owners>

### Next steps
1. <ordered, concrete; first step should be doable immediately>

### Watch out for
- <gotchas: env vars, flaky tests, version pins, ordering constraints>

### Proposed new tasks (out of scope here)
- <title · why · suggested agent> (DA-LEAD decides whether to add them)
```

Keep it **short and specific**: links and paths rather than prose; no secrets, tokens, user code or real user data.

---

## 4. Daily Handoff Log

`docs/delivery/handoffs/<YYYY-MM-DD>.md` collects one line per agent per task each day (the async stand-up):

```markdown
# 2027-01-12
- DA-BE · T-GW-004 · done → PR #41 · next: T-GW-005 (needs ML contract v0.3 from DA-ML)
- DA-ML · T-MLS-004 · in progress 60% · ORT runner done; calibrators next
- DA-FE · T-WEB-005 · review · PR #39 · Monaco markers wired to mock results
- DA-QA · — · idle → picked T-QA-001 follow-ups
- HU-OWNER · T-HUM-007 · blocked B-005 (GPU quota) · retry tomorrow 09:00
```

DA-LEAD reads the log every review window and updates [BLOCKERS](BLOCKERS.md) and [PROGRESS](PROGRESS.md).

---

## 5. Interface Handoffs (cross-agent)

| Producer → Consumer | Required artefacts |
|---|---|
| DA-BE → DA-FE (new/changed endpoint) | Updated `packages/contracts/gateway.yaml`; regenerated TS types; MSW mock handlers; example success + error responses; note on auth/rate limits |
| DA-ML → DA-BE (ML endpoint/model set) | Updated `ml.yaml`; model-set version; latency numbers; fixture request/response pairs |
| DA-ML → DA-AI (verify-patch, local embedder) | Contract; pass/fail fixture pairs; performance notes |
| DA-DOC → DA-AI (rule docs) | Front-matter schema validation passing; list of new/changed rule IDs |
| DA-AI → DA-FE (assist events) | SSE event names and payload schemas; recorded event streams for UI tests |
| DA-INFRA → all (environment) | `.env.example` diff; deploy notes; new secrets list (names only) |
| Any → DA-QA | Acceptance criteria; test hooks (data-testids, seed scripts) |
| Any → HU-OWNER (decision) | Options, recommendation, impact, deadline (same shape as OPEN_QUESTIONS) |

**Contract-first rule:** a consumer may start as soon as the contract and mocks are merged, before the implementation lands.

---

## 6. Session Start Checklist (for the receiving agent)

1. Read the task card and its dependencies' handoff notes.
2. `git pull` and rebase the task branch; run the full local test suite once to see the baseline.
3. Check [BLOCKERS](BLOCKERS.md) for anything affecting the task.
4. Confirm the contract versions you depend on match the handoff notes.
5. Write a one-line "started" entry in today's handoff log.

## 7. Session End Checklist (for the handing-off agent)

1. Commit and push all work (WIP commits allowed on the task branch).
2. Write or update the handoff note (§3).
3. Update task status in `tasks_data.py` if it changed.
4. Add the daily log line (§4).
5. If blocked: BLOCKERS entry + status `blocked`.

---

## 8. Example (completion handoff)

```markdown
## Handoff: T-DB-002 Redis clients, key builders, TTL policy
- **From:** DA-BE (2026-12-30 18:10 IST) → **To:** DA-BE (T-GW-003), DA-AI (T-AI-006)
- **Status:** done · PR #12

### What was done
- apps/gateway/src/data/redis.ts: cmd/pub/sub clients (ioredis), TLS via REDIS_URL
- apps/gateway/src/data/keys.ts: typed key builders with `cs:{env}:` prefix
- apps/gateway/src/data/ttl.ts: `setWithTtl` helper; lint rule `no-raw-redis-set`

### Evidence
- `pnpm --filter gateway test` → 18 passed (Testcontainers redis:8)

### Interfaces produced
- `keys.rateLimit(subject, route)`, `keys.quota(uid, day)`, `keys.idem(uid, key)` …

### Decisions made
- Env prefix in keys (not DB index) because the managed provider exposes one DB.

### Known issues
- Pub/sub reconnect backoff not tuned yet (T-GW-011).

### Next steps
1. T-GW-003 can use `keys.*` and `setWithTtl` directly.

### Watch out for
- BullMQ requires `maxmemory-policy noeviction`; check the provider setting (INTEGRATIONS §5).
```
