# Use Cases: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DOC-05 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [USER_STORIES](USER_STORIES.md) · [FUNCTIONAL_REQUIREMENTS](FUNCTIONAL_REQUIREMENTS.md) · [USER_PERSONAS](USER_PERSONAS.md) |

---

## 1. Actors

| Actor | Type | Description |
|---|---|---|
| **User** | Primary, human | Signed-in developer (personas P1, P2, P3) |
| **Guest** | Primary, human | Unauthenticated visitor (persona P4) |
| **Admin** | Primary, human | Platform operator (persona P5) |
| **Google Identity** | Secondary, system | OAuth 2.0 / OIDC provider |
| **GitHub** | Secondary, system | Repository source and webhook sender |
| **ML Service** | Internal, system | FastAPI service doing parsing, rules, inference and explanations |
| **Job Worker** | Internal, system | Background worker processing queued jobs |

Services referenced: **Web** (Next.js), **Gateway** (Express), **ML** (FastAPI), **Redis**, **MongoDB**.

---

## 2. Use Case Diagram

```mermaid
flowchart LR
    User((User))
    Guest((Guest))
    Admin((Admin))
    Google[[Google Identity]]
    GitHub[[GitHub]]

    subgraph CodeSentinel AI
        UC01[UC-01 Sign in]
        UC02[UC-02 Analyze snippet]
        UC03[UC-03 Upload files / ZIP]
        UC04[UC-04 Scan GitHub repo]
        UC05[UC-05 PR review]
        UC06[UC-06 Compare models]
        UC07[UC-07 Explain finding]
        UC08[UC-08 History & trends]
        UC09[UC-09 Give feedback]
        UC10[UC-10 Re-scan & diff]
        UC11[UC-11 Export report]
        UC12[UC-12 Similar-code search]
        UC13[UC-13 Preferences]
        UC14[UC-14 Admin monitoring]
        UC15[UC-15 Guest scan]
        UC16[UC-16 Delete account]
    end

    User --> UC01 & UC02 & UC03 & UC04 & UC06 & UC07 & UC08 & UC09 & UC10 & UC11 & UC12 & UC13 & UC16
    Guest --> UC15
    Admin --> UC14
    UC01 --- Google
    UC04 --- GitHub
    UC05 --- GitHub
```

---

## 3. Use Case Index

| ID | Name | Primary actor | Priority | Release | Stories |
|---|---|---|---|---|---|
| UC-01 | Sign in with Google | User | M | R1 | US-001, US-002 |
| UC-02 | Analyze a code snippet | User | M | R1 | US-004 – US-006, US-011 – US-014, US-018 |
| UC-03 | Upload files or a ZIP | User | S | R2 | US-007, US-008, US-010 |
| UC-04 | Scan a GitHub repository | User | S | R2 | US-008, US-009, US-030 |
| UC-05 | Automated pull-request review | GitHub (trigger) | S | R2 | US-031 |
| UC-06 | Compare model outputs | User | M | R1 | US-019 – US-022 |
| UC-07 | Explain a finding | User | M (basic) / S (ML) | R1 / R2 | US-015 – US-017, US-043 |
| UC-08 | View history, trends & insights | User | M | R1 | US-023 – US-025, US-028, US-029 |
| UC-09 | Give feedback on a finding | User | S | R2 | US-026 |
| UC-10 | Re-scan and diff | User | S | R2 | US-027 |
| UC-11 | Export a report | User | S | R2 | US-032 – US-034 |
| UC-12 | Search for similar code | User | C | R2 | US-035 |
| UC-13 | Manage preferences | User | M | R1 | US-021, US-036 |
| UC-14 | Monitor and administer the platform | Admin | M (basic) / S | R1 / R2 | US-038 – US-040, US-045 |
| UC-15 | Run a guest scan | Guest | M | R1 | US-041, US-042 |
| UC-16 | Delete account and data | User | S | R2 | US-003 |

---

## 4. Detailed Use Cases

### UC-01: Sign in with Google

| Field | Detail |
|---|---|
| Primary actor | User |
| Secondary actors | Google Identity |
| Preconditions | User has a Google account; user is signed out |
| Trigger | User clicks "Continue with Google" or opens a protected page |
| Postconditions (success) | Session cookie set; user record created or updated; preferences and recent scans cached in Redis |
| Related FRs | FR-AUTH-01 – FR-AUTH-04, FR-AUTH-07 |

