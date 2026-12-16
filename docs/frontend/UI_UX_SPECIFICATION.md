# UI/UX Specification: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | FE-02 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma (product) · DA-FE (implementation) |
| Date | 2026-12-16 |
| Related | [DESIGN_SYSTEM](../architecture/DESIGN_SYSTEM.md) (visual language) · [PRD](../requirements/PRD.md) · [USER_STORIES](../requirements/USER_STORIES.md) · [ACCEPTANCE_CRITERIA](../requirements/ACCEPTANCE_CRITERIA.md) · [ROUTING_SPECIFICATION](ROUTING_SPECIFICATION.md) · [RESPONSIVE_DESIGN](RESPONSIVE_DESIGN.md) |

The [DESIGN_SYSTEM](../architecture/DESIGN_SYSTEM.md) defines colours, type, spacing and component visuals. This document defines **what each screen contains, how users move through it, and how it behaves**.

---

## 1. UX Goals

| ID | Goal | Measure |
|---|---|---|
| UX-1 | A newcomer sees a real result within a minute | SM-20 / NFR-USE-01: ≤ 60 s for 4 of 5 testers |
| UX-2 | Users can find *why* something was flagged without help | NFR-USE-02: 4 of 5 testers |
| UX-3 | Model behaviour is understandable at a glance | Model view readable in < 30 s in usability sessions |
| UX-4 | Reviewing many findings is fast | Keyboard-only triage of 20 issues in < 3 min |
| UX-5 | The product feels trustworthy | SUS ≥ 70 (SM-23); explanation helpfulness ≥ 4/5 (SM-21) |

---

## 2. Information Architecture

```
Landing ── Demo (guest)
   │
 Sign in
   │
 Dashboard ──┬── Analyze ── Scan detail ──┬── Issues (default) ── Issue drawer
             │                            ├── Models
             │                            ├── Explain
             │                            └── Diff (R2)
             ├── History ── Scan detail
             ├── Insights (R2)
             ├── Repositories (R2) ── Repo ── Scan detail
             ├── Search (R3)
             ├── Settings (Preferences · Privacy & AI · Integrations)
             └── Admin (Overview · Queues · Users · Models · AI)
```

Primary objects and their identity on screen:

| Object | Shown as | Always visible facts |
|---|---|---|
| Scan | Row / header | Title (first function name or file), language, risk score + band, issue counts by severity, time, model set |
| Issue | Row / drawer | Severity (icon + label), message, location, source (Rule / Models), confidence, verdict |
| Unit (function) | Editor range / table row | Name, lines, three model probabilities, ensemble, agreement |
| Model | Chip with fixed colour | Name, version, calibrated probability |

---

## 3. Key Flows

### 3.1 First result as a guest (J-1, US-041/042)

| Step | Screen | User does | System shows |
|---|---|---|---|
| 1 | Landing | Clicks **Try an example** | `/demo?example=c-strcpy`, editor pre-filled, hint "Press Analyze or Ctrl+Enter" |
| 2 | Demo | Clicks **Analyze** | Button loading state; results skeleton in the right panel |
| 3 | Demo | — (≤ 3 s) | Risk hero, issue list, inline markers, Models tab badge "3 models" |
| 4 | Demo | Opens **Models** tab | Three model cards + ensemble; agreement "2/3 agree" |
| 5 | Demo | Clicks an issue | Drawer: What / Why / Fix; banner "Sign in to save scans and see your history" |

### 3.2 Analyze and understand (J-2, US-004/005/013/015)

1. `/analyze` → paste code. Language chip shows "Detected: C (98%)" as soon as typing pauses (client hint) and is confirmed by the result.
2. **Analyze** (Ctrl/⌘+Enter). Same code again ⇒ result marked "Cached" with a subtle tag.
3. Results panel: risk hero → issue list (sorted by severity) → markers in editor.
4. `F8` jumps to the next issue in the editor and opens its hover card; `Enter` on a list row opens the drawer.
5. Drawer: rule/model explanation, CWE link, "Why did the models think so?" (R2: SHAP bars, token heatmap toggle), AI explanation (R2 flag, after consent).
6. Result URL is `/scans/{id}`; the analyze page shows **Open full scan**.

### 3.3 Reduce noise (J-3, US-021/026/036)

1. In the drawer: **False positive** (key `2`) → row dims with "Suppressed" tag; toast "Marked as false positive · Undo".
2. Policy switch Balanced → **Precision**: labels update instantly; count announcement "12 issues shown (was 19)".
3. **Make default** link next to the switch → saves preference; toast confirms.

### 3.4 Learn over time (J-4, US-023/024/025/029)

Dashboard → KPI row → click a category bar "Memory safety" → Results view filters to that category and History highlights scans containing it → open a scan → its issues.

