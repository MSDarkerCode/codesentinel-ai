# Responsive Design: CodeSentinel AI (Web)

| Field | Value |
|---|---|
| Document ID | FE-07 |
| Version | 1.0 (Draft) |
| Owner | DA-FE |
| Date | 2026-12-16 |
| Related | [DESIGN_SYSTEM §4](../architecture/DESIGN_SYSTEM.md) · [UI_UX_SPECIFICATION §4](UI_UX_SPECIFICATION.md) · [COMPONENT_ARCHITECTURE](COMPONENT_ARCHITECTURE.md) · NFR-USE-06 · NFR-CMP-01 |

---

## 1. Goals and Scope

| ID | Goal |
|---|---|
| RD-1 | Usable from **360 px to 2560 px** wide (NFR-USE-06) |
| RD-2 | **Desktop-first** for deep work (editor, model comparison, repo heatmap); **mobile-complete** for reading results, history, dashboard, feedback and settings |
| RD-3 | No horizontal page scroll at any supported width (tables and code may scroll inside their own container) |
| RD-4 | Touch-friendly on coarse pointers: targets ≥ 44 × 44 px (DESIGN_SYSTEM §7) |
| RD-5 | Same features at every width; layouts change, capabilities don't, except where §7 says otherwise |

Browsers: latest two versions of Chrome, Edge, Firefox, Safari, including iOS Safari and Chrome on Android (NFR-CMP-01).

---

## 2. Breakpoints

From [DESIGN_SYSTEM §4](../architecture/DESIGN_SYSTEM.md) (Tailwind defaults):

| Name | Min width | Device class | Layout class |
|---|---|---|---|
| (base) | 0 (design from 360) | Phones portrait | **Compact** |
| `sm` | 640 | Large phones landscape | Compact |
| `md` | 768 | Tablets portrait | **Medium** |
| `lg` | 1024 | Tablets landscape, small laptops | **Expanded** |
| `xl` | 1280 | Laptops, desktops | Expanded (reference design) |
| `2xl` | 1536 | Large desktops | Expanded, content max-width 1440 px |

Also used:
- **Pointer** media queries: `(pointer: coarse)` enlarges targets and switches the editor default (§7); `(hover: none)` replaces hover-only affordances with taps.
- **Container queries** (`@container`) for components that live in panels of varying width (results panel, dashboard cards), so they adapt to *their* width, not the viewport.
- `prefers-reduced-motion`, `prefers-color-scheme` (theme "system").

---

## 3. Layout Principles

| Principle | Rule |
|---|---|
| Mobile-safe base styles, desktop layouts at `lg` | Base CSS works at 360 px; multi-column layouts begin at `md`/`lg` |
| Content max-width | 1440 px centred at `2xl`; editor workspace may span full width |
| Fluid type | Body 16 px at all sizes (inputs ≥ 16 px to stop iOS zoom); headings step down one level below `md` |
| Spacing | Page padding 16 px (compact) · 24 px (medium) · 32 px (expanded) |
| Stacking order | When columns collapse, the **primary task first**: results before charts; editor before results only on Analyze |
| Overflow | Tables: horizontal scroll inside the table container with sticky first column, or card layout (§6). Code: horizontal scroll inside the editor/viewer |
| Safe areas | `env(safe-area-inset-*)` padding on fixed bars (iOS) |
| Viewport units | `dvh` for full-height layouts (mobile browser bars) |

---

## 4. App Shell

| Element | Compact (< 768) | Medium (768–1023) | Expanded (≥ 1024) |
|---|---|---|---|
| Sidebar | Hidden; opened from a menu button as a left **sheet** (focus-trapped) | Collapsed rail 64 px (icons + tooltips) | 240 px; user can collapse to 64 px (persisted) |
| Top bar | 56 px: menu · logo · **New scan** icon · avatar; search moves into the sheet | Full top bar, search as icon | Full top bar with search field + ⌘K hint |
| Page header | Title + overflow menu (⋯) holding secondary actions | Title + primary action + overflow | Title + all actions |
| Breadcrumbs | Back link only ("‹ History") | Full | Full |
| Command palette | Full-screen dialog | Centered dialog | Centered dialog |
| Toasts | Bottom, full width, above safe area | Bottom-right | Bottom-right |

---

## 5. Page Behaviour by Layout Class

### 5.1 Analyze / Demo

| Compact | Medium | Expanded |
|---|---|---|
| Single column: toolbar → editor (min height 50 dvh) → sticky **Analyze** bar at bottom → results below; after analysis the page scrolls to results and offers "Back to code" | Stacked: editor top (60%), results bottom (40%), draggable divider | Side-by-side resizable panels: editor (min 480 px) / results (min 360 px, default 40%) |

### 5.2 Scan detail

| Area | Compact | Medium | Expanded |
|---|---|---|---|
| Header | Risk score inline + band; metadata collapsed under "Details" | Hero + metadata in two columns | Hero + metadata + actions in one row |
| Tabs | Scrollable tab bar | Tab bar | Tab bar |
| Issues tab | List only; code viewer opens as a full-screen sheet at the issue's line | List (5/12) + code (7/12) at `lg`; list only at `md` with code sheet | List + code side by side |
| Models tab | Model cards in a horizontal snap carousel (one card + peek), ensemble card first; agreement matrix with values; units as cards | 2 × 2 card grid; units table scrolls | 4 cards in a row; full units table |
| Explain tab | SHAP chart full width; heatmap in the code sheet | Same | Side by side |
| Running job | Progress card full width; partial results as list | Same | Progress + partial results table |

### 5.3 Issue drawer

