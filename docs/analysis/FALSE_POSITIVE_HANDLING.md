# False-Positive Handling

| Field | Value |
|---|---|
| Document ID | CA-10 |
| Version | 1.0 (Draft) |
| Owner | DA-BE (workflow) · DA-ML (rule tuning) · Manav Sharma (policy) |
| Date | 2026-12-16 |
| Related | [BUSINESS_LOGIC §5](../backend/BUSINESS_LOGIC.md) · [USER_MEMORY_LIFECYCLE](../data/USER_MEMORY_LIFECYCLE.md) · [STATIC_ANALYSIS_DESIGN §6](STATIC_ANALYSIS_DESIGN.md) · FR-MEM-01, FR-MEM-02, FR-MEM-05 · US-026 · SM-22 |

---

## 1. Where False Positives Come From

| Source | Example | Main defence |
|---|---|---|
| Rule without context | `strcpy` where the caller already checked the length | Predicates, measured confidence, user suppression |
| Heuristic predicate | "Non-literal argument" that is actually a constant | Fixture-driven rule tuning |
| Model over-flagging | Long, complex function flagged though safe | Calibration, policies, agreement display |
| Out-of-distribution language | Python function scored by C-trained models | Experimental label; Precision-only model findings (OQ-29) |
| Label noise in training data | Models learned noisy patterns | Honest model cards; rules first |

---

## 2. Prevention (before users see findings)

| Layer | Measure |
|---|---|
| Rules | Positive/negative fixtures; known-good suite; confidence threshold to ship; predicates for context ([STATIC_ANALYSIS_DESIGN §6](STATIC_ANALYSIS_DESIGN.md)) |
| Models | Calibration; thresholds per policy; candidates tagged with `min_policy` |
| Display | Agreement shown; experimental label; minimum-severity preference; quality findings hidden by default |
| Dedupe | One finding per rule per range; fast rule preferred over deep-tier duplicate |

---

## 3. User Workflow

| Step | UI | Effect (BR-5) |
|---|---|---|
| 1 | Issue drawer → **False positive** (key `2`), optional note | Issue status `false_positive`; feedback stored |
| 2 | "Also hide this in future scans" (checked by default) | Suppression `(userId, fingerprint)` created |
| 3 | Toast with **Undo** (5 s) | Reverts steps 1–2 |
| 4 | Later: filter "Show suppressed" → **Unsuppress** | Suppression removed; issue back to `open` |

Other verdicts: **Confirm** (true positive), **Won't fix** (accepted risk, still visible, not counted as open).

### 3.1 Suppression semantics

| Property | Rule |
|---|---|
| Scope | Per user, per fingerprint; never affects other users |
| Matching | Fingerprint is stable under renames, moves and reformatting (ADR-0015); it changes if the code pattern changes, so a real change gets re-checked |
| Effect | Excluded from risk, counts, weaknesses, exports (unless requested) and PR comments; still stored and visible on request |
| Model findings | Fingerprint uses a fixed category, so suppressions survive model-set updates ([INFERENCE_PIPELINE §6.4](../ml/INFERENCE_PIPELINE.md)) |
| Lifetime | Survives scan deletion; removed by unsuppress or account deletion |

Not in scope: inline suppression comments in source code (e.g. `// codesentinel-ignore`), team-wide suppressions. Both are candidate R3+ features.

---

## 4. Policy Switch as a Noise Control

A user who sees too many model findings can switch to **Precision** (fewer, more certain) instantly, without re-analysis, and make it the default ([CONFIDENCE_SCORING §3](CONFIDENCE_SCORING.md)).

---

## 5. Feedback Loop to the Detectors

| Signal | Computed from | Used for |
|---|---|---|
| False-positive share per rule | `feedback` verdicts grouped by `ruleId` (≥ 10 verdicts) | Weekly beta review; rules > 50% FP are reworked, downgraded or disabled in the next pack |
| False-positive share for model findings, by `min_policy` and language | Verdicts on `source: ensemble` | Threshold review; evidence for OQ-29 |
| Perceived FP share | Survey + verdicts | SM-22 (≤ 35%) |
| Feedback export | `POST /admin/feedback-exports` (FR-MEM-05) | Offline analysis; **not** used for retraining in this project |

Rule changes follow the pack release process ([STATIC_ANALYSIS_DESIGN §5](STATIC_ANALYSIS_DESIGN.md)) and create a new model set.

---

## 6. Metrics

| Metric | Definition |
|---|---|
| `feedback_verdicts_total{verdict,source,rule}` | Counter |
| FP rate per rule | `false_positive / (confirmed + false_positive)` per rule |
| Suppressions per active user | Distribution; spikes suggest a noisy rule |
| Undo rate | Undos ÷ verdicts (UX signal) |

---

## 7. Tests

| Test | Command |
|---|---|
| Suppression hides the same finding in a re-analysis of renamed code | `pnpm --filter gateway test:int -- suppression-rename` |
| Suppressed findings excluded from risk/counts/PR comments | `pnpm --filter gateway test:int -- suppression-effects` |
| Undo restores status and removes suppression | `pnpm --filter gateway test:int -- feedback-undo` |