### 3.5 Scan a repository (J-5, US-007/008/009/030, R2)

`/repos` → **Connect GitHub** (GitHub App install, returns to `/repos`) → choose repo → branch → **Scan** → `/scans/{id}` progress view (phase, files done/total, current file, partial results streaming in) → completion toast → heatmap + issue list; **Export** menu (JSON · SARIF · PDF).

### 3.6 Operate (J-7, US-038/039/040)

`/admin` overview tiles (health per service, RPM, error rate, queue depth, cache hit rate, AI spend) → Queues: failed jobs with error code, **Retry** / **Discard** (confirm dialog) → Users: search, disable (confirm with reason), quota edit.

---

## 4. Screen Specifications

Layouts follow the app shell and grid in [DESIGN_SYSTEM §4.1](../architecture/DESIGN_SYSTEM.md). Wireframes are for desktop (≥ 1280 px); smaller widths are in [RESPONSIVE_DESIGN §5](RESPONSIVE_DESIGN.md).

### 4.1 Landing `/`

```
┌ Header: logo · Docs · Sign in ───────────────────────────────────────────┐
│ H1: Find risky code. See why. Learn from it.                             │
│ Sub: Rules + 3 ML models, explained, with your history.                  │
│ [Try an example]  [Sign in with Google]                                  │
│ ┌ Example cards (3): C buffer copy · Python SQL injection · JS eval ─┐   │
│ How it works: Paste → 3 models + rules → Explained results → History    │
│ Model transparency strip (three model chips with one-line roles)        │
│ Footer: privacy · "Your code is not stored unless you choose to"        │
└──────────────────────────────────────────────────────────────────────────┘
```

### 4.2 Analyze `/analyze` and Demo `/demo`

```
┌ PageHeader: Analyze code            [Upload files] [Policy: Balanced ▾] ┐
├───────────────────────────────┬─────────────────────────────────────────┤
│ Toolbar: Language [Auto ▾]    │ RESULTS                                 │
│ Examples ▾ · Clear · 214 lines│ ┌ Risk 82 · Critical ┐  Cached · 0.8 s  │
│                               │ Tabs: Issues (5) | Models               │
│  Monaco editor                │ ┌ Filter: severity ▾ category ▾ ┐       │
│  (markers, unit outlines)     │ ● High  strcpy without bounds  L3       │
│                               │ ● Med   Unchecked malloc       L9       │
│                               │ ◆ Model Function likely risky  L1–15    │
│ [Analyze  Ctrl+Enter]         │ [Open full scan →]                      │
└───────────────────────────────┴─────────────────────────────────────────┘
```

| Element | Behaviour |
|---|---|
| Editor | Monaco; placeholder text with shortcut hint; size counter turns warning at 1,800 lines and error above 2,000 (matches limit) |
| Language | `Auto` by default; manual override list from `/config`; ambiguous result opens the picker with candidates |
| Analyze | Primary button; disabled when empty, over limit or pending; shows elapsed time after 1 s |
| Results empty | Illustration-free `EmptyState`: "Paste code and press Analyze to see findings." |
| Degraded | `DegradedBanner` above results: "ML models are unavailable right now. Showing rule-based findings only." |
| Experimental language | For Python/JS: note under the Models tab title and on model cards |
| Upload (R2) | Opens a dialog with the dropzone; on accept → navigates to the scan progress view |
| Demo differences | Banner "Guest mode: results are not saved"; Upload and History hidden; remaining guest analyses shown ("3 left today") |

### 4.3 Scan detail `/scans/[id]`

```
┌ Breadcrumbs: History › auth/login.c                                     ┐
│ ┌ Risk 64 High ┐  C · 3 files · model set 2027.01.0 · 2 h ago          │
│ │ ▮▮▮▮▮▮▱▱▱▱   │  Critical 1 · High 3 · Medium 6 · Low 2               │
│ └──────────────┘  [Re-scan] [Export ▾] [Delete]                        │
│ Tabs: Issues | Models | Explain | Diff                                  │
├─────────────────────────────────────────────────────────────────────────┤
│ Issues tab: filters row · grouped virtual list (left 5/12) │ code viewer│
│                                                            │ (7/12)     │
└─────────────────────────────────────────────────────────────────────────┘
```

| Tab | Content |
|---|---|
| **Issues** | Filter bar (severity, category, source, group by, sort); grouped list; read-only code viewer with markers if code is available (transient 24 h or opted-in), otherwise "Code not stored · Paste it again to view inline" |
| **Models** | Policy switch · three `ModelCard`s + `EnsembleCard` (weights shown as "0.5 × 0.88 + 0.3 × 0.79 + 0.2 × 0.74 = 0.83") · `AgreementMatrix` · units table (name, lines, three probabilities, ensemble, agreement, latency) with filter "Disagreement only" · highlight-by-model (R2) |
| **Explain** (R2) | Unit picker → SHAP chart for XGBoost and Gradient Boosting · token heatmap toggle on the code viewer · plain-language summary "Top factors: 3 calls to strcpy, nesting depth 5" |
| **Diff** (R2) | `DiffSummary` (Fixed / New / Persisting with risk delta) + list per group |
| **Running state** | When status is queued/running: `JobProgress` replaces the tabs; partial file results list; **Cancel** (confirm) |

