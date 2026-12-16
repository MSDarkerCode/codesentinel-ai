# Design System: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-14 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Implementation | `packages/ui-tokens` (CSS variables + TS) · Tailwind CSS 4 `@theme` · shadcn/ui components in `apps/web/components/ui` |
| Related | [SYSTEM_DESIGN §3](SYSTEM_DESIGN.md) · NFR-A11Y-01–05 · NFR-USE-* |

---

## 1. Design Principles

| # | Principle | In practice |
|---|---|---|
| DP-1 | **Code first** | The editor and findings get the most space and the calmest styling; chrome recedes |
| DP-2 | **Severity is never colour alone** | Every severity shows icon + label + colour (NFR-A11Y-03) |
| DP-3 | **Honest certainty** | Probabilities shown as numbers with context ("0.83 · 3/3 agree"); no fake precision (two decimals max) |
| DP-4 | **Models have identities** | CodeBERT, XGBoost and Gradient Boosting each own one colour everywhere; nothing else uses those hues |
| DP-5 | **Calm density** | Dense data, generous spacing between groups, hairline dividers instead of heavy boxes |
| DP-6 | **Keyboard and screen reader first-class** | Every action reachable by keyboard; charts have table views |
| DP-7 | **Dark mode is designed, not inverted** | Dark tokens are chosen and contrast-checked separately |

---

## 2. Colour

All contrast ratios below were computed (WCAG 2.x relative luminance) against the stated surface. Chart colours were also run through a colour-vision-deficiency validator (§2.5).

### 2.1 Neutrals and surfaces

| Token | Light | Dark | Use | Contrast note |
|---|---|---|---|---|
| `--bg-page` | `#f9f9f9` | `#0b0b0b` | App background | — |
| `--bg-surface` | `#ffffff` | `#191919` | Cards, panels, chart surface | — |
| `--bg-raised` | `#ffffff` + shadow | `#222222` | Popovers, dialogs | — |
| `--bg-subtle` | `#f2f2f2` | `#242424` | Hover rows, code gutters, table stripes | — |
| `--text-primary` | `#191919` | `#efefef` | Body, headings | 17.6:1 / 15.3:1 |
| `--text-secondary` | `#666666` | `#9c9c9c` | Labels, axis text, metadata | 5.7:1 / 6.4:1 |
| `--text-disabled` | `#8a8a8a` | `#6b6b6b` | Disabled text only | 3.5:1 (exempt) |
| `--border-hairline` | `#e7e7e7` | `#303030` | Dividers, gridlines (decorative) | — |
| `--border-strong` | `#c2c2c2` | `#474747` | Card outlines, chart baselines | — |
| `--border-input` | `#8a8a8a` | `#7a7a7a` | Input and checkbox outlines | ≥ 3:1 (UI component) |

### 2.2 Brand and interaction

| Token | Light | Dark | Use | Contrast |
|---|---|---|---|---|
| `--brand` | `#5b3fd6` | `#9887ef` | Primary buttons, links, active nav, focus ring | 6.7:1 on white / 5.9:1 on `#191919` |
| `--brand-hover` | `#4c32bf` | `#ada0f3` | Hover/pressed | — |
| `--on-brand` | `#ffffff` | `#0b0b0b` | Text on brand fill | 6.7:1 / 6.6:1 |
| `--brand-tint` | `#efebfd` | `rgba(152,135,239,0.16)` | Selected rows, active tabs | — |
| `--focus-ring` | `#5b3fd6` (2px + 2px offset) | `#9887ef` | All focusable elements | ≥ 3:1 |
| `--danger-fill` | `#c42f30` | `#dc3c3d` | Destructive buttons | white text 5.5:1 / 4.4:1 → dark mode destructive buttons use **bold 16px+** labels or `#0b0b0b` text |

Violet was chosen as the brand hue because it is **not** one of the three model hues (DP-4).

### 2.3 Severity (status palette, fixed, never themed)

| Severity | Icon (lucide) | Fill / marker | Text (light) | Text (dark) | Tint bg (light / dark) |
|---|---|---|---|---|---|
| **Critical** | `octagon-alert` | `#dc3c3d` | `#b42324` (6.6:1) | `#ff7b7b` (7.0:1) | `#fde8e8` / `rgba(220,60,61,0.16)` |
| **High** | `triangle-alert` | `#f18a59` | `#a8461a` (5.9:1) | `#f18a59` (7.1:1) | `#fdeee6` / `rgba(241,138,89,0.16)` |
| **Medium** | `circle-alert` | `#fbb315` | `#8a5a00` (5.9:1) | `#fbb315` (9.7:1) | `#fef4dc` / `rgba(251,179,21,0.16)` |
| **Low** | `info` | `#8a8a8a` | `#666666` (5.7:1) | `#9c9c9c` (6.4:1) | `#f2f2f2` / `#242424` |
| Success / fixed | `circle-check` | `#0aac23` | `#006c10` (6.7:1) | `#53c556` (7.9:1) | `#e7f6e9` / `rgba(10,172,35,0.16)` |

