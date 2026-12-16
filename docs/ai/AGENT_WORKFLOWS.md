# Agent Workflows: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-13 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [AGENT_DESIGN](AGENT_DESIGN.md) · [TOOL_DEFINITIONS](TOOL_DEFINITIONS.md) · [MODEL_FALLBACK](MODEL_FALLBACK.md) · [GUARDRAILS](GUARDRAILS.md) |

---

## 1. Common Pre- and Post-Steps

Every AI request passes the same gates before and after the model call:

```
PRE  auth → feature flag (assist) → consent check (if code involved) → rate limit → budget reservation
     → scope binding → input validation → secret scrubbing → injection screen (if comments/strings present)
CALL workflow / agent loop (below)
POST schema validation → guardrail checks → grounding/acceptance checks → cache write → interaction log
     → budget settle → stream final event
```

Failures in PRE return the appropriate fallback or error ([MODEL_FALLBACK](MODEL_FALLBACK.md)); failures in POST trigger one repair attempt, then fallback.

---

## 2. WF-1 Explain (AF-1): workflow

```mermaid
sequenceDiagram
    autonumber
    participant UI
    participant O as Orchestrator
    participant C as Response cache
    participant RT as Retrieval
    participant L as LLM (Haiku 5.5)
    participant P as Post-checks

    UI->>O: explain(issueId)
    O->>O: PRE gates
    O->>C: get(key)
    alt hit
        C-->>O: explanation
    else miss
        O->>RT: retrieve(finding) → passages (≤5)
        O->>L: P-EXPLAIN (stream)
        L-->>UI: token stream (text fields)
        L-->>O: final JSON
        O->>P: schema · line refs · citations · grounding · FP-claim check
        alt pass
            O->>C: set(key, 7d)
        else fail once
            O->>L: P-REPAIR
            O->>P: re-check
        end
    end
    O-->>UI: final {explanation, citations, labels}
```

| Step | Detail |
|---|---|
| Streaming | The UI renders `what` and `why` as they stream; citations and checks are applied to the final JSON. If the post-check fails, the streamed text is replaced by the corrected or fallback version, with a notice |
| Grounding check | [HALLUCINATION_CONTROL §4](HALLUCINATION_CONTROL.md) |
| `possible_false_positive: true` | Shown as "The assistant thinks this may be a false positive because…" with a one-click "Mark as false positive" (feedback flow FR-MEM-01); never auto-suppressed |
| `injection_observed: true` | Shown as a notice next to the code; logged as a guardrail event |
| Fallback | Deterministic explanation (FR-AI-11) |

---

## 3. WF-2 Fix and Verify (AF-2): Fix Agent loop

### 3.1 State machine

```mermaid
stateDiagram-v2
    [*] --> Preflight
    Preflight --> Planning: gates pass
    Preflight --> Fallback: consent/budget/flag fail
    Planning --> Drafting: finding + code loaded
    Drafting --> Verifying: verify_patch(patch)
    Verifying --> Drafting: failed and attempts < 3
    Verifying --> Accepting: passed
    Verifying --> Escalating: failed and attempts = 3
    Escalating --> Drafting2: Sonnet 5.5 (once/day/finding)
    Drafting2 --> Verifying2: verify_patch
    Verifying2 --> Drafting2: failed and attempts < 2
    Verifying2 --> Accepting: passed
    Verifying2 --> NoFix: failed
    Accepting --> Done: acceptance checks pass
    Accepting --> NoFix: acceptance fails
    NoFix --> Done: guidance + "no verified fix"
    Fallback --> Done
```

### 3.2 Sequence (happy path)

```mermaid
sequenceDiagram
    autonumber
    participant UI
    participant R as AgentRunner
    participant L as Haiku 5.5
    participant T as Tools
    participant ML as ML /v1/verify-patch

    UI->>R: fix(issueId)
    R->>L: P-FIX + tools (cached prefix)
    L->>T: get_finding, get_unit_code (parallel)
    T-->>L: finding, fenced code
    L->>T: get_fix_examples(CWE-120, c)
    T-->>L: 3 examples
    L->>T: verify_patch(patched_unit)
    T->>ML: original + patched + target finding
    ML-->>T: passed=false (target remains line 14)
    T-->>L: report
    L->>T: verify_patch(revised)
    ML-->>T: passed=true, ver_…
    L->>T: submit_fix(status=verified, ver_…)
    R->>R: acceptance: hash(patched_unit) == ver.hash ∧ passed ∧ guardrails
    R-->>UI: diff view + explanation + "Verified by CodeSentinel analyzers"
```

### 3.3 UI events (SSE)

| Event | Payload |
|---|---|
| `assist.progress` | `{step: "reading finding" \| "looking up safe patterns" \| "checking patch (attempt 2/3)" \| "trying a stronger model"}` |
| `assist.result` | `{status, diff, explanation, citations, riskNotes, verification: {checks}}` |
| `assist.error` | `{code, message, fallback}` |