### 4.4 Issue drawer (right sheet, 480 px)

```
┌ ● High · CWE-120 Buffer Copy without Checking Size ↗   [✕] ┐
│ src/auth/login.c:42 · Rule c.unsafe-strcpy · Confidence 0.95│
│ WHAT   strcpy copies without a length limit.                │
│ WHY    Input longer than the buffer overwrites memory …     │
│ FIX    Use strncpy/strlcpy with the buffer size …  [Copy]   │
│ MODELS CodeBERT 0.91 · XGBoost 0.83 · GB 0.77 · 3/3 agree   │
│ ▸ Why did the models think so?   (SHAP · heatmap, R2)       │
│ ▸ AI explanation (AI-generated)   (R2, consent)             │
│ Feedback: (Confirm)(False positive)(Won't fix) + note       │
└─────────────────────────────────────────────────────────────┘
```

Navigation inside the drawer: `↑`/`↓` previous/next issue without closing; `Esc` closes; URL `?issue=` updates (push).

### 4.5 Dashboard `/dashboard` (FR-DASH-01 – 04)

```
┌ PageHeader: Dashboard        Range [7d|30d|90d]   Language [All ▾]       ┐
│ KPI: Scans (30d) 42 ▲8 │ Avg risk 47 ▼5 │ Open issues 63 │ Fix rate 38% │
├──────────────────────────────────────────┬──────────────────────────────┤
│ RESULTS (latest or selected scan) 7/12   │ MODEL OUTPUTS 5/12           │
│ scan picker · top issues list            │ 3 model cards (compact)      │
│ category bars (click to filter)          │ agreement badge · ensemble   │
├──────────────────────────────────────────┴──────────────────────────────┤
│ HISTORY: risk trend (selected scan marked) · recent scans table         │
└─────────────────────────────────────────────────────────────────────────┘
```

| Interaction | Result |
|---|---|
| Click a history row or trend point | That scan becomes the selected scan in Results and Model outputs (`?scan=`) |
| Click a category bar | Results filter to the category; trend shows that category's count series |
| Click a model card | Results highlight that model's findings; History table adds that model's average probability column |
| Change range/language | All three views update; KPI deltas compare with the previous period |
| Empty account | Single onboarding card: "Run your first analysis" + example button |

### 4.6 History `/history`

One-row filter bar (range, language, min risk, search by title) → `RiskTrendChart` → `ScanTable` (title, language, risk, counts, date; row actions: open, re-scan, delete). Bulk delete is not offered (avoid accidents).

### 4.7 Insights `/insights` (R2)

Top recurring weaknesses (category, occurrences, trend arrow, last seen) → for each: short lesson, two examples from the user's own scans (links), "Mark as learned" (hides for 30 days). Empty state until ≥ 3 scans.

### 4.8 Repositories (R2)

`/repos`: Connect GitHub card or list of linked repos (name, last scan risk, PR bot status). `/repos/[id]`: branch select, **Scan now**, `RepoHeatmap` of the latest scan, scans list, PR bot switch with explanation of what it comments.

### 4.9 Settings

| Section | Fields |
|---|---|
| Preferences | Default policy (radio + explanation of each), minimum severity, theme (light/dark/system), **Save code with history** (off by default; explains retention) |
| Privacy & AI | AI consent per provider (Anthropic, Voyage) with what is sent; data export (R2); **Delete account** (type-to-confirm dialog, explains what is deleted) |
| Integrations | GitHub App status, manage on GitHub link, disconnect |

### 4.10 Admin

Overview tiles → Queues table (queue, waiting, active, failed; failed jobs list with code, attempts, last error, retry/discard) → Users table (email, role, scans, quota, status; disable with reason) → Models (versions, metrics table, prediction histogram) → AI usage (spend vs cap, requests, fallback rate).

---

## 5. Interaction Specifications

### 5.1 Keyboard shortcuts

