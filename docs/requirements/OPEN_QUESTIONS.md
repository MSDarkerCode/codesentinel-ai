# Open Questions: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DOC-12 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [SCOPE](SCOPE.md) · [ASSUMPTIONS](ASSUMPTIONS.md) · [CONSTRAINTS](CONSTRAINTS.md) |

---

## 1. How to Use This Document

Each open question needs a **decision**. A recommendation is given where one is clear; the owner decides. When a question is resolved, record the decision in §4 and, for significant technical choices, write an ADR (Architecture Decision Record).

| Field | Meaning |
|---|---|
| Impact | **H** blocks architecture or a release; **M** affects a feature; **L** cosmetic or easily changed |
| Decide by | Phase in which the answer is needed |
| Status | `Open` → `Decided` / `Deferred` / `Dropped` |

---

## 2. Summary

| ID | Question | Area | Impact | Decide by | Status |
|---|---|---|---|---|---|
| OQ-01 | What is the confirmed monthly budget ceiling? | Budget | M | P0 | Open |
| OQ-02 | Which dataset(s) and split will be used for training and benchmarking? | ML | H | P2 | Proposed → ADR-0011 |
| OQ-03 | Should TypeScript and Java be supported in R1 (rules only)? | Scope | M | P1 | Decided → ADR-0025 |
| OQ-04 | JWT sessions or database/Redis sessions? | Auth | M | P1 | Decided → ADR-0006 |
| OQ-05 | Ensemble method: weighted average or stacking? | ML | M | P2 | Proposed → ADR-0010 |
| OQ-06 | GitHub App or OAuth App + token for repository access? | Integration | M | P5 | Decided → ADR-0013 |
| OQ-07 | How should live progress reach the browser given hosting limits? | Architecture | H | P1 | Proposed → ADR-0008 |
| OQ-08 | What are the final numeric limits (snippet size, rate limit, quota, file cap)? | Platform | M | P8 | Open |
| OQ-09 | Which host for the gateway, worker and ML service? | Infra | H | P0 | Decided → ADR-0021 (Render free; memory gate pending) |
| OQ-10 | How should past scans be shown when source code is not stored? | Product / Privacy | M | P4 | Proposed → ADR-0014 |
| OQ-11 | What exact formula produces the 0–100 risk score? | ML / Product | M | P3 | Proposed → ADR-0016 |
| OQ-12 | Semgrep rule packs, custom tree-sitter rules, or both? | Analysis | M | P0 | Decided → ADR-0012, D-013 (own rules + Bandit + Semgrep engine) |
| OQ-13 | Which attribution method for CodeBERT on CPU? | ML | M | P6 | Proposed → ADR-0017 |
| OQ-14 | How should issue fingerprints be computed to survive small edits? | Memory | M | P4 | Proposed → ADR-0015 |
| OQ-15 | Is a per-IP limit enough to stop guest-mode abuse? | Security | L | P4 | Open |
| OQ-16 | Atlas Vector Search or a FAISS index for similar-code search? | Search | L | P7 | Proposed → ADR-0018 |
| OQ-17 | What privacy notice and terms are needed before public launch? | Legal | M | P8 | Open |
| OQ-18 | Which monorepo tooling? | DevEx | L | P0 | Decided → ADR-0004 |
| OQ-19 | Which LLM provider (if any) for the R3 fix-suggestion feature, and how is consent handled? | R3 | L | Post-launch | Proposed → ADR-0028 |
| OQ-20 | How will beta testers be recruited and how will feedback be collected? | Product | M | P6 | Open |
| OQ-21 | Which analytics approach for success metrics? | Product | L | P4 | Decided → ADR-0020 |
| OQ-22 | How will PDF reports be generated? | Export | L | P7 | Decided → ADR-0019 |
| OQ-24 | Should FR-AI-01 (explanations) and the AI safety requirements FR-AI-07–11 be promoted into R2? | Scope | M | P6 | Open |
| OQ-25 | Should a second LLM provider be used as an outage fallback, and for which (code or non-code) tasks? | AI / Privacy | M | P7 | Open |
| OQ-26 | Do the licences of the knowledge-base sources (CWE, OWASP Cheat Sheets, dataset fix pairs) permit RAG use and excerpt display? | Legal | M | P6 | Open |
| OQ-27 | Which embedding model wins the bake-off for code units: voyage-code-4 or the voyage-4 family? | AI | M | P6 | Open |
| OQ-28 | Is "Ask CodeSentinel" chat worth building, or are explanations and summaries enough? | Product | L | Post-launch | Open |
| OQ-29 | How should model findings be presented for Python and JavaScript, where training data is C/C++ only? | ML / Product | M | P3 | Open |
| OQ-30 | How should the browser receive streamed AI responses: direct to the Gateway with a scoped stream token, or through the web BFF? | Architecture | M | P6 | Open |
| OQ-23 | NFR-SCAL-04 (1M issues) exceeds free-tier database storage: paid tier, retention policy or leaner issues? | Data / Budget | M | Before S2 | Open |

