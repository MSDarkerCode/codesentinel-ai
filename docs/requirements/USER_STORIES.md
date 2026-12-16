# User Stories: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | DOC-04 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [USER_PERSONAS](USER_PERSONAS.md) · [USE_CASES](USE_CASES.md) · [FUNCTIONAL_REQUIREMENTS](FUNCTIONAL_REQUIREMENTS.md) |

---

## 1. Format

Each story follows: **As a** *persona*, **I want** *capability*, **so that** *benefit*.

Acceptance criteria use **Given / When / Then**. A story is *done* when every criterion passes, its tests are merged, and the Definition of Done (§13) is met.

| Column | Meaning |
|---|---|
| Persona | P1 Riya (student), P2 Arjun (professional), P3 Meera (tech lead), P4 Kabir (evaluator), P5 Admin, DEV (developer of the platform) |
| Priority | MoSCoW (M / S / C) |
| Release | R1 / R2 / R3 |
| Size | T-shirt estimate: XS < ½ day, S ≈ 1 day, M ≈ 2–3 days, L ≈ 4–5 days |

### Epics

| Epic | Name | Stories |
|---|---|---|
| E1 | Authentication & account | US-001 – US-003 |
| E2 | Code analysis | US-004 – US-012 |
| E3 | Results & explainability | US-013 – US-018 |
| E4 | Model outputs & comparison | US-019 – US-022 |
| E5 | History, memory & dashboard | US-023 – US-030 |
| E6 | Integrations & export | US-031 – US-034 |
| E7 | Search | US-035 |
| E8 | Preferences & UX | US-036 – US-037 |
| E9 | Administration | US-038 – US-040 |
| E10 | Guest mode | US-041 – US-042 |
| E11 | Optional AI assistance | US-043 |
| E12 | Platform & ML operations | US-044 – US-045 |

---

## 2. E1: Authentication & Account

### US-001: Sign in with Google
**As** P1, **I want** to sign in with my Google account, **so that** I can start without creating a new password.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | M | FR-AUTH-01, FR-AUTH-03, FR-AUTH-04 | UC-01 |

**Acceptance criteria**
1. **Given** I am signed out, **when** I click "Continue with Google" and approve consent, **then** I land on the dashboard showing my name and avatar.
2. **Given** I am a first-time user, **when** sign-in completes, **then** a user record is created with my Google subject ID, email and name.
3. **Given** I opened `/history` while signed out, **when** I finish signing in, **then** I am returned to `/history`.
4. **Given** I cancel on Google's consent screen, **when** I return to the app, **then** I see "Sign-in was cancelled" and remain signed out.
5. **Given** the OAuth request, **then** only the `openid`, `email` and `profile` scopes are requested.

### US-002: Sign out and session expiry
**As** P2, **I want** my session to end when I sign out or stay idle too long, **so that** my history is safe on shared machines.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | S | FR-AUTH-02 | UC-01 |

1. **Given** I am signed in, **when** I click "Sign out", **then** my session cookie is cleared and protected pages redirect to sign-in.
2. **Given** I have been idle for longer than the session lifetime, **when** I open a protected page, **then** I am asked to sign in again.
3. **Given** I inspect cookies, **then** the session cookie is HttpOnly, Secure and SameSite=Lax.

### US-003: Delete my account
**As** P1, **I want** to delete my account and all my data, **so that** I stay in control of my information.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | M | FR-AUTH-06 | UC-16 |

1. **Given** I open Settings → Danger zone, **when** I type my email to confirm and click "Delete account", **then** my scans, issues, feedback, preferences, weaknesses, embeddings and cached data are removed.
2. **Given** deletion completed, **then** I am signed out and signing in again creates a fresh, empty account.
3. **Given** I do not type my email exactly, **then** the delete button stays disabled.

---

## 3. E2: Code Analysis

### US-004: Analyze a snippet
**As** P1, **I want** to paste code and get findings within seconds, **so that** I can fix problems before I submit.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | L | FR-ANL-01, FR-ANL-05, FR-ML-01 – FR-ML-03, FR-ML-10, FR-HIST-01, FR-SYS-02 – FR-SYS-06 | UC-02 |

