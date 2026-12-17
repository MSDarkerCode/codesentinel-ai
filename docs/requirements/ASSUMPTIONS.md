# Assumptions: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DOC-11 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [CONSTRAINTS](CONSTRAINTS.md) · [OPEN_QUESTIONS](OPEN_QUESTIONS.md) · [USER_PERSONAS](USER_PERSONAS.md) · [SUCCESS_METRICS](SUCCESS_METRICS.md) |

---

## 1. Purpose

An **assumption** is something the plan treats as true without proof yet. Each one has a **validation method** and a **deadline**. If an assumption turns out false, the listed fallback applies and dependent documents are updated.

| Field | Meaning |
|---|---|
| Confidence | **H** high / **M** medium / **L** low that it is true |
| Impact | **H** = plan or architecture changes; **M** = a feature or target changes; **L** = minor adjustment |
| Validate by | Phase (P0–P8) or "Beta" |
| Status | `Unvalidated` → `Validated` / `Invalidated` / `Partially validated` |

**Priority rule:** validate **Low-confidence + High-impact** assumptions first (marked ⚠).

---

## 2. User & Market Assumptions

| ID | Assumption | Conf. | Impact | Validation method | Validate by | Fallback if false | Status |
|---|---|---|---|---|---|---|---|
| A-01 | Student developers (P1) value **explanations and learning insights** more than raw finding counts. | M | M | 5 short interviews + usability test of the issue detail panel | P4 | Shift emphasis to speed and coverage; simplify Insights | Unvalidated |
| A-02 | Professional developers (P2) will keep a PR bot enabled **if** the false-positive share is low enough (≈ ≤ 35%). | M | M | Beta: 3–5 developers on real repos; ask after 2 weeks | Beta | Default PR bot to Precision policy and high severity only | Unvalidated |
| A-03 | Tech leads (P3) find **trends and the repo heatmap** worth opening regularly. | L | L | Beta feedback; usage of heatmap and trend views | Beta | Keep views but deprioritize enhancements | Unvalidated |
| A-04 | Evaluators (P4) spend **under 10 minutes** and will not sign up, so **guest mode** is necessary. | H | M | 3 informal tests with peers acting as reviewers | P4 | Remove guest mode; use a recorded demo | Unvalidated |
| A-05 | **10–20 beta users** can be recruited from peers, college clubs and developer communities. | M | M | Recruit list with confirmed names before beta | P6 | Smaller beta (5) + more structured usability sessions | Unvalidated |
| A-20 | Users **re-analyze identical code** often enough for a ≥ 25% cache hit rate, and give feedback on ≥ 10% of viewed findings. | L | L | Beta event data | Beta | Lower cache-related targets; add a feedback nudge | Unvalidated |
| A-22 | Target users are **comfortable signing in with Google**. | H | L | Ask in interviews; watch sign-in drop-off | Beta | Add GitHub sign-in (would need a scope change, OOS-04) | Unvalidated |
| A-23 | The **snippet limit** (2,000 lines / 200 KB) covers nearly all snippet use; larger inputs go through upload. | H | L | Beta: count `PAYLOAD_TOO_LARGE` errors | Beta | Raise the limit or route large snippets to async jobs | Unvalidated |

---

## 3. ML & Data Assumptions

| ID | Assumption | Conf. | Impact | Validation method | Validate by | Fallback if false | Status |
|---|---|---|---|---|---|---|---|
| A-06 ⚠ | **Fine-tuning CodeBERT** on the chosen dataset is feasible within free notebook GPU limits (time per session, weekly quota). | M | H | Run 1 epoch on the full training set; time it; check checkpoint/resume works | P2 (Week 2) | Fine-tune on a subset, freeze lower layers, or use a smaller code model while keeping CodeBERT for embeddings | Unvalidated |
| A-07 | The Devign / CodeXGLUE split can be reproduced and the **published CodeBERT baseline** is a fair comparison point; label noise is manageable. | M | M | Reproduce the official split; compare class balance and our CodeBERT result | P2 | Report against our own baselines only, and explain why | Unvalidated |
| A-08 ⚠ | **Tree models on engineered features** add signal that CodeBERT lacks, so the ensemble is at least as good as the best single model. | M | H | Compare ensemble vs single models on validation; check error correlation | P2 | Use stacking; if still worse, present tree models as fast, explainable pre-filters and say so honestly | Unvalidated |
| A-19 | **Function-level context** is enough for useful predictions on real code. | M | M | Manual review of 50 predictions on real-world files | P3 | Add file-level features (imports, globals) to the tree models | Unvalidated |
| A-11 | **tree-sitter** reliably splits C, C++, Python and JavaScript into functions, including code with C macros. | M | M | Run the segmenter over 3 real repos per language; measure parse failures | P3 | Fall back to file-level analysis for files that fail to parse; log and show a notice | Unvalidated |
| A-12 | Licences of the chosen **static-rule sets** permit use in this non-commercial hosted tool. | M | M | Read each rule set's licence; record in `THIRD_PARTY_NOTICES` | P0 | Write own rules as tree-sitter queries for the top 20 patterns | Validated 2026-12-17 (D-013): registry rules not allowed; fallback adopted (own rules + Bandit + Semgrep engine) |