---

## 3. Details

### OQ-01: Budget ceiling
- **Context:** C-BUD-01 sets ₹0 target and a planning ceiling of ₹1,000/month.
- **Options:** (a) strictly ₹0; (b) up to ₹1,000/month; (c) higher for a limited launch window.
- **Recommendation:** (b), spending only if a free-tier limit blocks the beta (A-13).
- **Affects:** C-BUD-01, OQ-09, NFR-COST-01.

### OQ-02: Dataset and split
- **Context:** Devign (CodeXGLUE defect detection) has an official split and a published baseline; Big-Vul adds CVE/CWE metadata but different distributions.
- **Options:** (a) Devign only with the official split; (b) Devign + Big-Vul, deduplicated, own split; (c) train on both, benchmark on the Devign test split only.
- **Recommendation:** (c): comparable headline numbers plus more training variety; report both setups if time allows.
- **Affects:** FR-ML-04 – FR-ML-06, SM-06, SM-08, A-07.

### OQ-03: TypeScript and Java in R1
- **Context:** C-TEC-08 limits ML coverage; rules for TS/Java exist in common rule packs.
- **Options:** (a) R1 = C, C++, Python, JS only; (b) add TS/Java as "rules + metrics only" in R1; (c) add in R2.
- **Recommendation:** (c): keep R1 small; add TS (closest to JS) first in R2.
- **Affects:** FR-ANL-03, SCOPE §5.

### OQ-04: Session strategy
- **Decision (2026-12-18):** Accepted with amendments, [ADR-0006](../architecture/ADR/0006-better-auth-and-gateway-jwt.md) and [D-014](../delivery/DECISIONS.md).
- **Update (Phase 2):** the auth library is now **Better Auth** ([ADR-0006](../architecture/ADR/0006-better-auth-and-gateway-jwt.md)); sessions in MongoDB with Redis secondary storage, plus 5-minute JWTs for the Gateway.
- **Original options:** (a) Auth.js JWT sessions (stateless cookie); (b) Auth.js database sessions in MongoDB; (c) sessions in Redis via an adapter.
- **Trade-offs:** (a) simplest but harder to revoke instantly; (b)/(c) allow instant revocation for disabled users (FR-AUTH-07).
- **Recommendation:** (a) with a short gateway-token lifetime plus a `disabled` check at the gateway on each request, which gives near-instant revocation without session storage.
- **Affects:** FR-AUTH-02, FR-AUTH-07.

### OQ-05: Ensemble method
- **Options:** (a) weighted average of calibrated probabilities; (b) logistic-regression stacker; (c) majority vote.
- **Recommendation:** start with (a) because it is transparent in the Model Outputs view (FR-MOD-03); try (b) and adopt only if F1 improves by ≥ 1 point on validation.
- **Affects:** FR-ML-07, FR-MOD-03, SM-07.

### OQ-06: GitHub access method
- **Options:** (a) GitHub App (fine-grained repo permissions, webhooks built in, per-installation tokens); (b) OAuth App + user token; (c) personal access token pasted by the user.
- **Recommendation:** (a): least privilege and needed for the PR bot anyway; never ask users to paste tokens.
- **Affects:** FR-INT-01 – FR-INT-04, C-BUS-03.