1. **Given** I paste a valid C function and click **Analyze** (or press Ctrl/⌘+Enter), **when** the result returns, **then** I see issues, per-model outputs, the ensemble verdict and a risk score.
2. **Given** a typical snippet under 200 lines with models warm, **then** results appear within 3 s at p95 (NFR-PERF-01).
3. **Given** I am signed in, **when** analysis completes, **then** the scan appears at the top of my history.
4. **Given** analysis is running, **then** the Analyze button shows a loading state and cannot be clicked twice.

### US-005: Automatic language detection
**As** P1, **I want** the language detected for me, **so that** I don't have to choose it every time.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | S | FR-ANL-02 | UC-02 |

1. **Given** I paste Python code, **then** the language selector shows "Python (detected)".
2. **Given** detection is wrong, **when** I pick another language, **then** analysis uses my choice.
3. **Given** detection confidence is low, **then** the selector asks me to confirm the language before analyzing.

### US-006: Clear errors for unsupported input
**As** P2, **I want** clear errors when my input can't be analyzed, **so that** I know what to change.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | S | FR-ANL-03, FR-ANL-04, FR-ML-01 | UC-02 |

1. **Given** a snippet over 2,000 lines, **when** I analyze, **then** I see "Snippet too large (max 2,000 lines). Try uploading files instead."
2. **Given** Rust code, **then** I see "Rust isn't supported yet. Supported: C, C++, Python, JavaScript."
3. **Given** code with a syntax error, **then** I see the line of the first parse error and no ML results.

### US-007: Upload files or a ZIP
**As** P2, **I want** to upload several files or a ZIP, **so that** I can analyze a whole module at once.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | L | FR-ANL-06, FR-ANL-07 | UC-03 |

1. **Given** I drop a ZIP under the size limits, **then** a job is created and I see the progress screen.
2. **Given** a ZIP containing `../../etc/passwd`, a symlink or a nested archive, **then** it is rejected with a reason.
3. **Given** a ZIP with images and binaries, **then** only allow-listed source files are analyzed and skipped files are listed.

### US-008: Live progress for large scans
**As** P3, **I want** to see live progress while a large scan runs, **so that** I know it is working and how long is left.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | M | FR-ANL-08, FR-ANL-09 | UC-03, UC-04 |

1. **Given** a running job, **then** I see phase, `done/total` units, the current file and a progress bar updating at least every 2 s.
2. **Given** I refresh the page mid-scan, **then** progress resumes from the latest state.
3. **Given** the job completes, **then** I am taken to the scan result automatically.
4. **Given** the job fails after retries, **then** I see the reason and a "Retry" button.

### US-009: Scan a GitHub repository
**As** P3, **I want** to scan a repository branch, **so that** I can see risk across the whole codebase.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | L | FR-ANL-10, FR-INT-01 | UC-04 |

1. **Given** I have connected GitHub, **when** I choose a repo and branch and click Scan, **then** a job starts.
2. **Given** the repo has `node_modules/` and `build/`, **then** those paths are skipped.
3. **Given** the repo has more than 500 source files, **then** I am told only the first 500 (by path order, after ignores) will be scanned, and I can narrow the path filter.

### US-010: Cancel a job
**As** P2, **I want** to cancel a scan I started by mistake, **so that** I don't waste my quota.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | S | FR-ANL-13 | UC-03 |

1. **Given** my job is queued or running, **when** I click Cancel and confirm, **then** its status becomes `cancelled` within 5 s and no further units are processed.
2. **Given** another user's job ID, **when** I try to cancel it, **then** I receive 404.

### US-011: Instant repeat analysis
**As** P1, **I want** re-analyzing identical code to be instant, **so that** I'm not kept waiting.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | S | FR-ANL-11 | UC-02 |

