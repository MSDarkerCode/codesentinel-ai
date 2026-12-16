# Functional Requirements: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DOC-06 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [SCOPE](SCOPE.md) · [USER_STORIES](USER_STORIES.md) · [USE_CASES](USE_CASES.md) · [NON_FUNCTIONAL_REQUIREMENTS](NON_FUNCTIONAL_REQUIREMENTS.md) |

---

## 1. Conventions

- **"The system shall"** means a mandatory behaviour for the release listed.
- **Priority** uses MoSCoW: **M**ust, **S**hould, **C**ould.
- **Release**: R1 = MVP, R2 = Advanced, R3 = Stretch (see [SCOPE](SCOPE.md)).
- **Source** links to the use case (`UC-nn`) and user story (`US-nnn`) that motivate the requirement.
- Numeric limits marked † are initial values; they are configurable and may change after load testing (see [OPEN_QUESTIONS](OPEN_QUESTIONS.md)).

### Requirement areas

| Prefix | Area |
|---|---|
| FR-AUTH | Authentication & account |
| FR-ANL | Analysis input & orchestration |
| FR-ML | ML & analysis pipeline |
| FR-RES | Analysis results view |
| FR-MOD | Model outputs view |
| FR-HIST | History |
| FR-MEM | Feedback & user memory |
| FR-DASH | Unified dashboard |
| FR-INT | GitHub integration |
| FR-EXP | Export |
| FR-SRCH | Semantic search |
| FR-PREF | Preferences |
| FR-ADM | Administration |
| FR-GST | Guest mode |
| FR-SYS | Platform / API behaviour |
| FR-UX | Power-user UX |
| FR-OPT | Optional features |

---

## 2. Authentication & Account (FR-AUTH)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-AUTH-01 | The system shall let users sign in with **Google OAuth 2.0 / OpenID Connect** using the Authorization Code flow with PKCE, requesting only the `openid`, `email` and `profile` scopes. | M | R1 | UC-01, US-001 |
| FR-AUTH-02 | The system shall maintain a session in an HttpOnly, Secure, SameSite=Lax cookie, expire idle sessions after 7 days †, and end the session on sign-out. | M | R1 | UC-01, US-002 |
| FR-AUTH-03 | The system shall create or update the user record (keyed by Google subject ID) on every sign-in, storing name, email, avatar URL and last-login time. | M | R1 | UC-01, US-001 |
| FR-AUTH-04 | The system shall redirect unauthenticated requests for protected pages to the sign-in page and return the user to the original page after sign-in. | M | R1 | UC-01, US-001 |
| FR-AUTH-05 | The system shall support two roles, `user` and `admin`, and return HTTP 403 when a non-admin calls an admin endpoint or opens an admin page. | M | R1 | UC-14, US-038 |
| FR-AUTH-06 | The system shall let a user delete their account, which removes their scans, issues, feedback, preferences, weaknesses, embeddings and Redis keys, and signs them out. | S | R2 | UC-16, US-003 |
| FR-AUTH-07 | The system shall refuse sign-in and API access for accounts marked `disabled`, showing a clear message. | M | R1 | UC-01, UC-14, US-040 |

---