**Main flow**
1. User clicks **Continue with Google**.
2. Web creates `state`, `nonce` and a PKCE verifier, then redirects to Google.
3. Google shows the consent screen (scopes: `openid email profile`).
4. User approves.
5. Google redirects back with an authorization code.
6. Web (Better Auth) exchanges the code and verifier for tokens on the server and validates the ID token (issuer, audience, expiry, nonce, `email_verified`).
7. Web upserts the user and account in MongoDB and creates a session (cached in Redis).
8. On the first API call, the Gateway creates the user's preferences with defaults (lazy) and caches preferences and recent scans in Redis.
9. Web sets the session cookie and redirects to the dashboard (or the original page).

> Updated in Phase 2: the Gateway no longer has a `POST /auth/sync` endpoint ([ADR-0006](../architecture/ADR/0006-better-auth-and-gateway-jwt.md)).

**Alternate flows**
- **1a.** User arrived from a protected page → after step 9 they return to that page.

**Exception flows**
- **4e.** User cancels consent → Web shows "Sign-in was cancelled"; no session.
- **6e.** ID token invalid or email unverified → sign-in refused; event logged.
- **7e.** Account is banned/disabled → sign-in refused; Web shows "This account is disabled." (the Gateway also returns 403 for any API call).
- **8e.** Gateway unreachable → the dashboard shows a retry message; the session stays valid.

---

### UC-02: Analyze a Code Snippet

| Field | Detail |
|---|---|
| Primary actor | User |
| Secondary actors | ML Service |
| Preconditions | User signed in; within rate limit and daily quota |
| Trigger | User clicks **Analyze** or presses Ctrl/⌘+Enter |
| Postconditions (success) | Results displayed; scan saved; result cached; recent list updated |
| Related FRs | FR-ANL-01 – FR-ANL-05, FR-ANL-11, FR-ANL-12, FR-ML-01 – FR-ML-10, FR-RES-01 – FR-RES-04, FR-RES-07, FR-HIST-01, FR-SYS-04, FR-SYS-05 |

**Main flow**
1. User pastes code into the editor.
2. Web detects the language and shows it.
3. User clicks **Analyze**.
4. Web sends the request (with an idempotency key) through its server route to the Gateway.
5. Gateway checks rate limit and quota, validates size and language.
6. Gateway computes the normalized-code hash and checks the Redis cache → **miss**.
7. Gateway calls ML `POST /v1/analyze`.
8. ML parses, segments into units, runs rules, extracts features, runs the 3 models, calibrates, ensembles and computes risk scores.
9. ML returns the result with model versions and timings.
10. Gateway stores the result in cache, applies the user's suppression list and minimum severity, saves the scan and issues in MongoDB and pushes it to the recent list.
11. Web renders inline markers, the issue list, the model outputs tab and the risk score.

**Alternate flows**
- **6a. Cache hit** → skip to step 10 (without re-caching); response marked `cached`.
- **2a. Low-confidence detection** → user confirms the language before step 3.
- **3a. User overrides policy** for this scan → policy is part of the cache key.

**Exception flows**
- **5e1.** Over the size limit → `PAYLOAD_TOO_LARGE` with the limit shown.
- **5e2.** Unsupported language → `UNSUPPORTED_LANGUAGE` listing supported languages.
- **5e3.** Rate limit / quota exceeded → `429` with `Retry-After`.
- **8e1.** Parse error → `PARSE_ERROR` with line number; no ML results.
- **7e1.** ML unavailable or circuit open → rules-only results, scan marked `degraded` (FR-ANL-12).
- **7e2.** ML timeout (> 15 s) → `ML_TIMEOUT`; user may retry.

---

### UC-03: Upload Files or a ZIP

| Field | Detail |
|---|---|
| Primary actor | User |
| Secondary actors | Job Worker, ML Service |
| Preconditions | Signed in; within quota |
| Trigger | User drops files or a ZIP on the upload area |
| Postconditions | Job completed; project scan with per-file results saved |
| Related FRs | FR-ANL-06 – FR-ANL-09, FR-ANL-13 |

**Main flow**
1. User drops files or a ZIP.
2. Web uploads to Gateway.
3. Gateway validates size, count, extensions and ZIP safety.
4. Gateway creates a scan (`queued`), enqueues a job and returns `202` with a job ID.
5. Web opens a live progress stream.
6. Worker extracts files, filters allowed sources and splits into units.
7. Worker sends batches of units to ML; after each batch it saves issues and publishes progress.
8. Web shows phase, `done/total` and the current file.
9. Worker aggregates file and scan risk, marks the scan `completed` and publishes a completion event.
10. Web navigates to the scan result.