1. **Given** I analyzed a snippet, **when** I analyze the same code again with the same policy, **then** the result returns in under 150 ms at p95 and shows a "cached" badge.
2. **Given** a model version has changed since, **then** the cache is not used.
3. **Given** only whitespace or trailing newlines changed, **then** the cached result is still used.

### US-012: Results when ML is down
**As** P2, **I want** to still get rule findings if the ML service is down, **so that** I'm never left with nothing.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | S | FR-ANL-12 | UC-02 |

1. **Given** the ML service is unreachable, **when** I analyze, **then** I get rule findings and a banner: "ML models unavailable; showing rule-based results only."
2. **Given** a degraded scan, **then** it is marked `degraded` in history.

---

## 4. E3: Results & Explainability

### US-013: Inline markers in the editor
**As** P1, **I want** problems underlined in my code, **so that** I can see exactly where they are.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | M | FR-RES-02 | UC-02 |

1. **Given** a result with issues, **then** each issue is underlined on its line range with severity colour and gutter icon.
2. **When** I hover a marker, **then** I see the message, severity and confidence.
3. **When** I click a marker, **then** the issue detail panel opens.

### US-014: Organize the issue list
**As** P2, **I want** to group, sort and filter issues, **so that** I can deal with the most serious ones first.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | M | FR-RES-01, FR-RES-03 | UC-02 |

1. **Given** a result, **then** issues are sorted by severity (critical first) by default.
2. **When** I group by file, **then** issues are nested under file names with counts.
3. **When** I filter to "high and above" and "memory-safety", **then** only matching issues remain and counts update.
4. **Given** 1,000+ issues, **then** the list scrolls smoothly (virtualized).

### US-015: Understand an issue
**As** P1, **I want** a plain-language explanation and fix guidance for each issue, **so that** I learn what to change.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | M | FR-RES-04, FR-ML-02 | UC-07 |

1. **When** I open an issue, **then** I see what is wrong, why it matters, how to fix it, the CWE link and the unit's model scores.
2. **Given** a rule finding, **then** the rule ID is shown.
3. **Given** a model-only finding, **then** the panel says it is a learned prediction and shows the confidence.

### US-016: Why a tree model flagged code
**As** P3, **I want** to see which code features drove a tree model's score, **so that** I can judge whether to trust it.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | M | FR-RES-05 | UC-07 |

1. **When** I click "Why?" on a unit, **then** I see a chart of the top 10 SHAP contributions for XGBoost and Gradient Boosting, with feature names in plain words.
2. **Given** the same unit is explained again, **then** the explanation loads from cache in under 300 ms.

### US-017: Token heatmap for CodeBERT
**As** P1, **I want** to see which parts of my code CodeBERT focused on, **so that** I understand a neural prediction.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | M | FR-RES-06 | UC-07 |

1. **When** I toggle "Token heatmap", **then** code tokens are shaded by attribution strength with a legend.
2. **Given** the unit was split into windows, **then** the heatmap is shown for the highest-scoring window and says so.
3. **Given** an explanation takes over 5 s, **then** a progress indicator is shown and I can keep working.

### US-018: Navigate issues with the keyboard
**As** P2, **I want** keyboard shortcuts for issues, **so that** I can review quickly.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | S | FR-UX-02 | UC-02 |

1. **When** I press F8 / Shift+F8, **then** the editor jumps to the next / previous issue and opens its hover card.
2. **When** I press `?`, **then** a shortcut cheat sheet opens.

---

## 5. E4: Model Outputs & Comparison

### US-019: Compare models side by side
**As** P3, **I want** to see each model's output for my code, **so that** I can compare them.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | M | FR-MOD-01, FR-MOD-04, FR-ML-04–06, FR-RES-07 | UC-06 |

1. **Given** a result, **when** I open the Models tab, **then** I see three model cards with probability, label, confidence and latency, plus the ensemble card.
2. **When** I select a unit, **then** the cards update to that unit's scores.
3. **Given** a degraded scan, **then** model cards show "Unavailable".

