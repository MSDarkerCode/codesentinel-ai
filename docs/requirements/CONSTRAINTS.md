# Constraints: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DOC-08 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [SCOPE](SCOPE.md) · [NON_FUNCTIONAL_REQUIREMENTS](NON_FUNCTIONAL_REQUIREMENTS.md) · [ASSUMPTIONS](ASSUMPTIONS.md) · [OPEN_QUESTIONS](OPEN_QUESTIONS.md) |

---

## 1. What a Constraint Is Here

A **constraint** is a fixed limit the project must work within. Unlike an assumption, it is not expected to change through validation. Where a constraint depends on a third party's current terms or limits, it is marked **(verify)**: provider limits change, so the current value must be checked before relying on it, and the check is tracked in [ASSUMPTIONS](ASSUMPTIONS.md).

| Prefix | Type |
|---|---|
| C-TEC | Technical |
| C-BUD | Budget |
| C-TIME | Time & people |
| C-BUS | Business, legal & licensing |
| C-OPS | Operational |

---

## 2. Technical Constraints (C-TEC)

| ID | Constraint | Rationale / source | Impact on design |
|---|---|---|---|
| C-TEC-01 | The stack is fixed: **Next.js (React, TypeScript)**, **Node.js + Express**, **Python + FastAPI**, **Redis**, **MongoDB Atlas**, **Google OAuth 2.0**. | Matches the project's stated architecture and resume | No substitution (e.g. no Django, Postgres or Firebase Auth) without updating all docs |
| C-TEC-02 | The system must consist of **three separately deployable services** that communicate over **REST with JSON**. | Core architectural claim | Gateway ↔ ML is HTTP/JSON; background work may use a Redis-backed queue, but service APIs remain REST |
| C-TEC-03 | The three ML models are fixed: **CodeBERT**, **XGBoost** and **scikit-learn Gradient Boosting**. | Core ML claim | A fourth model may be added later, but these three must stay |
| C-TEC-04 | Production inference must run on **CPU only**. | No affordable GPU hosting | Requires ONNX export and INT8 quantization; batch and cache aggressively |
| C-TEC-05 | Reference container size for each backend service is **2 vCPU / 2–4 GB RAM**. | Typical low-cost container tiers | Limits number of model-holding workers per container; drives NFR targets |
| C-TEC-06 | CodeBERT accepts at most **512 tokens** per input. | Model architecture | Function-level segmentation and sliding windows (FR-ML-04) |
| C-TEC-07 | Model training must fit **free GPU notebook** limits (session length, weekly GPU hours, disk) **(verify)**. | No paid GPU budget | Checkpoint often; train in resumable runs; keep datasets compact |
| C-TEC-08 | Public vulnerability datasets are **mostly C/C++**. | Devign and Big-Vul content | ML quality strongest for C/C++; Python/JS rely more on rules and metric models (stated in UI) |
| C-TEC-09 | Analysis is **static only**; user code is never executed. | Security and cost | No sandbox, no runtime tracing, no fuzzing |
| C-TEC-10 | The client is a **web browser**; no native apps. | Scope (OOS-05) | Responsive design required |
| C-TEC-11 | Request and response bodies on serverless web hosting have **size and execution-time limits** **(verify)**. | Hosting platform limits | Large uploads go straight to the gateway; long-lived streams may need to bypass the web host (see OQ-07) |
| C-TEC-12 | Long-term storage is **MongoDB** (document model). | C-TEC-01 | Data modelled as documents; aggregation pipelines for trends; no relational joins |

---

## 3. Budget Constraints (C-BUD)

| ID | Constraint | Rationale / source | Impact on design |
|---|---|---|---|
| C-BUD-01 | Target running cost is **₹0 per month** using free tiers, with a **hard ceiling of ₹1,000 per month** † for any paid upgrades. *(Ceiling to be confirmed: OQ-01.)* | Self-funded student project | Choose providers with free tiers; quotas and caching are mandatory |
| C-BUD-02 | Managed services will run on **free tiers** at launch: MongoDB Atlas free cluster (small fixed storage, shared resources), a hosted Redis free plan (limited memory and daily commands), Vercel Hobby (personal, non-commercial use), and a free or low-cost container host **(verify all limits)**. | C-BUD-01 | Keep stored data small (code storage opt-in); cache with TTLs; expect cold starts on hosts that sleep idle services |
| C-BUD-03 | **No paid third-party APIs** are required for core features. | C-BUD-01 | The LLM fix suggestion (FR-OPT-01) is optional, flag-gated and R3 |
| C-BUD-04 | Training compute is limited to **free notebook GPUs** and the owner's laptop. | No cloud GPU budget | Limited hyperparameter search for CodeBERT; more search for tree models (cheap on CPU) |
| C-BUD-05 | A custom domain is **optional**. | Small cost | Default to provider subdomains |

† Amount is the owner's planning figure, not a fixed fact.

---