### OQ-07: Live progress transport
- **Context:** Serverless web hosting can cap request duration or buffer streams (C-TEC-11, A-18).
- **Options:** (a) SSE proxied through a Next.js route handler; (b) browser connects directly to the gateway's SSE endpoint with a short-lived, job-scoped token; (c) polling every 2 s; (d) WebSockets.
- **Recommendation:** (b) with (c) as automatic fallback. Validate with the A-18 spike in P1.
- **Affects:** FR-ANL-09, NFR-PERF-07.

### OQ-08: Final numeric limits
- **Context:** Limits marked † in the FR and NFR documents are initial guesses.
- **Plan:** confirm through load tests (k6) and beta data; record final values here and in `.env.example`.
- **Affects:** FR-ANL-04, FR-ANL-06, FR-ANL-10, FR-SYS-04, FR-GST-01, NFR-PERF-*, NFR-SCAL-*.
- **Interim proposal:** FR-SYS-04's 30 requests/min applies to writes; reads use a 120/min tier because one page issues several reads ([backend/API_SPECIFICATION §3](../backend/API_SPECIFICATION.md), BR-8.5).

### OQ-09: Backend hosting
- **Options:** Render, Railway, Fly.io, Hugging Face Spaces (Docker), or a small VPS.
- **Criteria:** RAM for ML (hosted lite profile ≤ 450 MiB in 512 MiB; full profile ≤ 2 GB, local), whether idle services sleep, private networking between gateway and ML, region near India, cost within C-BUD-01, Docker support.
- **Recommendation:** shortlist 2 providers in P0, deploy a "hello world" ML container with the quantized model, and pick by measured cold start and memory headroom.
- **Decision (2026-12-17, T-HUM-003, D-012):** Render free (Singapore); hosted ML is a lite profile (trees + rules, CodeBERT off); the full ensemble runs locally. Accepted pending the memory gate; fallback is ML local only for R1.
- **Affects:** C-OPS-03, A-13, A-14, NFR-AVL-01.

### OQ-10: Viewing past scans without stored code
- **Context:** "Save code with history" is off by default (NFR-PRIV-01), but the editor view needs code to show inline markers.
- **Options:** (a) show metadata and an issue table only, with a "paste code again to view inline" prompt; (b) keep code in Redis for 24 h for the current session, then drop; (c) store code encrypted by default with clear disclosure.
- **Recommendation:** (a) + (b): good immediate UX, no long-term storage without consent.
- **Affects:** FR-HIST-01, FR-HIST-05, UC-08, UC-10.

### OQ-11: Risk score formula
- **Draft:** unit risk = `100 × max(p_ensemble, severity_weight_of_worst_rule_finding)`; file risk = LOC-weighted mean of unit risks blended with the max unit risk (e.g. 0.6 × mean + 0.4 × max); scan risk = same over files.
- **Decision needed:** severity weights (e.g. critical 0.95, high 0.8, medium 0.5, low 0.2), blend factors, and whether suppressed issues count (recommendation: no).
- **Affects:** FR-ML-09, FR-HIST-03, FR-DASH-05.

### OQ-12: Static rule engine
- **Options:** (a) Semgrep OSS engine + community rules; (b) custom tree-sitter queries; (c) both: Semgrep for breadth, custom queries for the top patterns.
- **Considerations:** licence of rule sets (A-12), container size, run time per snippet.
- **Recommendation:** decide after the A-12 licence check; prefer (c).
- **Affects:** FR-ML-02, C-BUS-05.

### OQ-13: CodeBERT attribution method
- **Options:** (a) Integrated Gradients on embeddings (needs the PyTorch model, not ONNX); (b) occlusion / leave-one-token-out (works with ONNX, slower for long inputs); (c) attention weights (cheap but a weak explanation).
- **Recommendation:** (a) with a PyTorch copy loaded lazily for explanations only; cap at 1 window and cache results. Fall back to (b) if memory is tight.
- **Affects:** FR-RES-06, NFR-PERF-08, A-10.

