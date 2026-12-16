# Model Fallback & Failure Handling: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-19 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [LLM_SPECIFICATION](LLM_SPECIFICATION.md) · [MODEL_CONFIG](MODEL_CONFIG.md) · [ERROR_HANDLING](../architecture/ERROR_HANDLING.md) · FR-AI-11, NFR-AI-09 |

---

## 1. Goals

1. **Every explanation request gets an answer** (NFR-AI-09): AI-generated when possible, deterministic otherwise.
2. **Never fall back to something less safe**: fallbacks may be less fluent, never less grounded or less private.
3. **Never send code to a provider the user has not consented to** (FR-AI-07), even during an outage.
4. Fail fast when a provider is clearly down (circuit breaker) instead of making users wait on timeouts.

---

## 2. Failure Taxonomy

| Code | Failure | Detected by | Typical cause |
|---|---|---|---|
| F1 | Rate limited (429) | HTTP status | Tier limits, bursts |
| F2 | Overloaded / server error (5xx, 529) | HTTP status | Provider capacity |
| F3 | Timeout (no first token in 10 s, or total timeout) | Client timer | Slow provider, long thinking |
| F4 | Truncated (`stop_reason = max_tokens`) | Response | Budget too small |
| F5 | Invalid structured output | Schema validation | Rare with structured outputs; still checked |
| F6 | Guardrail rejection | Post-filters ([GUARDRAILS](GUARDRAILS.md)) | Ungrounded claim, unsafe content, scope violation |
| F7 | Verification failure (fixes) | Patch verification ([AGENT_WORKFLOWS §3](AGENT_WORKFLOWS.md)) | Patch doesn't resolve or introduces findings |
| F8 | Retrieval unavailable | Embedding/rerank/vector errors | Atlas API or index issue |
| F9 | Budget exhausted | Budget service | Per-user or global cap reached |
| F10 | Consent missing | Consent service | User hasn't opted in |
| F11 | Model retired / ID invalid (404/400) | HTTP status | Lifecycle event |

---

## 3. Fallback Chains

### 3.1 AF-1 Explain

```
Haiku 5.5 (effort low)
  ├─ F1/F2/F3 → retry once (backoff 0.5–1.5 s, jitter)
  ├─ F4 → retry once with max_tokens × 1.5
  ├─ F5/F6 → retry once with "repair" instruction (P-EXPLAIN repair suffix)
  └─ still failing / breaker open / F9 / F10
        → DETERMINISTIC EXPLANATION (rule metadata + top KB passage + remediation)
```

Retrieval failure (F8) does **not** block generation: the explanation is generated from the finding and rule metadata alone, labelled "general explanation (no references available)". Without retrieval, citations are impossible, so the ground-check requires that the answer contains no external claims.

### 3.2 AF-2 Fix

```
Haiku 5.5 agent (≤ 3 verification attempts)
  └─ all attempts fail verification (F7) or F5/F6
        → Sonnet 5.5 agent (≤ 2 attempts, once per finding per day)
              └─ fail → "No verified fix found" + deterministic remediation guidance
Provider failures (F1–F3) at any step → retry once → breaker → "AI fixes temporarily unavailable" + deterministic guidance
```

**There is no deterministic code fix.** The system never shows an unverified patch (NFR-AI-05).

### 3.3 AF-3 Summary

```
Haiku 5.5 → (F1–F6 retry once) → TEMPLATE SUMMARY (numbers + top categories rendered from a fixed template)
```

### 3.4 AF-4 Triage (async job)

```
Haiku 5.5 agent → job retry (BullMQ, 2 attempts, exponential backoff)
  → DETERMINISTIC TRIAGE: cluster by CWE/category → rank by max risk × count → static effort estimates
```

### 3.5 AF-5 Chat

```
Haiku 5.5 → retry once → "Assistant is temporarily unavailable. Here are the scan's key facts:" + scan summary card
```

### 3.6 AF-6 Lessons (offline)