### US-020: Understand agreement and the ensemble
**As** P3, **I want** to see whether models agree and how the final verdict was made, **so that** I know how much to trust it.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | M | FR-MOD-02, FR-MOD-03, FR-ML-07 | UC-06 |

1. **Then** each unit shows an agreement badge (`3/3`, `2/3`, `1/3`).
2. **Then** a 3×3 matrix shows pairwise agreement rates for the scan.
3. **Then** the ensemble card shows calibrated probabilities, weights, policy and threshold.

### US-021: Choose precision or recall
**As** P2, **I want** to pick a stricter or looser policy, **so that** I control the noise level.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | S | FR-ML-08, FR-PREF-01 | UC-13 |

1. **Given** I set the policy to Precision, **when** I analyze, **then** the precision threshold is used and shown on the ensemble card.
2. **Given** I switch policy on a past result, **then** it is re-evaluated without re-running models (using stored probabilities).

### US-022: Highlight one model's findings
**As** P3, **I want** to select a model and see what it flagged, **so that** I can study its behaviour.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | S | FR-MOD-05 | UC-06 |

1. **When** I click the XGBoost card, **then** units XGBoost labelled risky are highlighted in the editor and the issue list, and other units are dimmed.
2. **When** I click it again, **then** the highlight is cleared.

---

## 6. E5: History, Memory & Dashboard

### US-023: Browse my history
**As** P1, **I want** to find past scans quickly, **so that** I can revisit earlier work.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | M | FR-HIST-02, FR-HIST-04 | UC-08 |

1. **Then** history lists scans newest first, 20 per page, with date, source, language, risk and issue counts.
2. **When** I filter by language and date range, **then** only matching scans show and the URL reflects the filters.
3. **When** I click a scan, **then** its full result opens.

### US-024: See my risk trend
**As** P1, **I want** a chart of my risk over time, **so that** I can see whether I'm improving.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | M | FR-HIST-03, FR-ML-09 | UC-08 |

1. **Then** I can switch the trend chart between 7, 30 and 90 days.
2. **When** I hover a point, **then** I see the date, average risk and number of scans.
3. **Given** I have fewer than 2 scans, **then** an empty state invites me to run more.

### US-025: Learn my recurring weaknesses
**As** P1, **I want** to be told which mistakes I keep making, **so that** I can work on them.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | M | FR-MEM-03, FR-MEM-04 | UC-08 |

1. **Given** at least 3 issues in a category in 30 days, **then** an Insights card shows the category, count, trend arrow, a tip and links to my examples.
2. **Given** I marked issues as false positives, **then** they are not counted.

### US-026: Mark false positives
**As** P2, **I want** to mark a finding as a false positive and have it stay hidden, **so that** the tool gets quieter over time.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | M | FR-MEM-01, FR-MEM-02 | UC-09 |

1. **When** I choose "False positive", **then** the issue is hidden immediately (optimistic update) and an "Undo" toast appears.
2. **Given** I later scan code with the same finding fingerprint, **then** it is hidden and counted under "Suppressed (n)".
3. **When** I toggle "Show suppressed", **then** suppressed issues appear greyed out.
4. **When** I change my mind, **then** I can switch the verdict back.

### US-027: Compare a re-scan
**As** P3, **I want** to compare a re-scan with the previous one, **so that** I can see what my team fixed.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | M | FR-HIST-05 | UC-10 |

1. **Given** a scan with a parent, **when** I open the Diff tab, **then** issues are grouped as Fixed, New and Persisting with counts.
2. **Then** I see the change in risk score (e.g. "72 → 58, −14").

### US-028: Delete a scan
**As** P1, **I want** to delete a scan, **so that** I can remove code I don't want stored.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | S | FR-HIST-06 | UC-08 |

1. **When** I delete a scan and confirm, **then** it disappears from history, trends recalculate, and its cache entries are removed.
2. **Given** another user's scan ID, **then** deletion returns 404.

### US-029: One dashboard, three linked views
**As** P3, **I want** results, model outputs and history on one page that stay in sync, **so that** I can investigate without switching screens.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | L | FR-DASH-01 – FR-DASH-04 | UC-08 |