### OQ-14: Fingerprint design
- **Goal:** the same issue should keep its fingerprint after small edits (line shifts, whitespace, unrelated changes elsewhere).
- **Draft:** `sha256(category + rule_id_or_model + normalized tokens of the enclosing unit with identifiers abstracted)`.
- **Decision needed:** how much normalization (renaming variables should keep the fingerprint?), and test cases.
- **Affects:** FR-HIST-05, FR-MEM-02, FR-MEM-03.

### OQ-15: Guest abuse protection
- **Options:** (a) per-IP limit only; (b) add a privacy-friendly bot check on the guest Analyze button; (c) require sign-in after the first guest scan.
- **Recommendation:** (a) for launch; add (b) if abuse is seen in metrics.
- **Affects:** FR-GST-01, NFR-SEC-11.

### OQ-16: Vector search backend
- **Options:** (a) Atlas Vector Search; (b) FAISS index in the ML service for the reference corpus + brute-force over the user's own units.
- **Recommendation:** (a) if A-15 holds; otherwise (b).
- **Affects:** FR-SRCH-01, FR-SRCH-02.

### OQ-17: Privacy notice and terms
- **Context:** C-BUS-02 (Google consent screen needs a privacy policy URL) and C-BUS-06 (data protection).
- **Decision needed:** content of a short privacy page and terms of use; whether to get a review from a faculty member or a lawyer.
- **Affects:** NFR-PRIV-05, A-16.

### OQ-18: Monorepo tooling
- **Options:** (a) pnpm workspaces + Turborepo; (b) npm workspaces only; (c) separate repos.
- **Recommendation:** (a): shared TypeScript types between web and gateway, cached builds in CI.
- **Affects:** NFR-MNT-04, NFR-PORT-03.

### OQ-19: LLM fix suggestions (R3)
- **Update (Phase 3):** proposed in [ADR-0028](../architecture/ADR/0028-primary-llm-claude-haiku.md) (Claude Haiku 5.5 primary) and [ADR-0035](../architecture/ADR/0035-ai-consent-and-provider-policy.md) (consent).
- *Original note:* deferred until after launch. Must decide provider, cost cap, and an explicit consent step before any code leaves the platform (NFR-PRIV-06).

### OQ-20: Beta recruitment and feedback
- **Decision needed:** channels (classmates, college coding and robotics clubs, developer communities), size (10–20), duration (≥ 2 weeks), and feedback tools (in-app survey + short interviews).
- **Affects:** A-05, SM-18 – SM-24.

### OQ-21: Analytics approach
- **Options:** (a) own `events` collection in MongoDB; (b) self-hosted or free-tier privacy-friendly analytics tool.
- **Recommendation:** (a): no extra service, full control, enough for SM-18 – SM-24.
- **Affects:** SUCCESS_METRICS §8.

### OQ-23: Storage for the S2 data target
- **Context:** [SCALABILITY §5](../architecture/SCALABILITY.md) estimates ~1 GB+ for 50,000 scans and 1,000,000 issues, above typical free-tier storage.
- **Options:** (a) paid database tier (revisit OQ-01 budget); (b) 90-day retention of full issues, then summaries only; (c) store rule messages by reference to shrink issues.
- **Recommendation:** (b) + (c) first; (a) only if beta growth justifies it.
- **Affects:** NFR-SCAL-04, C-BUD-01.

### OQ-24: Promote AI explanations to R2
- **Context:** The LLM layer ([ADR-0027](../architecture/ADR/0027-llm-assistance-layer.md)) is cheap for explanations (well under a US cent each with Claude Haiku 5.5) and adds clear user value (A-01).
- **Options:** (a) keep all AI in R3; (b) promote FR-AI-01 + safety/budget requirements FR-AI-07–11 to R2, replacing semantic search (FR-SRCH) in R2; (c) promote everything.
- **Recommendation:** (b). Change control per SCOPE §7: semantic search moves to R3 to keep the timeline.

### OQ-25: Second LLM provider
- **Options:** (a) none: deterministic fallback only; (b) second provider for non-code tasks (lessons, summaries of findings without code); (c) second provider for everything, with consent naming both providers.
- **Recommendation:** (b) ([MODEL_FALLBACK](../ai/MODEL_FALLBACK.md)).