The diff is rendered from `original_unit` → `patched_unit` by the client; the copy button copies the patched unit. **No auto-apply** (FR-AI-08).

---

## 4. WF-3 Summary (AF-3): workflow

1. Load stored scan statistics (no code) → build `scan_summary` JSON (counts, top categories, top files, risk, degraded flag, model agreement).
2. Cache lookup by `scanId + promptVersion`.
3. Haiku 5.5 with P-SUMMARY (thinking disabled, effort low).
4. **Number check**: extract every number from `headline` and `body`; each must appear in `scan_summary` (exact match, or a percentage computed by code and supplied in the input). Any unknown number → repair once → template fallback.
5. Store on the scan (`scans.aiSummary`, with prompt version). For PR reviews, the summary is inserted into the PR summary comment below the deterministic counts.

---

## 5. WF-4 Triage (AF-4): async agent

```mermaid
flowchart LR
    A[POST /assist/triage] --> J[assist queue job]
    J --> P[Pre-work in code<br/>cluster findings · baseline priority]
    P --> S[Store clusters in Redis<br/>job-scoped, TTL 1h]
    S --> AG[Triage Agent loop<br/>≤ 8 turns]
    AG --> SUB[submit_triage]
    SUB --> CHK[Acceptance: ids exist · counts match · ≤ 8 items]
    CHK -->|pass| OUT[Store plan on scan · SSE completed]
    CHK -->|fail| FB[Deterministic triage]
```

| Detail | Setting |
|---|---|
| Clustering | Group by `fingerprint`, then by `category × cwe`; clusters with 1 finding below medium severity are folded into "Other" |
| Baseline priority | `max_risk × log(1 + count) × severity_weight`; given to the model as a reference |
| Agent freedom | May reorder vs. baseline with a stated reason; cannot add clusters |
| Progress | `assist.progress` events relayed through the job SSE channel |
| Retries | BullMQ 2 attempts; then deterministic plan |

---

## 6. WF-5 Ask CodeSentinel (AF-5): chat

```mermaid
sequenceDiagram
    autonumber
    participant UI
    participant O as Orchestrator
    participant RT as Router (Haiku)
    participant A as Chat Agent (Haiku)
    participant T as Tools
    participant M as Thread memory (Redis)

    UI->>O: message(threadId, text)
    O->>O: PRE gates (consent needed only if a tool will return code)
    O->>RT: P-CHAT-ROUTER(text)
    alt off_topic
        O-->>UI: short redirect message
    else unsafe
        O-->>UI: refusal (GUARDRAILS §6)
    else scan_question / security_concept / product_help
        O->>M: load last 8 turns + summary
        O->>A: P-CHAT + history + text
        loop ≤ 4 turns
            A->>T: read-only tools (scoped to this scan)
            T-->>A: results
        end
        A-->>O: ChatOutput
        O->>O: citation + scope checks
        O->>M: append turn; compact if > 8 turns
        O-->>UI: streamed answer + citations + action buttons
    end
```

---

## 7. WF-6 Lessons (AF-6): offline batch

1. Admin selects categories (or "all with ≥ N weakness records across users": aggregate counts only).
2. For each category: retrieve 8 passages (no user data) → P-LESSON → Message Batches API (Sonnet 5.5, 50% discount).
3. Automated checks: schema, citations valid, examples parse (tree-sitter), wrong-example triggers the expected rule and right-example does not (L1 check).
4. Human review in the admin console → publish → served from `lessons` collection, versioned.

---

## 8. Concurrency, Idempotency and Cancellation

| Concern | Handling |
|---|---|
| Duplicate clicks | Idempotency key per `(userId, feature, targetId)` for 30 s; second request attaches to the running stream |
| Concurrent runs per user | ≤ 2 interactive AI runs at once; ≤ 1 triage job queued/running |
| Cancellation | Client closes the stream or calls `POST /assist/runs/{id}/cancel` → abort signal → partial cost settled |
| Timeouts | Per-task totals ([MODEL_CONFIG §3](MODEL_CONFIG.md)); on timeout: best verified result or fallback |
| Restart safety | Interactive runs are not resumed (user retries); triage jobs resume from the last completed turn using the stored message history |

---

## 9. Error Paths (summary)

| Situation | WF-1 Explain | WF-2 Fix | WF-3 Summary | WF-4 Triage | WF-5 Chat |
|---|---|---|---|---|---|
| No consent | Deterministic explanation + consent prompt | Consent prompt | (no code: runs) | Runs without `get_unit_code` | Answers without code tools |
| Budget exhausted | Deterministic | "Daily AI limit reached" | Template | Deterministic | Message + facts card |
| Provider down | Deterministic | Unavailable + guidance | Template | Deterministic | Facts card |
| Guardrail reject | Repair → deterministic | Reject patch → continue loop or no-fix | Repair → template | Repair → deterministic | Repair → safe message |
| Retrieval down | Generate without citations ("general") | Continue without examples | n/a | Continue | Continue |