Rules:
- Fill colours are for **icons, markers and small swatches**; text always uses the text column.
- Light-mode high/medium fills are below 3:1 on white **by design**; the icon shape and the label carry the meaning (DP-2).
- Status colours are **never** used as series colours in charts.

### 2.4 Model identity colours (categorical, fixed order)

| Slot | Model | Light | Dark | Secondary encoding |
|---|---|---|---|---|
| 1 | **CodeBERT** | `#257de0` | `#338ced` | Label "CodeBERT" + `brain` icon |
| 2 | **XGBoost** | `#f47230` | `#e76624` | Label "XGBoost" + `trees` icon |
| 3 | **Gradient Boosting** | `#00b894` | `#00a888` | Label "Gradient Boosting" + `git-branch` icon |
| — | **Ensemble** | `--text-primary` | `--text-primary` | Dashed outline / dashed line + "Ensemble" label |

### 2.5 Validation results (chart colours)

Validator run on the three model colours (all-pairs, because scatter and agreement views show all three together):

| Mode | Lightness band | Chroma | CVD separation (worst pair) | Normal-vision floor | Contrast vs surface |
|---|---|---|---|---|---|
| Light (`#ffffff`) | PASS | PASS | PASS (ΔE 12.6) | PASS (ΔE 23.0) | **WARN**: XGBoost 2.9:1, GBM 2.5:1 |
| Dark (`#191919`) | PASS | PASS | PASS (ΔE 12.8) | PASS (ΔE 19.4) | PASS |

**Relief rule (light-mode WARN):** model marks are **always direct-labelled** with the model name and value, and every model chart has a table view. This is mandatory, not optional.

Consequences:
- At most **three** categorical series ever appear in one chart (the three models). Other multi-category data uses a **single-hue** bar chart, not more hues.
- Issue **categories** (memory-safety, injection…) are shown as one-colour horizontal bars sorted by count, never as a multi-hue pie.

### 2.6 Sequential and metric colours

| Purpose | Encoding | Values |
|---|---|---|
| **Risk magnitude** (repo heatmap/treemap, risk cells) | Sequential blue ramp, light → dark = low → high risk | `#cce3fd` `#9dc8f7` `#6aabf1` `#338ced` `#2370cd` `#1757ac` `#0e3d7e` (7 steps for 0–100) |
| **Single-metric series** (risk trend line, scans/day, category counts) | One colour: violet | Light `#6a4ce2`, dark `#9887ef` |
| **Token attribution heatmap** (CodeBERT) | Brand violet at 10 opacity steps (0.06 → 0.60) behind tokens | Text stays `--text-primary` on every step |
| **Diverging** (risk delta in diffs: better ↔ worse) | Green ↔ red with grey midpoint | `#0aac23` ↔ `#dc3c3d`, midpoint `#efefef` / `#383838`, **plus** ▲/▼ and signed number |

Risk **bands** (for badges and text) reuse severity: 0–24 *Low*, 25–49 *Moderate* (medium tokens), 50–74 *High*, 75–100 *Critical*, always with the number ("High · 68").

---

## 3. Typography

| Role | Family | Source | Licence |
|---|---|---|---|
| UI | **Inter** (variable) | `next/font/google` (self-hosted at build) | SIL OFL 1.1 |
| Code, IDs, numbers in tables | **JetBrains Mono** | `next/font/google`; also set in Monaco | SIL OFL 1.1 |
| Fallbacks | `system-ui, -apple-system, "Segoe UI", sans-serif` / `ui-monospace, SFMono-Regular, Menlo, monospace` | — | — |

### 3.1 Type scale (rem at 16px root)

| Token | Size / line height | Weight | Use |
|---|---|---|---|
| `text-xs` | 12 / 16 | 400–500 | Badges, captions, axis ticks |
| `text-sm` | 14 / 20 | 400–500 | Default UI text, tables, issue list |
| `text-base` | 16 / 24 | 400 | Body, explanations |
| `text-lg` | 18 / 28 | 600 | Card titles, panel headers |
| `text-xl` | 20 / 28 | 600 | Section headers |
| `text-2xl` | 24 / 32 | 600 | Page titles |
| `text-3xl` | 30 / 36 | 600 | KPI values |
| `text-4xl` | 36 / 40 | 700 | Hero risk score, landing headline |
| `code-sm` | 13 / 20 (mono) | 400 | Monaco default, inline code |