---

## 4. Performance & Infrastructure Assumptions

| ID | Assumption | Conf. | Impact | Validation method | Validate by | Fallback if false | Status |
|---|---|---|---|---|---|---|---|
| A-09 ⚠ | **ONNX + INT8** CodeBERT reaches p95 ≤ 250 ms per window on 2 vCPU (NFR-PERF-03) with ≤ 2 points F1 loss. | M | H | Benchmark script on the target host | P3 | Score tree models first and run CodeBERT only on units above a risk threshold; or use a distilled model | Unvalidated |
| A-10 | All three models fit in **2–4 GB RAM** with at least 2 worker processes. | H | M | Measure resident memory per worker | P3 | 1 model-holding worker + thread pool; or split CodeBERT into its own container | Unvalidated |
| A-13 ⚠ | **Free tiers** (database storage, Redis commands/memory, hosting hours) are enough for demo and beta traffic. | M | H | Check current provider limits; project usage from beta size × scans/user | P0 | Paid upgrade within C-BUD-01; reduce TTLs and stored data | Unvalidated |
| A-14 | **Cold starts** on free hosts can be hidden or explained well enough (warm-up, "waking up" message). | M | M | Measure cold-start time on the chosen host | P3 | Choose a host without sleep, or a low-cost always-on tier | Unvalidated |
| A-15 | **Atlas Vector Search** is available on the chosen cluster tier with enough index capacity. | L | L | Check tier features; create a test index | P6 | FAISS index inside the ML service for the reference corpus | Unvalidated |
| A-18 ⚠ | **Server-Sent Events** work end to end through the chosen web host and gateway host (no buffering, no early timeouts). | L | M | Spike: stream for 5 minutes through each host | P1 | Browser connects directly to the gateway's SSE endpoint with a short-lived token, or falls back to polling every 2 s | Unvalidated |

---

## 5. Platform & Policy Assumptions

| ID | Assumption | Conf. | Impact | Validation method | Validate by | Fallback if false | Status |
|---|---|---|---|---|---|---|---|
| A-16 | Using only **basic Google scopes** lets the app move to production status without a lengthy verification; testing status is enough for beta users. | M | M | Review current Google consent-screen requirements; configure early | P1 | Keep beta users on the test-user list; publish privacy policy and homepage early | Unvalidated |
| A-17 | **GitHub API limits** comfortably allow repo scans of ≤ 500 files and PR scans for beta volumes. | H | L | Count API calls per scan in testing | P5 | Fetch archives (tarball) instead of per-file requests; cache blobs by SHA | Unvalidated |

---

## 6. Project Assumptions

| ID | Assumption | Conf. | Impact | Validation method | Validate by | Fallback if false | Status |
|---|---|---|---|---|---|---|---|
| A-21 ⚠ | About **20 hours per week** are available for the project for 10 weeks. | M | H | Track hours weekly | Weekly | Cut R2 scope in this order: semantic search → PDF export → PR bot → heatmap | Unvalidated |

---

## 6a. AI Assumptions (Phase 3)

| ID | Assumption | Conf. | Impact | Validation method | Validate by | Fallback if false | Status |
|---|---|---|---|---|---|---|---|
| A-24 ⚠ | Claude Haiku 5.5 at low effort produces explanations that meet NFR-AI-04 | M | H | EV-EXPLAIN suite | P6 | Medium effort, or route explanations to Claude Sonnet 5.5 for hard categories | Unvalidated |
| A-25 ⚠ | The fix agent reaches a ≥ 60% verification pass rate within 3 attempts | L | M | EV-FIX suite | P7 | Show "no verified fix found" plus guidance; escalate more often to Sonnet 5.5 | Unvalidated |
| A-26 | At least half of beta users consent to sending code to the AI provider | M | M | Consent metrics | Beta | Lean on deterministic explanations and code-free features (lessons) | Unvalidated |
| A-27 | Voyage free token allowances cover indexing and beta queries | H | L | Usage metering | P6 | Lower dimensions; local voyage-4-nano for queries | Unvalidated |
| A-28 | voyage-4-nano on CPU embeds a query in ≤ 300 ms in the ML container | M | L | Benchmark | P6 | Use lexical-only retrieval when the hosted API is down | Unvalidated |
| A-29 | Knowledge-base source licences permit RAG use (OQ-26) | M | M | Licence review | P6 | Use own rule docs and own written guidance only | Unvalidated |

---

## 7. Validation Schedule

| Phase | Assumptions to validate |
|---|---|
| P0 (Week 1) | A-12, A-13 |
| P1 (Week 2) | A-16, A-18 |
| P2 (Weeks 2–4) | A-06, A-07, A-08 |
| P3 (Weeks 4–5) | A-09, A-10, A-11, A-14, A-19 |
| P4 (Week 6) | A-01, A-04 |
| P5 (Week 7) | A-17 |
| P6 (Week 8) | A-05, A-15 |
| Beta | A-02, A-03, A-20, A-22, A-23 |
| Weekly | A-21 |

---

## 8. Validation Log

| Date | ID | Result | Evidence | New status | Docs updated |
|---|---|---|---|---|---|
| | | | | | |
