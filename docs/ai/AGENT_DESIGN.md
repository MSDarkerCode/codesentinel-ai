# Agent Design: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-11 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [TOOL_DEFINITIONS](TOOL_DEFINITIONS.md) · [AGENT_WORKFLOWS](AGENT_WORKFLOWS.md) · [GUARDRAILS](GUARDRAILS.md) · [ADR-0032](../architecture/ADR/0032-agents-bounded-read-only-tools.md) |

---

## 1. Philosophy

| # | Principle | Consequence |
|---|---|---|
| AD-1 | **Workflow unless branching is needed** | Explain, summary and lessons are fixed pipelines. Only fix, triage and chat are agent loops. |
| AD-2 | **Code is the supervisor** | Orchestration, limits, retries, escalation and acceptance are deterministic code. The LLM chooses tool calls *within* a loop; it never decides policy. |
| AD-3 | **Single agent per task** | No multi-agent chat between LLMs. Fewer failure modes, easier evaluation, lower cost. |
| AD-4 | **Read-only, allow-listed tools** | Agents can read scan data, search the KB and run analyzers. Nothing writes to user repos, sends messages, or executes user code. |
| AD-5 | **Verified completion** | An agent's final answer is accepted only if code-level checks pass (fix verification, number checks, citation checks). |
| AD-6 | **Bounded everything** | Turn, tool-call, time, token and cost limits per run ([MODEL_CONFIG §7](MODEL_CONFIG.md)). |
| AD-7 | **Scoped access** | An agent run is bound to one user and one scan (or one finding); tools enforce the scope server-side. |
| AD-8 | **Human decides** | Outputs are suggestions; users choose to copy/apply them outside CodeSentinel. |

---

## 2. Agent and Workflow Roster

| ID | Name | Type | Feature | Trigger | Model | Tools |
|---|---|---|---|---|---|---|
| AG-1 | **Fix Agent** | Agent loop | AF-2 | User clicks "Suggest fix" | Haiku 5.5 → Sonnet 5.5 | get_finding, get_unit_code, search_knowledge, get_fix_examples, verify_patch, submit_fix |
| AG-2 | **Triage Agent** | Agent loop (async job) | AF-4 | User clicks "Build fix plan" on a repo scan | Haiku 5.5 | get_scan_summary, list_clusters, get_cluster, get_unit_code, search_knowledge, submit_triage |
| AG-3 | **Chat Agent** | Agent loop per message | AF-5 | User sends a chat message | Haiku 5.5 | get_scan_summary, list_findings, get_finding, get_unit_code, search_knowledge |
| WF-1 | Explainer | Workflow | AF-1 | User opens an explanation | Haiku 5.5 | (none: retrieval done by code) |
| WF-3 | Summarizer | Workflow | AF-3 | Scan completes (lazy, on first view) | Haiku 5.5 | (none) |
| WF-6 | Lesson writer | Offline workflow | AF-6 | Admin runs batch | Sonnet 5.5 (Batch) | (none) |
| — | Router / guard classifiers | Single call | AF-5, guardrails | Per request | Haiku 5.5 | (none) |

---

## 3. AG-1 Fix Agent