| Keys | Context | Action | Ref |
|---|---|---|---|
| Ctrl/⌘ + Enter | Editor | Analyze | FR-UX-02 |
| F8 / Shift + F8 | Editor | Next / previous issue (opens hover) | FR-UX-02, US-018 |
| `j` / `k` (or ↓/↑) | Issue list | Move selection | US-018 |
| Enter | Issue list | Open drawer | — |
| Esc | Drawer, dialogs, palette | Close | — |
| `1` / `2` / `3` | Drawer focused | Confirm / False positive / Won't fix | DESIGN_SYSTEM §5.2 |
| Ctrl/⌘ + K | Anywhere (app) | Command palette | FR-UX-01 |
| `?` | Anywhere (not in inputs) | Shortcut help dialog | FR-UX-02 |
| `g` then `d` / `h` / `a` | Anywhere | Go to Dashboard / History / Analyze | — |

Single-letter shortcuts are disabled while focus is in an input or the editor, and can be turned off in Preferences (WCAG 2.1.4 Character Key Shortcuts).

### 5.2 Feedback and confirmation

| Action | Pattern |
|---|---|
| Reversible (verdict, suppress, policy) | Immediate + undo toast (5 s) |
| Destructive (delete scan, cancel job, admin discard, disable user) | Confirm dialog naming the object; destructive button style |
| Irreversible account deletion | Type-to-confirm ("delete my account") + summary of what is removed |
| Long operations | Inline progress (analysis), progress view (jobs), drawer section spinner (explanations) |
| Success after > 300 ms actions | Toast or inline confirmation (NFR-USE-04) |

### 5.3 Loading states

| Duration | Pattern |
|---|---|
| < 300 ms | No indicator |
| 300 ms – 1 s | Button spinner / skeleton |
| > 1 s | Skeleton + elapsed time for analysis ("Analyzing… 1.4 s") |
| > 10 s (jobs) | Progress view with phase and counts |

Page loads use skeletons matching the final layout (no full-page spinners).

---

## 6. Content and Microcopy

| Rule | Example |
|---|---|
| Say what happened and what to do | "Snippet too large (max 2,000 lines). Try uploading files instead." |
| Plain words for model concepts | "3 of 3 models agree this function is risky" not "ensemble positive, agreement 1.0" |
| Probabilities as numbers with context | "0.83 · 3/3 agree" (DP-3); never "83.000%" |
| Label AI text | "AI-generated · may be imperfect · grounded in the sources below" |
| Honest limits | "ML results are experimental for Python. Rules are the main signal." |
| No blame | "We couldn't parse line 14" not "Your code is invalid" |
| Privacy reassurance where it matters | Analyze footer: "Code is kept for 24 hours to show results, then deleted, unless you turn on Save code." |

All strings for a feature live in `features/<x>/copy.ts`.

---

## 7. States Matrix (every view)

| State | Required treatment |
|---|---|
| Loading | Skeleton of final layout |
| Empty | `EmptyState` with one next step (NFR-USE-05) |
| Error | `ErrorPanel` with message, retry and reference ID |
| Degraded | `DegradedBanner`, partial content still shown |
| Partial (streaming) | Progress + partial results with "Live" indicator |
| No permission | 403 page for admin areas (FR-AUTH-05); sign-in prompt for guest-limited actions |
| Offline | Top banner "You're offline. Changes will fail until you reconnect." (from `navigator.onLine`) |

---

## 8. Accessibility and Focus

| Situation | Behaviour |
|---|---|
| Route change | Focus moves to the page `<h1>`; title announced |
| Drawer open/close | Focus to drawer title; on close back to the originating row |
| Results arrive | Polite announcement: "Analysis complete. Risk 82, critical. 5 issues." |
| Filter change | Polite count announcement |
| Job progress | Polite phase changes; assertive on failure |
| Toasts | `role="status"`; undo reachable by keyboard (`Alt+Z` while visible) |
| Charts | Summary text + "View as table" |
| Colour | Severity and risk bands always with icon + label |

Full rules: [DESIGN_SYSTEM §7](../architecture/DESIGN_SYSTEM.md).

---

## 9. Onboarding

| Moment | Help |
|---|---|
| First sign-in | Dashboard onboarding card with 3 steps (Analyze · Read a finding · Check history) |
| First result | One-time coach mark on the Models tab: "See how each model scored this code" |
| First false positive | Tooltip explaining suppression and where to undo it |
| First visit to Settings › Privacy | Short explanation of code retention and AI consent |

Coach marks are dismissible, shown once, and stored in `localStorage` (no server state).

---

## 10. Usability Validation

| Study | When | Participants | Tasks | Success criteria |
|---|---|---|---|---|
| Hallway test (guest flow) | After M2 (S5) | 3 peers | J-1 | No blocker; time to first result recorded |
| Moderated test | Before beta (S9–S10) | 5 users across P1–P3 | J-1, J-2, J-3, J-4 | SM-20, NFR-USE-02; SUS ≥ 70 |
| Beta survey | Beta + 2 weeks | All beta users | In-app survey | SM-21, SM-23 |

Findings are logged as tasks with severity; S1/S2 UX issues block beta.