1. **Then** the dashboard shows the KPI row and the three views.
2. **When** I click a scan in the history view, **then** the results and model-output views load that scan.
3. **When** I click a category in the results view, **then** the history view filters to scans containing that category.
4. **When** I copy the URL and open it in a new tab, **then** the same filters and selection are restored.

### US-030: Repository heatmap
**As** P3, **I want** a heatmap of risk across my repo, **so that** I can spot hot spots.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | M | FR-DASH-05 | UC-04 |

1. **Then** each file is a rectangle sized by lines of code and coloured by risk, nested by folder.
2. **When** I click a rectangle, **then** that file's issues open.
3. **Then** colour is not the only cue: hovering shows the numeric risk, and a legend is visible.

---

## 7. E6: Integrations & Export

### US-031: PR review bot
**As** P2, **I want** CodeSentinel to comment on my pull requests, **so that** I get feedback without leaving GitHub.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | L | FR-INT-02 – FR-INT-04 | UC-05 |

1. **Given** the app is installed on a repo, **when** a PR is opened, **then** within 2 minutes a summary comment appears with risk score and counts, plus inline comments for findings at or above my minimum severity.
2. **When** I push new commits, **then** the existing summary comment is updated, not duplicated.
3. **Given** a webhook with an invalid signature, **then** it is rejected with 401 and nothing is analyzed.
4. **Given** the same delivery ID twice, **then** it is processed once.

### US-032: SARIF export
**As** P2, **I want** to export SARIF, **so that** I can load findings into GitHub code scanning or my IDE.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | M | FR-EXP-02 | UC-11 |

1. **When** I export SARIF, **then** the file validates against the SARIF 2.1.0 schema.
2. **Then** each result has rule ID, level, message, location and CWE tag where known.

### US-033: PDF report
**As** P3, **I want** a PDF report, **so that** I can share results in a meeting.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | M | FR-EXP-03 | UC-11 |

1. **Then** the PDF contains scan summary, risk score, issue table by severity and the model comparison.
2. **Then** no suppressed issues appear unless "Include suppressed" was selected.

### US-034: JSON export
**As** P2, **I want** the raw result as JSON, **so that** I can process it in scripts.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | XS | FR-EXP-01 | UC-11 |

1. **Then** the JSON matches the published API schema and includes model versions.

---

## 8. E7: Search

### US-035: Find similar code
**As** P3, **I want** to find code similar to a flagged function, **so that** I can see whether the same pattern exists elsewhere.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| C | R2 | L | FR-ML-12, FR-SRCH-01, FR-SRCH-02 | UC-12 |

1. **When** I click "Find similar" on a unit, **then** I see up to 10 results with similarity score, source (reference corpus or my code) and label where known.
2. **Then** results never include another user's code.

---

## 9. E8: Preferences & UX

### US-036: Set my defaults
**As** P2, **I want** to save default language, policy, minimum severity, rule packs and theme, **so that** every scan works the way I like.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | M | FR-PREF-01 – FR-PREF-03 | UC-13 |

1. **When** I save preferences, **then** they apply to my next scan and persist after sign-out.
2. **Then** "Save code with history" is **off** by default.
3. **When** I switch theme, **then** it changes immediately without reload.

### US-037: Command palette
**As** P2, **I want** a command palette, **so that** I can move around without the mouse.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | S | FR-UX-01 | — |

1. **When** I press Ctrl/⌘+K, **then** a palette opens with fuzzy search over pages, recent scans and actions (New scan, Toggle theme, Export).

---

## 10. E9: Administration

### US-038: Monitor the platform
**As** P5, **I want** an admin dashboard, **so that** I can see platform health and model status at a glance.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M (R1 part) / S (R2 part) | R1 / R2 | M | FR-ADM-01, FR-ADM-04, FR-ML-11, FR-AUTH-05 | UC-14 |