## 3. Analysis Input & Orchestration (FR-ANL)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-ANL-01 | The system shall provide a code editor with syntax highlighting, line numbers and paste support for entering a snippet. | M | R1 | UC-02, US-004 |
| FR-ANL-02 | The system shall detect the language of a snippet automatically, display the detected language, and let the user override it. | M | R1 | UC-02, US-005 |
| FR-ANL-03 | The system shall support **C, C++, Python and JavaScript** in R1 and reject other languages with error `UNSUPPORTED_LANGUAGE`. | M | R1 | UC-02, US-006 |
| FR-ANL-04 | The system shall reject snippets over **2,000 lines or 200 KB** † with error `PAYLOAD_TOO_LARGE`, stating the limit. | M | R1 | UC-02, US-006 |
| FR-ANL-05 | The system shall analyze a snippet synchronously and return units, issues, per-model outputs, ensemble verdict, risk score, model versions and stage timings. | M | R1 | UC-02, US-004 |
| FR-ANL-06 | The system shall accept up to **50 files** or one **ZIP** (≤ 10 MB compressed, ≤ 50 MB uncompressed) †, keeping only allow-listed source extensions. | S | R2 | UC-03, US-007 |
| FR-ANL-07 | The system shall reject ZIP archives with a compression ratio above 100:1 †, absolute or `../` paths, symbolic links or nested archives. | S | R2 | UC-03, US-007 |
| FR-ANL-08 | The system shall process uploads, repo scans and PR scans as **asynchronous jobs** with states `queued`, `running`, `completed`, `failed`, `cancelled`, retrying failed steps up to 3 times. | S | R2 | UC-03, UC-04, US-008 |
| FR-ANL-09 | The system shall stream job progress (phase, units done/total, current file, partial results) to the browser in real time and let a reconnecting client resume from the last known state. | S | R2 | UC-03, UC-04, US-008 |
| FR-ANL-10 | The system shall scan a connected GitHub repository at a chosen branch, skipping ignored paths (vendor, build output, `node_modules`, user-defined globs) and capping files at **500** †. | S | R2 | UC-04, US-009 |
| FR-ANL-11 | The system shall cache analysis results keyed by normalized-code hash, model-set version and policy, and mark cached responses with `cached: true`. | M | R1 | UC-02, US-011 |
| FR-ANL-12 | When the ML service is unavailable, the system shall return rule-only findings, mark the scan `degraded`, and tell the user that ML results are missing. | M | R1 | UC-02, US-012 |
| FR-ANL-13 | The system shall let a user cancel their own queued or running job. | S | R2 | UC-03, US-010 |

---

## 4. ML & Analysis Pipeline (FR-ML)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-ML-01 | The system shall parse code with tree-sitter and split it into function/method units; code outside functions shall form one module-level unit. Unparseable code shall return `PARSE_ERROR` with the line of the first error. | M | R1 | UC-02 |
| FR-ML-02 | The system shall run enabled static-rule packs and report each rule finding with rule ID, CWE ID (when known), severity and message. | M | R1 | UC-02, US-015 |
| FR-ML-03 | The system shall compute the documented feature set (size, complexity, Halstead, risky-API counts, control-flow and lexical features) for every unit. | M | R1 | UC-02 |
| FR-ML-04 | The system shall score each unit with fine-tuned **CodeBERT**; units longer than 512 tokens shall be split into overlapping windows and scored by the maximum window probability. | M | R1 | UC-02, US-019 |
| FR-ML-05 | The system shall score each unit with the trained **XGBoost** model. | M | R1 | UC-02, US-019 |
| FR-ML-06 | The system shall score each unit with the trained **Gradient Boosting** model. | M | R1 | UC-02, US-019 |
| FR-ML-07 | The system shall calibrate each model's probability and combine them into an **ensemble** probability using weights fixed at training time. | M | R1 | UC-06, US-020 |
| FR-ML-08 | The system shall support three policies (**Balanced**, **Precision**, **Recall**), each with a threshold derived from the validation set. | M | R1 | UC-13, US-021 |
| FR-ML-09 | The system shall compute a **0–100 risk score** for each unit, file and scan using a documented formula combining ensemble probability and rule severities. | M | R1 | UC-02, US-024 |
| FR-ML-10 | The system shall stamp every result with the versions of each model and the rule pack used. | M | R1 | UC-06 |
| FR-ML-11 | The system shall expose the active model versions and their benchmark metrics through an API. | M | R1 | UC-14, US-038 |
| FR-ML-12 | The system shall generate a 768-dimension embedding per unit for similarity search. | C | R2 | UC-12, US-035 |

---

## 5. Analysis Results View (FR-RES)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-RES-01 | The system shall list every issue with severity, category, CWE, message, file, line range, confidence and source (rule / model / ensemble). | M | R1 | UC-02, US-014 |
| FR-RES-02 | The system shall show issues as inline editor markers coloured and iconed by severity, with a hover card showing the message and confidence. | M | R1 | UC-02, US-013 |
| FR-RES-03 | The system shall let users group issues by file, severity, category or source, sort them, and filter by severity, category and source. | M | R1 | UC-02, US-014 |
| FR-RES-04 | The system shall show an issue detail panel with a plain-language explanation, CWE link, remediation guidance and the unit's per-model scores. | M | R1 | UC-07, US-015 |
| FR-RES-05 | On request, the system shall show the **top 10 SHAP feature contributions** for the tree-model scores of a unit. | S | R2 | UC-07, US-016 |
| FR-RES-06 | On request, the system shall show a **token-attribution heatmap** for the CodeBERT score of a unit, overlaid on the code. | S | R2 | UC-07, US-017 |
| FR-RES-07 | The system shall show the raw JSON result and let the user copy it. | M | R1 | UC-02, US-019 |