Rules: weights 400 / 500 / 600 / 700 only; `font-variant-numeric: tabular-nums` for tables, axis ticks and counters; proportional figures for hero numbers; max line length 72ch for prose (explanations, docs).

---

## 4. Spacing, Layout, Shape

| Scale | Values |
|---|---|
| Spacing (4px base) | `0, 1=4, 2=8, 3=12, 4=16, 5=20, 6=24, 8=32, 10=40, 12=48, 16=64` px |
| Radius | `sm 4px` (badges, bar ends) · `md 6px` (inputs, buttons) · `lg 8px` (cards) · `xl 12px` (dialogs) · `full` (avatars, pills) |
| Shadow | `sm: 0 1px 2px rgba(0,0,0,.06)` · `md: 0 4px 12px rgba(0,0,0,.08)` (popovers) · dark mode uses borders instead of shadows |
| Borders | 1px hairline; 2px only for focus and selected states |
| Breakpoints | `sm 640` · `md 768` · `lg 1024` · `xl 1280` · `2xl 1536` |
| Z-index | `base 0` · `sticky 10` · `dropdown 20` · `overlay 30` · `dialog 40` · `toast 50` · `palette 60` |
| Motion | `fast 120ms` (hover) · `base 200ms` (panels, tabs) · `slow 300ms` (dialogs); easing `cubic-bezier(0.2, 0, 0, 1)`; **all** non-essential motion off under `prefers-reduced-motion` |

### 4.1 App shell

```
┌──────────────────────────────────────────────────────────────────────────┐
│ Top bar (56px): logo · search ⌘K · New scan · theme · avatar             │
├──────────┬───────────────────────────────────────────────────────────────┤
│ Sidebar  │ Page header (title · breadcrumbs · actions)                   │
│ 240px    │ ───────────────────────────────────────────────────────────── │
│ (64px    │ Content grid: 12 columns, 24px gutters, max-width 1440px      │
│ collapsed│                                                               │
│ < lg)    │                                                               │
└──────────┴───────────────────────────────────────────────────────────────┘
```

| Page | Layout |
|---|---|
| Dashboard | KPI row (4 tiles) → two columns (Results 7/12, Model outputs 5/12) → History full width; below `lg` the three views become tabs |
| Analyze | Resizable split: editor (min 480px) / results panel (min 360px, default 40%); below `md`: editor on top, results below |
| Scan detail | Header with risk hero + metadata → tabs (Issues · Models · Explain · Diff) |
| History | Filter bar (one row) → trend chart → table |

---

## 5. Components

Built on shadcn/ui (Radix) primitives; domain components live in `components/{issues,models,history,editor,charts}`.

### 5.1 Primitives (shadcn/ui)

Button (primary · secondary · ghost · destructive · link; sizes sm/md/lg; loading state) · Input · Textarea · Select · Combobox · Checkbox · Switch · Radio group · Tabs · Dialog · Sheet (drawer) · Popover · Tooltip · Dropdown menu · Command (⌘K) · Toast (sonner) · Badge · Card · Table · Skeleton · Progress · Separator · Avatar · Breadcrumb · Resizable panels · Scroll area.

### 5.2 Domain components