**Alternate flows**
- **5a.** User refreshes → Web reconnects and resumes from the last progress state.
- **8a.** User cancels → job set to `cancelled`; processed results kept and marked partial.

**Exception flows**
- **3e.** Unsafe ZIP (ratio, traversal, symlink, nested archive) → rejected with reason; no job.
- **7e.** ML batch fails → retried up to 3 times with backoff; then the job moves to the dead-letter queue and the scan is `failed`.

---

### UC-04: Scan a GitHub Repository

| Field | Detail |
|---|---|
| Primary actor | User |
| Secondary actors | GitHub, Job Worker, ML Service |
| Preconditions | Signed in; GitHub App installed on the repo |
| Trigger | User selects repo + branch and clicks **Scan** |
| Postconditions | Repo scan completed with heatmap and per-file results |
| Related FRs | FR-INT-01, FR-ANL-08 – FR-ANL-10, FR-DASH-05 |

**Main flow**
1. User opens **Repos** and selects a repo and branch.
2. Gateway fetches the file tree from GitHub.
3. Gateway applies ignore rules and the file cap, and shows the user how many files will be scanned.
4. User confirms.
5. Steps 4–10 of UC-03 run, with the Worker fetching file contents from GitHub.
6. Web shows the risk heatmap and file list.

**Alternate flows**
- **3a.** More than 500 files → user can narrow with a path filter before confirming.

**Exception flows**
- **2e.** GitHub rate limit reached → job paused and retried after the reset time; user informed.
- **2e2.** Installation revoked → user asked to reconnect GitHub.

---

### UC-05: Automated Pull-Request Review

| Field | Detail |
|---|---|
| Primary actor | GitHub (webhook) on behalf of User |
| Secondary actors | Job Worker, ML Service |
| Preconditions | GitHub App installed; repo linked to a CodeSentinel user |
| Trigger | `pull_request` event (`opened`, `synchronize`, `reopened`) |
| Postconditions | Summary and inline comments on the PR; PR scan saved |
| Related FRs | FR-INT-02 – FR-INT-04, FR-ANL-08 |

**Main flow**
1. GitHub sends the webhook.
2. Gateway verifies the HMAC signature and checks the delivery ID has not been seen.
3. Gateway returns `202` quickly and enqueues a PR job.
4. Worker fetches the diff and extracts changed hunks plus enclosing functions.
5. Worker sends the units to ML.
6. Worker posts (or updates) the summary comment and inline comments at or above the linked user's minimum severity.
7. PR scan is saved and linked to the dashboard.

**Exception flows**
- **2e1.** Invalid signature → `401`; event logged; nothing processed.
- **2e2.** Duplicate delivery → `200` acknowledged; not processed again.
- **4e.** Diff larger than the cap → only the first N units analyzed; summary says so.
- **6e.** Comment API fails → retried; if it still fails, results stay visible in the dashboard.

---

### UC-06: Compare Model Outputs

| Field | Detail |
|---|---|
| Primary actor | User |
| Preconditions | A completed scan exists |
| Trigger | User opens the **Models** tab or the model outputs view on the dashboard |
| Postconditions | None (read-only) |
| Related FRs | FR-MOD-01 – FR-MOD-05, FR-ML-07, FR-ML-10 |

**Main flow**
1. User opens the Models tab.
2. Web shows cards for CodeBERT, XGBoost, Gradient Boosting and the ensemble: probability, label, confidence, latency, version.
3. Web shows the 3×3 agreement matrix and per-unit agreement badges.
4. User selects a unit → cards update to that unit.
5. User selects a model card → that model's flagged units are highlighted (R2).

**Alternate flows**
- **4a.** User changes policy → ensemble label re-evaluated from stored probabilities.

**Exception flows**
- **2e.** Degraded scan → model cards show "Unavailable" with the reason.

---

### UC-07: Explain a Finding

| Field | Detail |
|---|---|
| Primary actor | User |
| Secondary actors | ML Service |
| Preconditions | A scan with at least one finding |
| Trigger | User opens an issue or clicks **Why?** |
| Postconditions | Explanation shown; cached for reuse |
| Related FRs | FR-RES-04 – FR-RES-06, FR-OPT-01 |