---

## 6. Model Outputs View (FR-MOD)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-MOD-01 | The system shall display, per unit and as a scan summary, each model's probability, predicted label and confidence. | M | R1 | UC-06, US-019 |
| FR-MOD-02 | The system shall display pairwise agreement rates between the three models and a per-unit agreement badge (`3/3`, `2/3`, `1/3`). | M | R1 | UC-06, US-020 |
| FR-MOD-03 | The system shall display how the ensemble verdict was computed: calibrated probabilities, weights, policy and threshold. | M | R1 | UC-06, US-020 |
| FR-MOD-04 | The system shall display each model's inference latency for the scan. | M | R1 | UC-06, US-019 |
| FR-MOD-05 | Selecting a model in the model outputs view shall highlight the issues and units that model flagged in the results view. | S | R2 | UC-06, US-022 |

---

## 7. History (FR-HIST)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-HIST-01 | The system shall save every signed-in user's scan with source, language, status, risk score, issue counts, model versions and timestamps. Source code shall be stored only if the user has opted in. | M | R1 | UC-02, UC-08 |
| FR-HIST-02 | The system shall show a paginated history list that can be searched by title/repo and filtered by date range, language, source and minimum risk. | M | R1 | UC-08, US-023 |
| FR-HIST-03 | The system shall show trend charts (risk score over time, issues by category, scans by language) for 7, 30 and 90 days. | M | R1 | UC-08, US-024 |
| FR-HIST-04 | The system shall keep the user's 10 most recent scans in fast storage so the dashboard loads them without a database query. | M | R1 | UC-08 |
| FR-HIST-05 | The system shall compare a re-scan with its parent scan and classify issues as **Fixed**, **New** or **Persisting** using fingerprints. | S | R2 | UC-10, US-027 |
| FR-HIST-06 | The system shall let a user delete one of their scans, removing its issues and cache entries. | M | R1 | UC-08, US-028 |

---

## 8. Feedback & User Memory (FR-MEM)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-MEM-01 | The system shall let a user mark any issue as **Confirmed**, **False positive** or **Won't fix**, with an optional note, and change that choice later. | S | R2 | UC-09, US-026 |
| FR-MEM-02 | The system shall hide issues whose fingerprint the user marked as false positive in later scans, with a "Show suppressed" toggle. | S | R2 | UC-09, US-026 |
| FR-MEM-03 | The system shall aggregate each user's issues by category over 30 and 90 days and label the trend as up, down or flat. | S | R2 | UC-08, US-025 |
| FR-MEM-04 | The system shall show an Insights page with one card per recurring weakness, containing a short explanation, a tip and links to the user's own examples. | S | R2 | UC-08, US-025 |
| FR-MEM-05 | The system shall let an admin export reviewed feedback as JSONL for retraining, excluding code from users who did not opt in to storing code. | S | R2 | UC-14, US-045 |

---

## 9. Unified Dashboard (FR-DASH)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-DASH-01 | The system shall show a dashboard with three views on one page: **analysis results**, **model outputs** and **user history**. | M | R1 | UC-08, US-029 |
| FR-DASH-02 | Selecting a scan, issue category or model in one view shall filter or update the other two views. | M | R1 | UC-08, US-029 |
| FR-DASH-03 | The dashboard shall show a KPI row: scans in the last 30 days, average risk, open issues and fix rate. | M | R1 | UC-08, US-029 |
| FR-DASH-04 | The dashboard's filter state shall be kept in the URL so that a view can be bookmarked and restored. | M | R1 | US-029 |
| FR-DASH-05 | The system shall show a repository risk heatmap where each file's area is its size and its colour is its risk score. | S | R2 | UC-04, US-030 |

---