1. **(R1)** **Then** I see each service's health, requests per minute, error rate and active users in the last 24 h.
2. **(R2)** **Then** I see active model versions, their benchmark metrics and a histogram of recent predicted probabilities.
3. **Given** a non-admin opens `/admin`, **then** they get a 403 page.

### US-039: Recover failed jobs
**As** P5, **I want** to see and retry failed jobs, **so that** temporary errors don't lose users' work.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | S | FR-ADM-02 | UC-14 |

1. **Then** I see queue depth and a list of failed jobs with error and attempt count.
2. **When** I click Retry, **then** the job is re-queued; **when** I click Discard, **then** it is removed and the user's scan is marked failed.

### US-040: Manage users and quotas
**As** P5, **I want** to disable abusive accounts and adjust quotas, **so that** the platform stays usable for everyone.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | S | FR-ADM-03, FR-AUTH-07 | UC-14 |

1. **When** I disable a user, **then** their next request returns 403 and they cannot sign in.
2. **When** I change a user's quota, **then** the new limit applies from their next request.

---

## 11. E10: Guest Mode

### US-041: Try without signing in
**As** P4, **I want** to try an analysis without creating an account, **so that** I can judge the project quickly.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | M | FR-GST-01, FR-GST-02 | UC-15 |

1. **Given** I am on the landing page, **when** I click "Try it now", **then** the editor opens without sign-in.
2. **Given** I have used 5 guest scans today, **then** I see a friendly limit message and a sign-in button.
3. **Then** guest results are not saved to history.

### US-042: Example snippets
**As** P4, **I want** one-click example snippets, **so that** I can see meaningful results without writing code.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | XS | FR-GST-03 | UC-15 |

1. **Then** at least 5 examples are offered (e.g. unsafe `strcpy`, SQL string building, `eval` on input, missing `free`, a clean function).
2. **When** I pick one, **then** it loads with the right language selected.

---

## 12. E11 & E12: Optional AI and Platform Operations

### US-043: AI fix suggestion (optional)
**As** P1, **I want** a suggested fix in plain language, **so that** I can learn the correct pattern faster.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| C | R3 | M | FR-OPT-01 | UC-07 |

1. **Given** the feature flag is on, **when** I click "Suggest fix", **then** I see an explanation and a code suggestion labelled "AI-generated, check before use".
2. **Then** the suggestion is never applied to my code automatically.

### US-044: One-command local environment
**As** DEV, **I want** all services to start with one command, **so that** setup and demos are reliable.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| M | R1 | M | FR-SYS-01, FR-SYS-07 | — |

1. **Given** a fresh clone and a filled `.env`, **when** I run `docker compose up`, **then** web, gateway, ML and Redis become healthy within 3 minutes.
2. **Then** OpenAPI docs are reachable for gateway and ML in development.

### US-045: Export feedback for retraining
**As** P5, **I want** to export reviewed feedback, **so that** I can retrain models on real-world corrections.

| Priority | Release | Size | FR | UC |
|---|---|---|---|---|
| S | R2 | S | FR-MEM-05 | UC-14 |

1. **When** I export, **then** I get JSONL with fingerprint, label, language, category and model scores.
2. **Then** code text is included only for users who opted in to storing code.

---

## 13. Definition of Done (all stories)

- [ ] All acceptance criteria pass.
- [ ] Unit and integration tests written and passing in CI.
- [ ] E2E test added for Must stories that touch the UI.
- [ ] API changes reflected in OpenAPI docs.
- [ ] Accessible: keyboard reachable, labelled, colour not the only cue.
- [ ] Errors use the standard envelope and are shown in plain language.
- [ ] No secrets or user code in logs.
- [ ] Linked FRs marked as implemented in the traceability table.

---

## 14. Story Summary

| Release | Must | Should | Could | Total |
|---|---|---|---|---|
| R1 | 21 | 0 | 0 | 21 |
| R2 | 0 | 21 | 1 | 22 |
| R3 | 0 | 0 | 1 | 1 |
| Mixed (US-038) | 1 | | | 1 |
| **Total** | | | | **45** |