**Main flow**
1. User clicks an issue.
2. Web shows the detail panel: what, why it matters, how to fix, CWE, rule ID or model confidence, unit model scores (R1).
3. User clicks **Why?** (R2).
4. Gateway checks the explanation cache → miss → calls ML `POST /v1/explain`.
5. ML computes SHAP values for the tree models and Integrated Gradients for CodeBERT.
6. Web shows the SHAP chart and the token heatmap on the code.

**Alternate flows**
- **4a.** Cache hit → shown immediately.
- **6a.** User clicks **Suggest fix** (R3, flag on) → an LLM-generated suggestion is shown, labelled AI-generated.

**Exception flows**
- **5e.** Explanation times out → message shown; rule/basic explanation stays visible.

---

### UC-08: View History, Trends & Insights

| Field | Detail |
|---|---|
| Primary actor | User |
| Preconditions | Signed in |
| Trigger | User opens Dashboard, History or Insights |
| Postconditions | None (read-only), except deletion (8b) |
| Related FRs | FR-HIST-01 – FR-HIST-04, FR-HIST-06, FR-DASH-01 – FR-DASH-04, FR-MEM-03, FR-MEM-04 |

**Main flow**
1. User opens the Dashboard.
2. Web loads recent scans from Redis and KPIs and trends from MongoDB aggregates.
3. Web shows the KPI row and the three linked views.
4. User clicks a scan in the history view → results and model views load it.
5. User clicks a category → history view filters to scans with that category.
6. User opens **Insights** → recurring-weakness cards with tips and example links (R2).

**Alternate flows**
- **8a.** New user with no scans → empty states with "Analyze your first snippet".
- **8b.** User deletes a scan → removed from history, trends and cache (FR-HIST-06).

---

### UC-09: Give Feedback on a Finding

| Field | Detail |
|---|---|
| Primary actor | User |
| Preconditions | A finding is visible |
| Trigger | User clicks 👍 Confirmed, 👎 False positive or Won't fix |
| Postconditions | Feedback stored; suppression list and weaknesses updated |
| Related FRs | FR-MEM-01 – FR-MEM-03 |

**Main flow**
1. User chooses a verdict and optionally adds a note.
2. Web updates the UI immediately and shows **Undo**.
3. Gateway stores feedback, updates the issue status and, for false positives, adds the fingerprint to the suppression set (Redis + MongoDB).
4. Gateway recalculates the user's weakness counts for that category.

**Alternate flows**
- **2a.** User clicks Undo → previous verdict restored.
- **1a.** User changes an earlier verdict → record updated, suppression adjusted.

**Exception flows**
- **3e.** Save fails → UI reverts and shows an error.

---

### UC-10: Re-scan and Diff

| Field | Detail |
|---|---|
| Primary actor | User |
| Preconditions | A previous scan of the same snippet, files or repo exists |
| Trigger | User clicks **Re-scan** on a scan or rescans the same repo |
| Postconditions | New scan linked to its parent; diff available |
| Related FRs | FR-HIST-05 |

**Main flow**
1. User clicks **Re-scan** and edits the code (or the repo has new commits).
2. UC-02 or UC-04 runs; the new scan stores `parentScanId`.
3. User opens the **Diff** tab.
4. Gateway matches fingerprints and returns Fixed, New and Persisting lists with the risk change.

**Exception flows**
- **4e.** Model versions differ between scans → diff shown with a warning that some changes may come from model updates.

---

### UC-11: Export a Report

| Field | Detail |
|---|---|
| Primary actor | User |
| Preconditions | A completed scan |
| Trigger | User chooses Export → JSON / SARIF / PDF |
| Postconditions | File downloaded |
| Related FRs | FR-EXP-01 – FR-EXP-03 |

**Main flow**
1. User opens the Export menu and picks a format and options (include suppressed: yes/no).
2. Gateway builds the file.
3. Browser downloads it with a name like `codesentinel-<scanId>-<date>.sarif`.

**Exception flows**
- **2e.** PDF generation fails → user offered JSON instead and the error is logged.

---

### UC-12: Search for Similar Code

| Field | Detail |
|---|---|
| Primary actor | User |
| Secondary actors | ML Service |
| Preconditions | A unit in a completed scan |
| Trigger | User clicks **Find similar** |
| Postconditions | None (read-only) |
| Related FRs | FR-ML-12, FR-SRCH-01, FR-SRCH-02 |

**Main flow**
1. User clicks **Find similar** on a unit.
2. Gateway gets the unit's embedding (stored or computed by ML).
3. Gateway runs a vector search over the reference corpus and the user's own units.
4. Web shows top results with similarity, source and label.