## 10. GitHub Integration (FR-INT)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-INT-01 | The system shall let a user connect GitHub (via a GitHub App installation) and list the repositories and branches they granted. | S | R2 | UC-04, US-009 |
| FR-INT-02 | The system shall verify each webhook's HMAC-SHA256 signature and ignore duplicate deliveries. | S | R2 | UC-05, US-031 |
| FR-INT-03 | On pull-request opened or updated events, the system shall analyze only the changed hunks plus their enclosing functions. | S | R2 | UC-05, US-031 |
| FR-INT-04 | The system shall post one summary comment and inline comments for findings at or above the user's minimum severity, updating the summary on new pushes instead of posting duplicates. | S | R2 | UC-05, US-031 |

---

## 11. Export (FR-EXP)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-EXP-01 | The system shall export a scan as JSON matching the published API schema. | S | R2 | UC-11, US-034 |
| FR-EXP-02 | The system shall export a scan as **SARIF 2.1.0** that validates against the official schema. | S | R2 | UC-11, US-032 |
| FR-EXP-03 | The system shall export a scan as a PDF report with summary, risk score, issue table and model comparison. | S | R2 | UC-11, US-033 |

---

## 12. Semantic Search (FR-SRCH)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-SRCH-01 | Given a unit, the system shall return the top-k (default 10) most similar units with similarity scores and labels where known. | C | R2 | UC-12, US-035 |
| FR-SRCH-02 | Search results shall come only from the public reference corpus and the requesting user's own units, never from other users. | C | R2 | UC-12, US-035 |

---

## 13. Preferences (FR-PREF)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-PREF-01 | The system shall let a user view and change: default language, policy, minimum severity, enabled rule packs, theme and "save code with history". | M | R1 | UC-13, US-036 |
| FR-PREF-02 | The system shall apply the user's preferences to every new scan unless overridden for that scan. | M | R1 | UC-13, US-036 |
| FR-PREF-03 | The system shall offer light, dark and system themes. | M | R1 | UC-13, US-036 |

---

## 14. Administration (FR-ADM)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-ADM-01 | The system shall provide an admin dashboard with service health, request volume, error rate and active users. | M | R1 | UC-14, US-038 |
| FR-ADM-02 | The system shall show queue depth and failed (dead-letter) jobs, and let an admin retry or discard them. | S | R2 | UC-14, US-039 |
| FR-ADM-03 | The system shall let an admin disable or re-enable a user and change their daily quota. | S | R2 | UC-14, US-040 |
| FR-ADM-04 | The system shall show active model versions, their benchmark metrics and the distribution of recent predictions. | S | R2 | UC-14, US-038 |

---

## 15. Guest Mode (FR-GST)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-GST-01 | The system shall let unauthenticated visitors run up to **5 snippet scans per IP per 24 hours** †. | M | R1 | UC-15, US-041 |
| FR-GST-02 | The system shall not store guest code or results in long-term storage, and shall prompt guests to sign in to save history. | M | R1 | UC-15, US-041 |
| FR-GST-03 | The system shall offer at least 5 example snippets that load into the editor with one click. | M | R1 | UC-15, US-042 |

---

## 16. Platform / API Behaviour (FR-SYS)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-SYS-01 | Every service shall expose `/healthz` (liveness) and `/readyz` (dependencies and models loaded). | M | R1 | UC-14, US-044 |
| FR-SYS-02 | All services shall return errors in one envelope: `code`, `message`, `details`, `requestId`. | M | R1 | All |
| FR-SYS-03 | The system shall attach a request ID at the edge, pass it to every service and include it in logs and error responses. | M | R1 | UC-14 |
| FR-SYS-04 | The system shall enforce per-user and per-IP rate limits (**30 requests/min** †) and daily scan quotas (**100/day** for free users †), returning HTTP 429 with `Retry-After`. | M | R1 | UC-02, UC-15 |
| FR-SYS-05 | The system shall accept an `Idempotency-Key` header on analysis and job-creation requests and return the original response for repeats within 24 hours. | M | R1 | UC-02, UC-03 |
| FR-SYS-06 | Public API paths shall be versioned (`/api/v1/...`). | M | R1 | All |
| FR-SYS-07 | The gateway and ML service shall publish OpenAPI 3 documentation. | M | R1 | US-044 |

---

## 17. Power-User UX (FR-UX)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-UX-01 | The system shall offer a command palette (Ctrl/⌘+K) for navigation and common actions. | S | R2 | US-037 |
| FR-UX-02 | The system shall support keyboard shortcuts: Ctrl/⌘+Enter to analyze, F8 / Shift+F8 for next/previous issue, `?` for the shortcut list. | S | R2 | US-018 |