| Compact | Medium | Expanded |
|---|---|---|
| Full-screen sheet with a sticky header (severity, close) and sticky feedback bar at the bottom; swipe-down to close is **not** used (accidental closes); explicit close button | Right sheet 80% width | Right sheet 480 px |

### 5.4 Dashboard (FR-DASH-01)

| Compact (< 768) | Medium (768–1023) | Expanded (≥ 1024) |
|---|---|---|
| KPI tiles in a 2 × 2 grid; the three views become **tabs** (Results · Models · History), selection shared through the URL | KPI row of 4; three views as **tabs** | KPI row; Results 7/12 + Model outputs 5/12; History full width |

Tabs below 1024 px follow [DESIGN_SYSTEM §4.1](../architecture/DESIGN_SYSTEM.md) and satisfy NFR-USE-06 ("collapses to tabs below 768 px") with margin. Cross-filtering still works: choosing a category in the Results tab shows a chip "Filtered: Memory safety" on the other tabs.

### 5.5 History, Insights, Repositories, Settings, Admin

| Page | Compact | Expanded |
|---|---|---|
| History | Filters in a bottom sheet ("Filters (2)") ; trend chart 200 px tall; scans as cards (title, risk, counts, date) | Filter bar row; chart 280 px; table |
| Insights | Single column of weakness cards | Two-column grid |
| Repositories | Repo cards; heatmap replaced by "Top risky files" list with a toggle to view the heatmap (pinch-zoom disabled; tap shows tooltip) | Heatmap + scans list |
| Settings | Sections as stacked cards; sub-navigation as a select | Left sub-nav + form |
| Admin | Tiles stack; tables scroll horizontally with sticky first column (admin use on phones is secondary) | Full tables |

---

## 6. Component Adaptation

| Component | Rule |
|---|---|
| `DataTable` | Declares a `mobileCard` renderer; below `md` renders cards unless the table opts into horizontal scroll (admin) |
| `IssueRow` | 40 px desktop → 56 px on coarse pointers; location moves to a second line below 400 px container width |
| `ModelCard` | Container query: < 280 px shows probability + label only; details in an expandable section |
| `RiskScore` | Hero size steps down below `md` (text-5xl → text-4xl) |
| `RiskTrendChart`, `CategoryBars` | `ResponsiveContainer`; fewer ticks below 480 px container width; tooltips on tap; "View as table" always available |
| `AgreementMatrix` | Always shows values; below 320 px container width becomes a list of pairs ("CodeBERT–XGBoost 86%") |
| `RepoHeatmap` | Minimum cell 24 px; below `md` defaults to the list view (§5.5) |
| `CommandPalette` | Full-screen on compact |
| `FeedbackBar` | Segmented control stays one row (labels shorten: "Confirm · False + · Won't fix") with full labels in `aria-label` |
| `PolicySwitch` | Segmented control; below 360 px container width becomes a select |
| Dialogs | Full-screen on compact; centred with max-width on larger |
| Tooltips | On `(hover: none)`, information in tooltips must also be reachable by tap (Popover) or visible inline |

---

## 7. Code Editing on Touch Devices

Monaco has limited support for touch editing on phones. Policy:

| Context | Default editor | Notes |
|---|---|---|
| Expanded or fine pointer | Monaco | Full features |
| Compact **and** coarse pointer | `SimpleCodeInput`: monospace `<textarea>` with line numbers, no autocorrect/autocapitalize, `spellcheck=false`, `inputmode="text"` | Toggle "Use full editor" switches to Monaco |
| Viewing results on compact | Read-only Monaco in the code sheet (scroll, markers, tap a marker to open the issue) | — |

Paste is the main input method on phones; **Paste from clipboard** button uses the Clipboard API when permitted. Uploads use the native file picker (ZIP or multiple files).

---

## 8. Performance on Mobile

| Rule | Detail |
|---|---|
| Don't ship Monaco to phones by default | `SimpleCodeInput` path avoids loading Monaco until needed |
| Lighter charts | Animations off; ≤ 90 points per series on compact (server aggregates by week for 90 d) |
| Images | Avatars only, sized via `next/image` |
| Network | Prefetch next likely routes only on fast connections (`navigator.connection.saveData` respected) |
| Targets | LCP ≤ 2.5 s and INP ≤ 200 ms on a mid-range Android profile (Lighthouse mobile, 4G throttling) |

---

## 9. Orientation, Zoom and Text Size

- Supports portrait and landscape; no orientation lock.
- Page zoom to 200% and browser text-size increases must not break layouts (WCAG 1.4.4, 1.4.10 reflow at 320 CSS px equivalent): content reflows into the compact layout.
- `maximum-scale` is never set; pinch-zoom stays enabled.

---

## 10. Testing Matrix

| Viewport | Device class | Tests |
|---|---|---|
| 360 × 740 | Android phone | Playwright project `mobile-chromium` (touch, coarse pointer): guest flow, results, drawer, dashboard tabs |
| 390 × 844 | iPhone | Playwright `mobile-webkit`: same subset |
| 768 × 1024 | Tablet portrait | Playwright `tablet`: dashboard tabs, analyze stacked layout |
| 1280 × 800 | Laptop | Full E2E (reference) |
| 1920 × 1080 | Desktop | Smoke + visual check |
| 2560 × 1440 | Large desktop | Manual check of max-width and density (NFR-USE-06) |

Automated checks per viewport: no horizontal page scroll (`document.documentElement.scrollWidth <= innerWidth`), axe scan, all primary actions reachable. Manual checks per release on one real Android and one real iOS device (NFR-USE-06 "manual test on 3 widths").