### OQ-26: Knowledge-base licences
- **Decision needed:** confirm terms for MITRE CWE content, OWASP Cheat Sheet Series and any dataset-derived fix pairs before ingestion; record attribution requirements ([RAG_ARCHITECTURE §3](../ai/RAG_ARCHITECTURE.md)).

### OQ-27: Embedding bake-off
- **Plan:** evaluate voyage-code-4 against voyage-4 (with voyage-4-nano queries) on EV-RAG and EV-SIM ([EMBEDDING_STRATEGY §6](../ai/EMBEDDING_STRATEGY.md)).

### OQ-28: Chat feature
- **Decision:** revisit after beta usage of explanations and summaries.

### OQ-29: Model findings for Python and JavaScript
- **Options:** (a) show model scores and raise findings like C/C++; (b) show scores, raise model findings only at the Precision threshold, label as experimental; (c) hide model output for these languages.
- **Recommendation:** (b), evaluated on the DS-4 sanity sets ([ML_MODEL_SPECIFICATION §9](../ml/ML_MODEL_SPECIFICATION.md), [MODEL_EVALUATION E-14](../ml/MODEL_EVALUATION.md)).
- **Decide by:** T-HUM-008 (S4), with the first benchmark report.

### OQ-30: Streaming AI responses to the browser
- **Problem:** `/assist/*` endpoints are `POST` requests answered with an SSE body; `EventSource` cannot `POST`, and the web host may buffer or time-limit streams (the reason ADR-0008 sends job streams directly to the Gateway).
- **Recommendation:** add `POST /assist/stream-token` (single-use, 60 s, bound to user + scope + target) and let the browser `fetch` the Gateway directly ([FRONTEND_API_INTEGRATION §5.4](../frontend/FRONTEND_API_INTEGRATION.md)); keep a non-streamed BFF fallback.
- **Decide by:** before T-AI-004 (S8); the SSE spike T-INF-006 provides evidence.

### OQ-22: PDF generation
- **Options:** (a) render a print-styled page with a headless browser; (b) build the PDF directly with a PDF library in the gateway.
- **Trade-off:** (a) looks better and reuses React components but adds a large browser dependency; (b) is lighter but more manual.
- **Recommendation:** (b) for R2 to keep images small (NFR-PORT-05).
- **Affects:** FR-EXP-03.

---

## 4. Decision Log

| Date | ID | Decision | Rationale | ADR | Decided by |
|---|---|---|---|---|---|
| 2026-12-16 | OQ-03 | R1 = C, C++, Python, JavaScript; TypeScript first in R2 | Focused MVP | ADR-0025 | Manav Sharma |
| 2026-12-16 | OQ-04 | Better Auth; Mongo sessions + Redis secondary storage; 5-min Gateway JWTs via JWKS (proposed) | Auth.js now steers new projects to Better Auth | ADR-0006 | Manav Sharma |
| 2026-12-16 | OQ-06 | GitHub App | Least privilege, built-in webhooks | ADR-0013 | Manav Sharma |
| 2026-12-16 | OQ-07 | SSE direct to Gateway + polling fallback (proposed, spike in P1) | Avoids web-host stream limits | ADR-0008 | Manav Sharma |
| 2026-12-16 | OQ-18 | pnpm workspaces + Turborepo | Shared contracts and types | ADR-0004 | Manav Sharma |
| 2026-12-16 | OQ-21 | Mongo `events` collection | No extra provider | ADR-0020 | Manav Sharma |
| 2026-12-16 | OQ-22 | PDFKit in the Gateway | Small image | ADR-0019 | Manav Sharma |
| 2026-12-17 | OQ-09 | Render free (Singapore); hosted ML lite profile, full ensemble local; accepted pending the memory gate | Only ₹0, no-card option that fits (D-010); spike T-INF-005 | ADR-0021 | Manav Sharma |
| 2026-12-16 | OQ-02, 05, 10–14, 16 | Proposed in ADRs; accept after the listed spike/check | See ADRs | ADR-0011, 0010, 0014, 0016, 0012, 0017, 0015, 0018 | Pending |