| Component | Anatomy | States | Notes |
|---|---|---|---|
| `SeverityBadge` | icon + label (+ count) on tint | 4 severities | Never colour-only |
| `RiskScore` | number (hero/inline) + band label + 0–100 meter | loading, unavailable | Meter is a single bar on a neutral track with 4 band ticks |
| `ModelChip` | model colour swatch (8px square, radius 2) + name + icon | selected, dimmed | Used in legends, cards, filters |
| `AgreementBadge` | `3/3` · `2/3` · `1/3` with three dots coloured by model (filled = flagged, hollow = not) | — | Dots ≥ 8px, 2px gap |
| `IssueRow` | severity icon · message (1 line, truncated) · location `file:line` (mono) · source tag · confidence | hover, selected, suppressed (60% opacity + "Suppressed" tag), status | Height 40px; virtualized |
| `IssueDetailDrawer` | header (severity, CWE link) · What / Why it matters / How to fix · model scores · Why? (SHAP, heatmap) · feedback bar | loading, explain-unavailable | Opens from the right; `Esc` closes |
| `FeedbackBar` | Confirm · False positive · Won't fix (segmented) + note | optimistic, undo toast | Keyboard: `1`/`2`/`3` when the drawer is focused |
| `ModelCard` | model chip · probability (large) · label · confidence · latency · version | unavailable (degraded), selected | Grid of 3 + Ensemble card |
| `AgreementMatrix` | 3×3 grid of pairwise agreement % | — | Cells use the sequential blue ramp; value printed in every cell; table view |
| `ShapChart` | horizontal bars from base value; push-up (critical tint) / push-down (success tint) with signed values | loading, cached | Labels in plain words ("Calls to strcpy") |
| `TokenHeatmap` | Monaco decorations, violet opacity steps + legend | toggle on/off | Legend: "Lower ↔ Higher influence" |
| `RiskTrendChart` | single violet line, 2px, area fill 8% | empty (< 2 scans) | Crosshair tooltip; range tabs 7d/30d/90d |
| `CategoryBars` | single-hue violet horizontal bars, sorted | empty | Value label at bar end |
| `RepoHeatmap` | treemap, sequential blue by risk, 2px surface gaps | hover, selected | Tooltip: path, LOC, risk, issues; table view |
| `JobProgress` | phase label · progress bar · `done/total` · current file (mono) · live log | streaming, polling (subtle "Live updates paused, refreshing every 2 s" note), failed, cancelled | `aria-live="polite"` |
| `DiffSummary` | three columns Fixed / New / Persisting with counts + risk delta | — | Delta uses ▲/▼ + sign + colour |
| `DegradedBanner` | warning icon + message + "Learn more" | dismissible per scan | Yellow tint, text in `--text-primary` |
| `EmptyState` | icon (48px, secondary) + title + one sentence + one primary action | — | Every list and chart has one (NFR-USE-05) |
| `KpiTile` | label (secondary) + value (`text-3xl`) + delta vs previous period | loading skeleton | No sparkline clutter in R1 |

### 5.3 Editor (Monaco) theming

| Element | Light | Dark |
|---|---|---|
| Theme base | `vs` customized | `vs-dark` customized |
| Background | `#ffffff` | `#191919` |
| Line highlight | `#f2f2f2` | `#242424` |
| Marker squiggles | severity fill colours | same |
| Gutter icons | severity icons (12px) | same |
| Selected unit | `--brand-tint` whole-line background | same |
| Dimmed units (model highlight) | 50% opacity text | same |
| Font | JetBrains Mono 13/20 | same |

---

## 6. Data Visualization Rules

| Rule | Spec |
|---|---|
| Lines | 2px; ≥ 8px markers only on hover or for ≤ 12 points |
| Bars | Thin; 4px rounded data-end, square at the baseline; 2px surface gap between adjacent bars and stacked segments |
| Overlaps | 2px surface-coloured ring around overlapping dots |
| Gridlines | Horizontal hairlines only (`--border-hairline`); baseline `--border-strong` |
| Axes | `text-xs`, `--text-secondary`, tabular numbers; no axis titles when units are obvious from the chart title |
| Labels | Direct-label ≤ 4 series; legend for ≥ 2 series (none for a single series); never a number on every point |
| Text colour | Values and labels in text tokens, never in the series colour |
| One axis | No dual-axis charts; two measures → two charts |
| Hover | Crosshair + tooltip on line/area; per-mark tooltip on bars/cells; hit targets larger than marks (≥ 24px) |
| Filters | One row above the charts; date range presets (7/30/90 days) |
| Table view | Every chart has a "Table" toggle rendering the same data (NFR-A11Y-04) |
| Dark mode | Uses the dark steps in §2.4/§2.6, not an automatic inversion |
| Forced colours / print | Severity and model encodings fall back to icons, labels and a 45°/135° line texture |
| Probabilities | Two decimals (`0.83`); percentages with no decimals (`83%`); never show more precision than the model has |

---

## 7. Accessibility

| Area | Requirement |
|---|---|
| Contrast | Text ≥ 4.5:1 (≥ 3:1 for ≥ 18.66px bold / 24px); UI components and focus ≥ 3:1 (values in §2) |
| Focus | Visible 2px ring + 2px offset on every interactive element; never removed |
| Keyboard | Tab order follows layout; `Esc` closes overlays; shortcuts listed under `?`; skip-to-content link |
| Screen readers | Landmarks (`header`, `nav`, `main`); `aria-live` for job progress and toasts; charts have `aria-label` summaries + table views; icons decorative unless they carry meaning (then `aria-label`) |
| Editor | Monaco accessibility mode supported; issue list offers a non-editor way to reach every finding |
| Motion | `prefers-reduced-motion` disables transitions and the progress shimmer |
| Targets | ≥ 24×24px interactive targets (44px on touch layouts) |
| Language | `lang="en"`; plain-language messages; no jargon without a tooltip (CWE names explained) |
| Testing | axe-core in Playwright for key pages; manual keyboard pass per release (NFR-A11Y-01–05) |