Generated ahead of time in batch and reviewed; runtime simply serves stored content. If no reviewed lesson exists for a category, the KB's top guidance chunk is shown.

### 3.7 Second provider (OQ-25, proposed)

| Task | Contains user code? | Second provider allowed? |
|---|---|---|
| Summary (AF-3) | No (findings metadata only) | ✅ Gemini Flash (paid tier) |
| Triage (AF-4), deterministic clustering input | No code in the prompt variant | ✅ |
| Lessons (AF-6) | No | ✅ |
| Explain (AF-1), Fix (AF-2), Chat (AF-5) | Yes | ❌ unless the user's consent explicitly names the second provider ([ADR-0035](../architecture/ADR/0035-ai-consent-and-provider-policy.md)) |

---

## 4. Rate-Limit Management

| Mechanism | Setting |
|---|---|
| Client-side token bucket per provider | Sized to 80% of the account's tier limits (RPM, input TPM, output TPM) |
| Priority | Interactive (explain, chat, fix) before background (triage, lessons) |
| 429 handling | Honour `retry-after`; never retry more than once interactively |
| Per-user limits | `assist` rate limit: 10 requests/min, 60/day † (in addition to budgets) |

---

## 5. Circuit Breakers

| Breaker | Opens when | Half-open after | Effect while open |
|---|---|---|---|
| `llm.anthropic` | ≥ 5 consecutive F1/F2/F3 or ≥ 50% failures in 60 s (min 10 calls) | 60 s | Interactive tasks go straight to deterministic fallbacks; jobs are delayed |
| `llm.google` (if enabled) | Same | 60 s | Non-code fallback unavailable |
| `embed.voyage` | ≥ 5 consecutive failures | 30 s | KB queries use local `voyage-4-nano` (same embedding space as the voyage-4 family); code-unit search disabled |
| `rerank.voyage` | ≥ 5 consecutive failures | 30 s | Skip reranking; use fusion order |

Breaker state is exported as metrics and shown on the admin AI view (FR-AI-12).

---

## 6. Deterministic Fallback Content

Built without any LLM, from data CodeSentinel already has:

| Output | Built from |
|---|---|
| **Deterministic explanation** | Rule `title` + `message` + `remediation`, CWE name and short description (KB), the finding's lines, and the top reranked KB passage (or the CWE's mitigation section if retrieval is down) |
| **Template summary** | `"{n} issues ({critical} critical, {high} high) across {files} files; risk {risk}/100. Most common: {top3 categories}. Highest-risk file: {file}."` |
| **Deterministic triage** | Groups by `category` → `cwe`; score = max risk × log(1 + count); effort by rule metadata (`effort: S/M/L`) |

Every fallback is labelled in the UI, e.g. "Standard explanation (AI unavailable)", so users know what they are reading.

---

## 7. Model Lifecycle

| Event | Action |
|---|---|
| New model released | Run evals in staging; adopt per [LLM_SPECIFICATION §8](LLM_SPECIFICATION.md) |
| Deprecation announced | Create migration ticket; evaluate replacement; switch ≥ 30 days before retirement |
| Retirement dates (current commitments) | Haiku 5.5: not sooner than 2027-10-07; Sonnet 5.5: not sooner than 2027-09-28. Review in 2027-06 |
| Unexpected 404 on model ID (F11) | Alert; automatically route to the configured `replacement` in `models.yaml` if one is set and has passed evals; otherwise deterministic fallback |

---

## 8. Testing

| Test | Method |
|---|---|
| Each failure F1–F11 | Fault-injection adapter (`FakeProvider`) returning the failure; assert the documented fallback |
| Breaker transitions | Unit tests with a fake clock |
| Consent during outage | With a second provider enabled and no consent naming it, code-bearing tasks never call it |
| Fallback labelling | UI tests check the label on every fallback path |
| Chaos drill (staging) | Block the Anthropic API host for 10 minutes; confirm NFR-AI-09 holds |