| Aspect | Specification |
|---|---|
| **Role** | Propose the smallest safe change to one unit that removes one finding |
| **Goal** | A patch that passes `verify_patch` and preserves behaviour for valid inputs |
| **Inputs** | `issueId` (scope: that finding's scan and unit) |
| **Context** | P-FIX system prompt; finding; unit code (fenced); retrieved guidance and fix examples on demand |
| **Tools** | get_finding, get_unit_code, search_knowledge, get_fix_examples, verify_patch, submit_fix |
| **Output** | `submit_fix` → `{status: "verified" \| "no_verified_fix", patched_unit, verification_id, explanation, citations, risk_notes}` |
| **Acceptance (code)** | `status = verified` **and** `verification_id` refers to a passing verification of exactly `sha256(patched_unit)` **and** guardrail checks pass |
| **Limits** | ≤ 6 Haiku turns, ≤ 3 verifications, ≤ 12 tool calls, ≤ 45 s, ≤ USD 0.05; then one Sonnet escalation (≤ 2 verifications) at most once per finding per day |
| **Escalation trigger** | Haiku exhausted verifications, or submitted `no_verified_fix` with reason other than "fix requires changes outside this unit" |
| **Failure output** | "No verified fix found" + deterministic remediation guidance |
| **Human in loop** | User reviews diff; copy button; never auto-applied (FR-AI-08) |
| **Main risks** | Plausible but wrong patch → L1 verification + scope checks; injection in code → guardrails |

---

## 4. AG-2 Triage Agent

| Aspect | Specification |
|---|---|
| **Role** | Turn many findings into a prioritized plan (≤ 8 items) |
| **Pre-work (code)** | Cluster findings by `fingerprint` and by `category × cwe`; compute per-cluster counts, files, max risk, severity mix; deterministic priority score as a baseline |
| **Inputs** | `scanId` (repo or upload scan, completed) |
| **Tools** | get_scan_summary, list_clusters, get_cluster, get_unit_code (≤ 5 calls), search_knowledge, submit_triage |
| **Output** | `submit_triage` → ordered items `{title, clusterIds, files, count, why_priority, effort: S\|M\|L, effort_reason, first_step, citations}` |
| **Acceptance (code)** | Every `clusterId` exists; counts/files copied match cluster data; ≤ 8 items; each cluster appears at most once |
| **Limits** | ≤ 8 turns, ≤ 25 tool calls, ≤ 120 s, ≤ USD 0.03 |
| **Runs in** | Gateway worker, `assist` queue (async), progress via SSE |
| **Failure output** | Deterministic triage ([MODEL_FALLBACK §6](MODEL_FALLBACK.md)) |

---

## 5. AG-3 Chat Agent

| Aspect | Specification |
|---|---|
| **Role** | Answer questions about one scan the user owns |
| **Pre-step** | Router (P-CHAT-ROUTER): `scan_question` / `security_concept` / `product_help` → agent; `off_topic` → polite redirect; `unsafe` → refusal ([GUARDRAILS §6](GUARDRAILS.md)) |
| **Tools** | get_scan_summary, list_findings, get_finding, get_unit_code (consent required), search_knowledge |
| **Memory** | Thread in Redis: last 8 turns + compact summary ([MEMORY_DESIGN §3](MEMORY_DESIGN.md)) |
| **Output** | `ChatOutput` (answer, citations, suggested actions) |
| **Acceptance (code)** | Cited finding IDs belong to the scan; cited KB IDs exist; suggested actions valid |
| **Limits** | ≤ 4 turns and ≤ 6 tool calls per message; ≤ 30 s; thread ≤ 40 messages; ≤ USD 0.01 per message |

---

## 6. Runtime Architecture

```mermaid
flowchart TB
    subgraph Gateway
        API[assist routes] --> RUN[AgentRunner]
        RUN --> POL[Policy: limits · scope · budget · consent]
        RUN --> LLM[LLM client]
        RUN --> TR[Tool router]
        TR --> H1[scan tools<br/>MongoDB/Redis]
        TR --> H2[knowledge tools<br/>retrieval service]
        TR --> H3[analyzer tools<br/>ML service]
        RUN --> ACC[Acceptance checks]
        RUN --> EVT[Event stream → SSE]
        RUN --> LOG[ai_interactions + traces]
    end
```

### 6.1 AgentRunner (sketch)

```ts
async function runAgent(spec: AgentSpec, scope: RunScope, input: unknown, sink: EventSink) {
  const run = await policy.open(spec, scope);                         // budget reservation, consent check, limits
  const messages: Message[] = [spec.renderUser(input)];
  for (let turn = 0; turn < spec.limits.maxTurns; turn++) {
    const res = await llm.generate({ task: spec.task, model: run.model, system: spec.system,
                                     tools: spec.tools, messages, effort: spec.effort,
                                     maxTokens: spec.maxTokens, metadata: run.meta }, { signal: run.signal });
    run.account(res);                                                  // tokens, cost, time → may throw LimitExceeded
    messages.push(res.assistantMessage);
    if (!res.toolCalls?.length) return run.finishWithoutTool(res);    // agents must end via a submit_* tool
    const results = await Promise.all(res.toolCalls.map(c => tools.execute(c, scope, run)));  // validated, scoped
    sink.emit({ type: "progress", step: summarizeForUser(res.toolCalls) });
    const final = results.find(r => r.terminal);
    if (final) return acceptance.check(spec, final, run) ? run.accept(final) : run.rejectOrEscalate(final);
    messages.push(toolResultMessage(results));
  }
  return run.limitReached();
}
```

Key behaviours:

- **Terminal tools** (`submit_fix`, `submit_triage`) end the run; the chat agent ends with a structured text answer.
- **Parallel tool calls** are executed concurrently when all are read-only lookups.
- **History trimming**: when the message history exceeds the turn budget, older tool results are replaced with short summaries (keeping IDs).
- **Cancellation**: user cancel → `AbortSignal` aborts the in-flight model call and pending tools; budget reservation settled.

---

## 7. Safety Model for Agents

| Threat | Control |
|---|---|
| Injection in code makes the agent call tools for another user/scan | Tools take IDs, but scope is checked server-side against `RunScope` (userId, scanId, issueId); out-of-scope → error result |
| Agent loops forever / costs explode | Hard limits on turns, tool calls, time, cost ([MODEL_CONFIG §7](MODEL_CONFIG.md)) |
| Agent fakes verification | `verification_id` is server-issued and bound to the patch hash; the model cannot forge it |
| Agent writes harmful code (e.g. adds `system()` call) | `verify_patch` rejects new dangerous APIs/imports; output guardrails re-check |
| Agent leaks data in answers | No secrets or other users' data are reachable through tools; outputs pass redaction checks |
| Excessive code exposure | `get_unit_code` returns only units in scope; at most N calls per run; consent required |

Full guardrail catalogue: [GUARDRAILS](GUARDRAILS.md).

---

## 8. Observability per Run

Every run records: agent ID, prompt version, model(s), turns, tool calls (names, durations, outcome codes), verification attempts and results, escalation flag, tokens (input/output/cached), cost, wall time, outcome (`accepted` / `no_verified_fix` / `limit_reached` / `error` / `cancelled`) ([AI_OBSERVABILITY §3](AI_OBSERVABILITY.md)).

---

## 9. Evaluation per Agent

| Agent | Suite | Primary metrics |
|---|---|---|
| AG-1 Fix | EV-FIX | Verified rate, judge correctness ≥ 4/5 rate, avg turns, cost per verified fix |
| AG-2 Triage | EV-TRIAGE (30 repo scans) | Judge plan quality, fidelity (counts/files match), cost |
| AG-3 Chat | EV-CHAT (100 Q&A on fixed scans) + EV-INJ | Answer faithfulness, citation precision, refusal correctness, injection resistance |

Details: [EVALUATION](EVALUATION.md).