---

## 8. Content Style

| Topic | Guideline | Example |
|---|---|---|
| Voice | Direct, calm, specific; no blame | "This copy may overflow `buf`." not "You wrote unsafe code." |
| Findings | What → why it matters → how to fix, one sentence each | — |
| Uncertainty | Say "likely" for model findings; show confidence | "Likely defect (0.83, 3/3 models agree)" |
| Errors | What happened + what to do next ([ERROR_HANDLING](ERROR_HANDLING.md)) | "Snippet too large (max 2,000 lines). Try uploading files instead." |
| Numbers | Thousands separators; units after values; relative times with absolute on hover | "1,240 units · 3 min ago" |
| Capitalization | Sentence case for headings, buttons and labels | "New scan", "Show suppressed" |
| AI labelling | Any LLM output labelled "AI-generated, check before use" (FR-OPT-01) | — |

---

## 9. Token Implementation

```css
/* packages/ui-tokens/tokens.css (excerpt) */
:root {
  color-scheme: light;
  --bg-page: #f9f9f9; --bg-surface: #ffffff; --bg-subtle: #f2f2f2;
  --text-primary: #191919; --text-secondary: #666666; --text-disabled: #8a8a8a;
  --border-hairline: #e7e7e7; --border-strong: #c2c2c2; --border-input: #8a8a8a;
  --brand: #5b3fd6; --brand-hover: #4c32bf; --on-brand: #ffffff; --brand-tint: #efebfd;
  --sev-critical: #dc3c3d; --sev-critical-text: #b42324; --sev-critical-tint: #fde8e8;
  --sev-high: #f18a59;     --sev-high-text: #a8461a;     --sev-high-tint: #fdeee6;
  --sev-medium: #fbb315;   --sev-medium-text: #8a5a00;   --sev-medium-tint: #fef4dc;
  --sev-low: #8a8a8a;      --sev-low-text: #666666;      --sev-low-tint: #f2f2f2;
  --model-codebert: #257de0; --model-xgboost: #f47230; --model-gboost: #00b894;
  --metric: #6a4ce2;
  --radius-md: 6px; --radius-lg: 8px;
  --font-sans: var(--font-inter), system-ui, -apple-system, "Segoe UI", sans-serif;
  --font-mono: var(--font-jetbrains), ui-monospace, SFMono-Regular, Menlo, monospace;
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --bg-page: #0b0b0b; --bg-surface: #191919; --bg-subtle: #242424;
  --text-primary: #efefef; --text-secondary: #9c9c9c; --text-disabled: #6b6b6b;
  --border-hairline: #303030; --border-strong: #474747; --border-input: #7a7a7a;
  --brand: #9887ef; --brand-hover: #ada0f3; --on-brand: #0b0b0b; --brand-tint: rgba(152,135,239,.16);
  --sev-critical-text: #ff7b7b; --sev-high-text: #f18a59; --sev-medium-text: #fbb315; --sev-low-text: #9c9c9c;
  --sev-critical-tint: rgba(220,60,61,.16); --sev-high-tint: rgba(241,138,89,.16);
  --sev-medium-tint: rgba(251,179,21,.16); --sev-low-tint: #242424;
  --model-codebert: #338ced; --model-xgboost: #e76624; --model-gboost: #00a888;
  --metric: #9887ef;
}
```

```css
/* apps/web/styles/globals.css: Tailwind 4 maps tokens to utilities */
@import "tailwindcss";
@import "@codesentinel/ui-tokens/tokens.css";
@theme inline {
  --color-page: var(--bg-page);
  --color-surface: var(--bg-surface);
  --color-fg: var(--text-primary);
  --color-fg-muted: var(--text-secondary);
  --color-brand: var(--brand);
  --color-sev-critical: var(--sev-critical);
  --color-model-codebert: var(--model-codebert);
  --font-sans: var(--font-sans);
  --font-mono: var(--font-mono);
}
```

`next-themes` sets `data-theme` on `<html>` (system / light / dark), matching FR-PREF-03. Any change to a chart colour requires re-running the palette validator (§2.5) and updating this document.

---

## 10. Governance

- Tokens are the only source of colour, type and spacing in components (lint rule bans raw hex in `apps/web/components/**` except token files).
- New components are added to the inventory here with states and accessibility notes.
- A visual review (screenshots in light and dark) is part of the PR checklist for UI changes.
