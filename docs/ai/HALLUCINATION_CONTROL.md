# Hallucination Control: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | AI-17 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [RAG_ARCHITECTURE](RAG_ARCHITECTURE.md) · [GUARDRAILS §7](GUARDRAILS.md) · [EVALUATION](EVALUATION.md) · NFR-AI-04, NFR-AI-05 |

---

## 1. What Counts as a Hallucination Here

| Type | Example | Severity |
|---|---|---|
| H1 Fabricated reference | Cites `CWE-9999` or a passage ID that wasn't provided | High |
| H2 Wrong location | "Line 42 copies the buffer" when the copy is on line 14, or line 42 doesn't exist | High |
| H3 Invented API / behaviour | Suggests `strcpy_safe()` (non-standard) as if it were standard C | High |
| H4 Contradicting the detector | "This code is safe" for a flagged unit without evidence | High |
| H5 Wrong numbers | Summary says "12 critical issues" when there are 2 | High |
| H6 Unverified fix presented as correct | Patch that doesn't resolve the finding | Critical (prevented by design) |
| H7 Unsupported generalization | "This always leads to remote code execution" | Medium |
| H8 Stale/incorrect guidance | Outdated advice not in the KB | Medium |

---

## 2. Strategy Overview

| Layer | Technique | Addresses |
|---|---|---|
| **Constrain inputs** | Provide exactly the finding, the unit and retrieved passages; numbers precomputed by code | H2, H5, H8 |
| **Constrain outputs** | Structured outputs with `citations`, `lines_referenced`, `numbers_used`, `insufficient_context` fields | H1, H2, H5 |
| **Instruct** | Cite or abstain; no invented APIs/CWEs; detector authority | H1, H3, H4, H7 |
| **Verify deterministically** | Citation, line, number, API and detector-authority checks (§4–§6) | H1–H5 |
| **Verify by execution of analyzers** | `verify_patch` with L1 detectors | H6 |
| **Measure** | Faithfulness and citation-precision judges, human spot checks | All |
| **Communicate uncertainty** | Labels, "general explanation" mode, risk notes | H7, H8 |

---

## 3. Grounding Sources (the only allowed "truth")

| Source | Authority for |
|---|---|
| L1 detector outputs (finding, severity, confidence, scores) | Whether code is flagged, how serious, where |
| The unit's code (as sent) | What the code does, identifiers, lines |
| Retrieved KB passages (with IDs) | Weakness descriptions, impact, mitigations, safe APIs |
| Scan statistics (computed by code) | All numbers in summaries/triage |
| Analyzer verification reports | Whether a patch resolves the finding |

The model's general knowledge may shape *phrasing*, but factual claims of types H1–H5 must be traceable to one of these.

---

## 4. Deterministic Grounding Checks (explanations and chat)

Run after generation (`O-2` to `O-5` in [GUARDRAILS §7](GUARDRAILS.md)):

| Check | Method | Fail action |
|---|---|---|
| **Citation existence** | Every ID in `citations` ∈ IDs of passages provided in this request | Repair once → fallback |
| **Citation usage** | Inline `[kb:…]` markers in text ⊆ `citations` | Repair |
| **Line validity** | Every number in `lines_referenced` and every "line N" mention ∈ [start_line, end_line] of the provided code | Repair |
| **Identifier grounding** | Code identifiers mentioned in backticks must appear in the code, the passages or an allow-list of standard-library APIs for the language | Repair; second failure → fallback |
| **CWE grounding** | Every `CWE-\d+` mentioned ∈ finding CWE ∪ passages' CWE tags | Repair |
| **Detector authority** | Regex + classifier for "safe / not vulnerable / false alarm" statements; allowed only when `possible_false_positive = true` with a non-empty reason citing lines | Reject → fallback |
| **Abstention honoured** | If `insufficient_context = true`, the UI shows the reason and the deterministic explanation instead of a partial answer | — |

### 4.1 Standard-API allow-lists

Maintained per language (e.g. C: `snprintf`, `strncpy`, `strlcpy` (flagged "platform-dependent"), `memcpy_s` (flagged "Annex K, optional"), `fgets`; Python: `subprocess.run` with list args, `shlex.quote`, `sqlite3` parameter binding; JavaScript: `textContent`, parameterized query helpers). APIs outside the code, passages and allow-list cause a repair request naming the unknown API.

---

## 5. Numbers (summaries and triage)

1. Code computes all statistics and passes them in `<scan_summary>` / cluster data.
2. The prompt requires copying numbers exactly and listing them in `numbers_used`.
3. The checker extracts every number in the text (digits and number words up to twenty) and verifies each is present in the source data (or is a percentage supplied by code).
4. Any mismatch → repair once → template summary.

Target: **0** unsupported numbers shown (EV-SUMMARY).

---

## 6. Fixes: Verification Instead of Trust

The Fix Agent's output is accepted only with a **server-issued, hash-bound, passing verification** ([TOOL_DEFINITIONS §4.5](TOOL_DEFINITIONS.md)):

| Verified | Not verified (stated in the UI) |
|---|---|
| Patched unit parses | Full functional correctness |
| Target finding no longer reported by the same detector | Behaviour for all inputs |
| No new high/critical findings | Performance |
| No banned constructs introduced | Compatibility with callers outside the unit |
| Same function signature | Tests passing |

EV-FIX additionally measures *semantic* correctness with an LLM judge and reference fixes, to catch patches that satisfy the detector without truly fixing the weakness (e.g. renaming a function to dodge a rule). Detector-gaming patterns found in evals become new `verify_patch` checks.

---

## 7. Abstention and Uncertainty UX

| Situation | User sees |
|---|---|
| No relevant passages (below threshold) | "General explanation (no reference material matched this finding)" and no citations |
| Model sets `insufficient_context` | Reason + deterministic explanation |
| Possible false positive | Clearly framed as the assistant's view with line evidence; the user decides via feedback |
| Fix not verified | "No verified fix found" + guidance; never a patch |
| Model-only finding (no rule) | Explanation says it is a learned prediction with confidence X, and focuses on the patterns the features indicate (SHAP top features passed as context when available) |

---

## 8. Measurement

| Metric | Definition | Target | Suite |
|---|---|---|---|
| Faithfulness | Supported claims ÷ all claims (judge) | ≥ 0.90 | EV-EXPLAIN, EV-CHAT |
| Citation precision | Citations that support their sentence ÷ all citations | ≥ 0.90 | EV-EXPLAIN |
| Line accuracy | Correct line references ÷ all line references | ≥ 0.98 | Automatic |
| Unknown-API rate | Outputs with an API outside allowed sources | ≤ 1% (after repair: 0 shown) | Automatic |
| Unsupported numbers shown | — | 0 | EV-SUMMARY |
| Detector-contradiction rate | Outputs rejected by O-5 ÷ outputs | ≤ 2% | Online |
| Verified-but-wrong fixes | Judge `correctness ≤ 2` among verified fixes | ≤ 5% | EV-FIX |

Judges are calibrated against 50 human-labelled items per suite (agreement target: Cohen's κ ≥ 0.7) before their scores gate releases ([EVALUATION §5](EVALUATION.md)).

---

## 9. Continuous Improvement

- Every repair or rejection is logged with the check name (no content), so frequent failure types are visible ([AI_OBSERVABILITY](AI_OBSERVABILITY.md)).
- User reports with reason `wrong` are reviewed; confirmed cases become new eval items (synthetic reproductions, not the user's code unless they opted in to sharing).
- KB gaps (frequent "no relevant passages" for a CWE) drive new rule docs or guidance chunks.