## 4. Time & People Constraints (C-TIME)

| ID | Constraint | Rationale / source | Impact on design |
|---|---|---|---|
| C-TIME-01 | **One developer** builds everything: frontend, backend, ML, DevOps, docs. | Independent project | Prefer managed services and libraries over custom infrastructure; strict MVP-first scope |
| C-TIME-02 | Planned duration is **10 weeks**, part-time alongside B.Tech coursework, the B.Tech major project and placement preparation. | Academic calendar | Time is fixed; **scope is the flexible variable** (see SCOPE §7 change control) |
| C-TIME-03 | A **demo-ready R1** must exist early (end of Week 6) so the project can be shown during placement season even if R2 slips. | Career timing | R1 is self-contained and deployable on its own |
| C-TIME-04 | No dedicated QA, design or security reviewer. | C-TIME-01 | Automated tests, linters, scanners and checklists replace manual review roles |

---

## 5. Business, Legal & Licensing Constraints (C-BUS)

| ID | Constraint | Rationale / source | Impact on design |
|---|---|---|---|
| C-BUS-01 | The project is **non-commercial** (portfolio and learning). | Purpose; also hosting free-tier terms | No billing (OOS-03); free tiers permitted |
| C-BUS-02 | **Google OAuth** consent-screen rules apply: while the app is in testing status, only listed test users can sign in (Google caps this list); production use with basic scopes needs a configured consent screen, privacy policy and homepage **(verify)**. | Google Identity platform policies | Request only `openid email profile`; publish a privacy page (NFR-PRIV-05); plan the move from testing to production before public launch |
| C-BUS-03 | **GitHub API** use is subject to rate limits per installation / user and GitHub's terms **(verify)**. | GitHub platform | File cap (FR-ANL-10), conditional requests, backoff on rate-limit responses |
| C-BUS-04 | **Dataset licences** (Devign, Big-Vul and any others) must allow the intended use; raw datasets will **not be redistributed** **(verify each licence)**. | Third-party data | Keep raw data out of the public repo; publish scripts to download and prepare it |
| C-BUS-05 | **Model and rule licences** must be respected: CodeBERT weights and code, Semgrep rule sets and other rule packs each carry their own licence terms **(verify)**. | Third-party IP | Record licences in model cards and a `THIRD_PARTY_NOTICES` file; use only rules whose licence permits this use |
| C-BUS-06 | Personal data (Google name, email, avatar) must be handled in line with applicable data-protection law, including India's **Digital Personal Data Protection Act, 2023**, as it applies to the project **(verify obligations)**. | Legal | Data minimization, deletion on request, a clear privacy notice. This is not legal advice; check current obligations |
| C-BUS-07 | Public claims (README, resume, demo) must match **implemented features and measured results**. | Integrity | Benchmark numbers only from real runs; "TBD" until measured |
| C-BUS-08 | The tool must not claim to **guarantee** security. | Liability and honesty | Disclaimer in UI and docs (OOS-13, NFR-ML-08) |

---

## 6. Operational Constraints (C-OPS)

| ID | Constraint | Rationale / source | Impact on design |
|---|---|---|---|
| C-OPS-01 | **Single maintainer, no on-call**; incidents are handled best-effort. | C-TIME-01 | Graceful degradation and clear status messages matter more than high availability |
| C-OPS-02 | **Single-region** deployment. | Free tiers | Choose one region close to most users (India) for all services where available |
| C-OPS-03 | Free-tier hosts may **sleep idle services**, causing cold starts **(verify per host)**. | C-BUD-02 | Readiness probes, warm-up on first request, a "waking up" UI message; optional scheduled keep-alive if allowed by the host's terms |
| C-OPS-04 | Backups are limited to what the free database tier and manual exports allow. | C-BUD-02 | NFR-AVL-08 / NFR-AVL-09 targets are modest (RPO 24 h) |

---

## 7. Constraint → Requirement Impact Map

| Constraint | Drives |
|---|---|
| C-TEC-04, C-TEC-05 | NFR-PERF-03, NFR-COST-02, NFR-ML-04 |
| C-TEC-06 | FR-ML-04 |
| C-TEC-08 | FR-ANL-03, NFR-ML-08, OQ-03 |
| C-TEC-09 | NFR-SEC-06, OOS-01 |
| C-TEC-11 | OQ-07 |
| C-BUD-01, C-BUD-02 | NFR-COST-01, FR-SYS-04, FR-HIST-01 (code opt-in) |
| C-TIME-02, C-TIME-03 | Release plan in SCOPE |
| C-BUS-02 | FR-AUTH-01, NFR-PRIV-05 |
| C-BUS-03 | FR-ANL-10, FR-INT-01 |
| C-BUS-06 | FR-AUTH-06, NFR-PRIV-01 – NFR-PRIV-05 |
| C-BUS-07 | SM-25 |
| C-OPS-03 | NFR-AVL-01, NFR-PERF-01 (cold-start exclusion) |