**Exception flows**
- **3e.** Vector index unavailable → message shown; feature hidden until healthy.

---

### UC-13: Manage Preferences

| Field | Detail |
|---|---|
| Primary actor | User |
| Preconditions | Signed in |
| Trigger | User opens **Settings** |
| Postconditions | Preferences saved in MongoDB and refreshed in Redis |
| Related FRs | FR-PREF-01 – FR-PREF-03, FR-ML-08 |

**Main flow**
1. User opens Settings.
2. User changes default language, policy, minimum severity, rule packs, theme or "save code with history".
3. User clicks Save.
4. Gateway validates and saves; the Redis snapshot is refreshed.
5. Web confirms; the next scan uses the new values.

**Exception flows**
- **4e.** Invalid value → field-level error; nothing saved.

---

### UC-14: Monitor and Administer the Platform

| Field | Detail |
|---|---|
| Primary actor | Admin |
| Preconditions | Signed in with `admin` role |
| Trigger | Admin opens `/admin` |
| Postconditions | Optional changes (job retry, user disable, quota, feedback export) |
| Related FRs | FR-ADM-01 – FR-ADM-04, FR-AUTH-05, FR-AUTH-07, FR-MEM-05, FR-ML-11, FR-SYS-01, FR-SYS-03 |

**Main flow**
1. Admin opens `/admin`.
2. Web shows service health, request rate, error rate and active users (R1).
3. Admin opens **Queues** → sees depth and failed jobs; retries or discards (R2).
4. Admin opens **Users** → disables a user or changes a quota (R2).
5. Admin opens **Models** → sees versions, benchmark metrics, prediction histogram (R2).
6. Admin exports reviewed feedback as JSONL (R2).

**Exception flows**
- **1e.** Non-admin → 403 page.

---

### UC-15: Run a Guest Scan

| Field | Detail |
|---|---|
| Primary actor | Guest |
| Secondary actors | ML Service |
| Preconditions | Guest has guest scans remaining today |
| Trigger | Guest clicks **Try it now** on the landing page |
| Postconditions | Result shown; nothing saved to long-term storage |
| Related FRs | FR-GST-01 – FR-GST-03, FR-SYS-04 |

**Main flow**
1. Guest clicks **Try it now**.
2. Web opens the editor with example snippets.
3. Guest picks an example or pastes code and clicks Analyze.
4. Gateway applies the per-IP guest limit and runs UC-02 steps 5–9 without saving the scan.
5. Web shows results and a "Sign in to save your history" prompt.

**Exception flows**
- **4e.** Guest limit reached → message with a sign-in button.

---

### UC-16: Delete Account and Data

| Field | Detail |
|---|---|
| Primary actor | User |
| Preconditions | Signed in |
| Trigger | User clicks **Delete account** in Settings → Danger zone |
| Postconditions | All user data removed; user signed out |
| Related FRs | FR-AUTH-06 |

**Main flow**
1. User opens the Danger zone and reads what will be deleted.
2. User types their email to confirm and clicks **Delete account**.
3. Gateway deletes the user's scans, issues, feedback, preferences, weaknesses and embeddings in MongoDB, and their Redis keys.
4. Gateway deletes the user record.
5. Web clears the session and shows a confirmation page.

**Exception flows**
- **3e.** Partial failure → deletion retried by a background job until complete; user is told deletion is in progress.

---

## 5. Use Case ↔ Functional Requirement Coverage

| FR area | Covered by |
|---|---|
| FR-AUTH | UC-01, UC-14, UC-16 |
| FR-ANL | UC-02, UC-03, UC-04, UC-05 |
| FR-ML | UC-02, UC-06, UC-12, UC-13, UC-14 |
| FR-RES | UC-02, UC-07 |
| FR-MOD | UC-06 |
| FR-HIST | UC-02, UC-08, UC-10 |
| FR-MEM | UC-08, UC-09, UC-14 |
| FR-DASH | UC-04, UC-08 |
| FR-INT | UC-04, UC-05 |
| FR-EXP | UC-11 |
| FR-SRCH | UC-12 |
| FR-PREF | UC-13 |
| FR-ADM | UC-14 |
| FR-GST | UC-15 |
| FR-SYS | UC-02, UC-03, UC-14, UC-15 |
| FR-UX | UC-02 (keyboard navigation) |
| FR-OPT | UC-07 |