---

## 18. Optional Features (FR-OPT)

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-OPT-01 | *(Superseded by FR-AI-02 in Phase 3.)* Behind a feature flag, the system may generate a natural-language explanation and suggested fix for a finding using an LLM, clearly labelled as AI-generated and never applied automatically. | C | R3 | UC-07, US-043 |

---

## 18a. AI Assistance (FR-AI)

Added in Phase 3 ([AI_SYSTEM_DESIGN](../ai/AI_SYSTEM_DESIGN.md), [ADR-0027](../architecture/ADR/0027-llm-assistance-layer.md)). All features sit behind the `assist` feature flag. Releases marked R2 are **proposed** promotions pending OQ-24.

| ID | Requirement | Priority | Release | Source |
|---|---|---|---|---|
| FR-AI-01 | The system shall explain a finding in plain language using an LLM grounded in the finding, the unit's code and retrieved knowledge-base passages, and shall cite the passages it used. | S | R2 | UC-07, US-015 |
| FR-AI-02 | The system shall suggest a fix for a finding and show it only after CodeSentinel's own analyzers confirm that the patched code parses, no longer triggers the finding and introduces no new high or critical findings. Supersedes FR-OPT-01. | S | R3 | UC-07, US-043 |
| FR-AI-03 | The system shall generate a short natural-language summary of a scan or pull request whose numbers match the scan's stored statistics exactly. | C | R3 | UC-05, UC-08 |
| FR-AI-04 | For repository scans, the system shall offer a triage plan that groups related findings and ranks them by risk and effort. | C | R3 | UC-04 |
| FR-AI-05 | The system shall let a user ask questions about one of their scans in a chat ("Ask CodeSentinel") answered only from that scan's data and the knowledge base. | C | R3 | UC-08 |
| FR-AI-06 | The system shall show short lessons for each recurring weakness category, generated without any user code and reviewed before publication. | C | R3 | UC-08, US-025 |
| FR-AI-07 | Before any user code is sent to an external AI provider, the system shall obtain the user's explicit, revocable consent naming each provider. | M | R2 | NFR-PRIV-06 |
| FR-AI-08 | Every AI-generated output shall be labelled as AI-generated, show its sources where applicable, and never be applied to user code automatically. | M | R2 | US-043 |
| FR-AI-09 | The system shall let users rate AI outputs (helpful / not helpful) and report problematic outputs. | S | R2 | — |
| FR-AI-10 | The system shall enforce a per-user daily AI budget and a global monthly AI spend cap with an admin kill switch. | M | R2 | C-BUD-01 |
| FR-AI-11 | When AI generation is unavailable or declined, the system shall return a deterministic explanation built from rule metadata and knowledge-base text. | M | R2 | FR-ANL-12 |
| FR-AI-12 | The system shall show admins AI usage, cost, latency, fallback rate and guardrail events. | S | R2 | UC-14 |

---

## 19. Summary by Release

| Release | Must | Should | Could | Total |
|---|---|---|---|---|
| R1 | 56 | 0 | 0 | 56 |
| R2 | 0 | 29 | 3 | 32 |
| R3 | 0 | 0 | 1 | 1 |
| **Total (Phase 1)** | **56** | **29** | **4** | **89** |
| FR-AI (Phase 3) | 4 (R2) | 4 (R2: 3, R3: 1) | 4 (R3) | 12 |

*(Counts verified by script against the tables above.)*

---

## 20. Verification

Each requirement is verified by one or more of:

| Method | Used for |
|---|---|
| **Automated test** (unit / integration / E2E) | Behaviour in FR-AUTH, FR-ANL, FR-RES, FR-HIST, FR-SYS |
| **Model evaluation test** | FR-ML-04 to FR-ML-09 (fixed test split, known-bad / known-good snippets) |
| **Schema validation** | FR-EXP-02 (SARIF), FR-SYS-02, FR-SYS-07 |
| **Manual demo checklist** | FR-DASH, FR-MOD, FR-UX |
| **Security test** | FR-AUTH-01, FR-ANL-07, FR-INT-02 |

Each requirement's acceptance criteria are written on its linked user stories in [USER_STORIES](USER_STORIES.md).
