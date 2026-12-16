# Component Architecture: CodeSentinel AI (Web)

| Field | Value |
|---|---|
| Document ID | FE-03 |
| Version | 1.0 (Draft) |
| Owner | DA-FE |
| Date | 2026-12-16 |
| Related | [DESIGN_SYSTEM §5](../architecture/DESIGN_SYSTEM.md) (visual specs of components) · [FRONTEND_ARCHITECTURE §5](FRONTEND_ARCHITECTURE.md) · [STATE_MANAGEMENT](STATE_MANAGEMENT.md) · [UI_UX_SPECIFICATION](UI_UX_SPECIFICATION.md) |

[DESIGN_SYSTEM §5](../architecture/DESIGN_SYSTEM.md) defines how each component **looks**. This document defines how components are **built**: layers, contracts, composition and rules.

---

## 1. Component Layers

```mermaid
flowchart TB
    P[Pages / layouts<br/>app/**] --> F[Feature containers<br/>features/*/components]
    F --> D[Domain components<br/>components/issues, models, editor, charts …]
    F --> C[Common components<br/>components/common]
    D --> C
    D --> U[UI primitives<br/>components/ui (shadcn/Radix)]
    C --> U
    U --> T[Tokens<br/>packages/ui-tokens]
```

| Layer | Knows about | Data | Examples |
|---|---|---|---|
| **L0 Tokens** | Nothing | CSS variables | `--sev-critical`, `--model-codebert` |
| **L1 UI primitives** | Tokens | Props only | `Button`, `Dialog`, `Tabs`, `Sheet`, `Tooltip`, `Command` |
| **L2 Common** | L1 | Props only | `EmptyState`, `ErrorPanel`, `Skeletons`, `RelativeTime`, `CopyButton`, `Kbd`, `MonoPath`, `DataTable` |
| **L3 Domain** | L1, L2, domain types | Props only (no fetching, no store) | `IssueRow`, `ModelCard`, `RiskScore`, `ShapChart`, `RepoHeatmap`, `JobProgress` |
| **L4 Feature containers** | Hooks, store, URL state, L1–L3 | Fetch + wire | `IssuesPanel`, `ModelOutputsView`, `HistoryView`, `AnalyzeWorkspace` |
| **L5 Pages / layouts** | Server data, guards, containers | RSC prefetch | `app/(app)/dashboard/page.tsx` |

Rules: lower layers never import higher layers (ESLint-enforced). L3 components are **pure** (same props ⇒ same output), which makes them easy to test, reuse in the dashboard and scan pages, and render from fixtures.

---

## 2. Inventory

### 2.1 L2 Common

| Component | Purpose | Key props |
|---|---|---|
| `EmptyState` | Every empty list/chart (NFR-USE-05) | `icon`, `title`, `description`, `action?` |
| `ErrorPanel` | Inline error with action and reference ID | `error: ApiError`, `onRetry?` |
| `Skeleton*` | Layout-matching placeholders | `variant: "table" \| "card" \| "chart" \| "editor"` |
| `RelativeTime` | "3 min ago" with full date in tooltip | `iso` |
| `MonoPath` | File path + line, truncated in the middle | `path`, `line?` |
| `CopyButton` | Copy with toast | `value`, `label` |
| `Kbd` | Keyboard shortcut chips | `keys: string[]` |
| `DataTable` | Accessible table with sort and optional virtualization | `columns`, `rows`, `sort`, `onSort`, `virtual?` |
| `ChartFrame` | Title, summary text, "View as table" toggle around any chart (NFR-A11Y-04) | `title`, `summary`, `table`, `children` |
| `LiveRegion` | Polite/assertive announcements | `message`, `politeness` |
| `FlagGate` | Renders children when a feature flag is on | `flag` |

### 2.2 L3 Domain

| Folder | Components |
|---|---|
| `components/issues/` | `SeverityBadge`, `IssueRow`, `IssueList` (virtualized), `IssueGroupHeader`, `IssueFilters` (presentational), `IssueDetail` (content of the drawer), `CweLink`, `SuppressedTag` |
| `components/models/` | `ModelChip`, `ModelCard`, `EnsembleCard`, `AgreementBadge`, `AgreementMatrix`, `PolicySwitch`, `ThresholdMarker`, `LatencyBar`, `ExperimentalLanguageNote` |
| `components/risk/` | `RiskScore` (hero/inline), `RiskBandLabel`, `RiskDelta` |
| `components/editor/` | `CodeEditor` (Monaco wrapper), `EditorToolbar`, `LanguageSelect`, `SimpleCodeInput` (textarea fallback) |
| `components/charts/` | `RiskTrendChart`, `CategoryBars`, `ShapChart`, `RepoHeatmap`, `KpiTile`, `ScoreHistogram` (admin) |
| `components/history/` | `ScanRow`, `ScanTable`, `DiffSummary` |
| `components/jobs/` | `JobProgress`, `UploadDropzone`, `SkippedFilesList` |
| `components/feedback/` | `FeedbackBar`, `UndoToastContent` |
| `components/assist/` | `AiExplanation` (streamed text + citations), `CitationList`, `AiLabel`, `ConsentDialog`, `AiFeedback` |
| `components/layout/` | `AppShell`, `Sidebar`, `TopBar`, `PageHeader`, `Breadcrumbs`, `CommandPalette`, `UserMenu`, `DegradedBanner` |
| `components/admin/` | `HealthTile`, `QueueTable`, `UserTable`, `ModelVersionTable` |

### 2.3 L4 Feature containers

| Container | Composes | Data |
|---|---|---|
| `AnalyzeWorkspace` | `ResizablePanels(CodeEditor, ResultsPanel)`, `EditorToolbar`, `UploadDropzone` (R2) | `useAnalyze`, Zustand draft |
| `ResultsPanel` | `RiskScore`, `DegradedBanner`, `Tabs(Issues, Models)` | Scan result |
| `IssuesPanel` | `IssueFilters`, `IssueList`, `IssueDrawer` | `useScanIssues`, URL filters, Zustand hover/selection |
| `IssueDrawer` | `Sheet(IssueDetail, ShapChart, AiExplanation, FeedbackBar)` | `useExplain`, `useAssistExplain`, `useFeedback` |
| `ModelOutputsView` | `ModelCard ×3`, `EnsembleCard`, `AgreementMatrix`, `PolicySwitch`, unit table | `useScan`, `useEffectivePolicy` |
| `HistoryView` | `RiskTrendChart`, `ScanTable` | `useHistory`, `useTrends` |
| `DashboardView` | KPI row + the three views above with linking | `useDashboard`, URL state |
| `ScanProgressView` | `JobProgress`, partial results list, Cancel | `useJobStream` |
| `RepoView` | Branch select, `RepoHeatmap`, scans list, PR bot switch | Repo hooks |
| `SettingsPreferencesForm`, `PrivacySettings` | Forms | Preferences, consent |
| `Admin*Page` | Admin tables and tiles | Admin hooks |

---

## 3. Component Contracts (key L3 components)

Types come from the generated API types (`Issue`, `UnitResult`, `Scan`, …) or narrow view models derived from them.

```ts
// IssueRow: one row, 40px, used inside a virtual list
type IssueRowProps = {
  issue: IssueView;                 // { id, severity, message, file?, line, source, confidence, suppressed, verdict? }
  selected: boolean;
  onSelect(id: string): void;       // click / Enter
  onHover?(id: string | null): void;
};

// ModelCard
type ModelCardProps = {
  model: "codebert" | "xgboost" | "gboost";
  score?: { probCal: number; labelUnderPolicy: boolean; latencyMs: number; version: string };
  state: "ok" | "unavailable" | "skipped";
  experimental?: boolean;           // Python/JS (ML_MODEL_SPECIFICATION §9)
  selected?: boolean; onSelect?(): void;
};

// RiskScore
type RiskScoreProps = { value: number | null; variant: "hero" | "inline"; loading?: boolean };

// CodeEditor (Monaco wrapper)
type CodeEditorProps = {
  value: string; onChange?(v: string): void; language: Lang | "plaintext"; readOnly?: boolean;
  markers?: EditorMarker[];         // from issues
  decorations?: EditorDecoration[]; // units, heatmap, model highlight
  revealLine?: number;
  onMarkerNavigate?(dir: 1 | -1): void;   // F8 / Shift+F8
  ariaLabel: string;
};

// JobProgress
type JobProgressProps = { view: JobView; onCancel?(): void };   // JobView from STATE_MANAGEMENT §6.1

// AiExplanation
type AiExplanationProps = {
  status: "idle" | "streaming" | "done" | "fallback" | "error";
  text: string; citations: Citation[]; fallback?: DeterministicExplanation;
  onRate?(rating: 1 | -1): void;
};
```

Contract rules:
- Props are **serializable view models**; no API client, query objects or store references.
- Events are named `onX` and receive IDs or values, not DOM events (except where a primitive needs it).
- Every component that can be empty, loading or errored accepts that state explicitly (`state`, `loading`) rather than guessing from `undefined`.
- `className` is accepted only on layout-level components (to avoid style overrides of domain visuals).

---

## 4. Patterns

| Pattern | Where | Example |
|---|---|---|
| **Container / presentational** | All data views | `IssuesPanel` (container) → `IssueList` + `IssueRow` (pure) |
| **Compound components** | Multi-part widgets with shared state | `<Tabs>`, `<ModelCompare.Root><ModelCompare.Card/>…`, `<Drawer.Header/Body/Footer>` |
| **Slots via children** | Layout components | `PageHeader` takes `title`, `actions`, `children` |
| **Variants with `cva`** | Visual variants | `Button`, `RiskScore` (`hero`/`inline`), `SeverityBadge` sizes |
| **Controlled + uncontrolled** | Inputs, tabs | Controlled when the value lives in the URL; uncontrolled otherwise |
| **Render-prop for charts' table view** | `ChartFrame` | Same data renders chart and table |
| **Adapter for third-party widgets** | Monaco, Recharts, d3 | `CodeEditor` hides Monaco APIs; mapping helpers convert issues → markers (pure, tested) |
| **Error boundary per widget** | Charts, editor, AI panel | A failing chart shows `ErrorPanel`, not a blank page |
| **Suspense for code-split widgets** | Monaco, heatmap, admin | `next/dynamic` + skeleton fallback |

### 4.1 Mapping helpers (pure functions, `lib/mappers/`)

| Helper | Input → output |
|---|---|
| `issuesToMarkers(issues)` | Issues → Monaco markers (severity mapping per [SYSTEM_DESIGN §3.5](../architecture/SYSTEM_DESIGN.md)) |
| `unitsToDecorations(units, selectedUnitId, highlightedModel)` | Unit ranges → decorations |
| `attributionsToDecorations(tokens)` | IG attributions → `.attr-0`…`.attr-9` classes |
| `labelUnits(units, threshold)` | Policy relabel (STATE_MANAGEMENT §2.4) |
| `groupIssues(issues, by)` | Grouped list model for the virtualizer |
| `toTrendSeries(points, range)` | Gateway trend → chart data with gaps |
| `toTreemap(files)` | Repo files → d3 hierarchy |

---

## 5. Accessibility Contracts

Each L3/L4 component documents and tests its accessibility contract.

| Component | Role / semantics | Keyboard | Announcements |
|---|---|---|---|
| `IssueList` | `listbox` with `option` rows (`aria-selected`), or `grid` when columns are shown | ↑/↓ or `j`/`k` move; `Enter` opens; `Home`/`End` | Count of results after filtering (polite) |
| `IssueDrawer` | Radix `Dialog` (modal sheet) with title | Focus trapped; `Esc` closes and returns focus to the row | — |
| `FeedbackBar` | `radiogroup` | `1`/`2`/`3` shortcuts when drawer focused; arrows inside group | "Marked as false positive. Undo available." |
| `PolicySwitch` | `radiogroup` | Arrows | "Policy set to Precision. 12 issues shown." |
| `ModelCard` | `article` with heading; selectable via `aria-pressed` button | `Enter`/`Space` | — |
| `AgreementMatrix`, all charts | `figure` + `figcaption` summary; table view | Tab to "View as table" | — |
| `JobProgress` | `progressbar` with `aria-valuenow/max`, status text | Cancel button | Phase changes (polite), completion/failure (assertive) |
| `CommandPalette` | `combobox` + `listbox` (cmdk) | ⌘K open, arrows, `Enter`, `Esc` | Result count |
| `CodeEditor` | Monaco's own a11y mode; labelled | Monaco keys; `F8`/`Shift+F8` | Hover content readable via Alt+F1 / issue list |
| `SeverityBadge` | Text label always present | — | — |

---

## 6. Styling Rules

| Rule | Detail |
|---|---|
| Tokens only | Colours, spacing, radii, shadows from tokens; no raw hex in components (lint rule) |
| Severity and model colours | Only through `SeverityBadge`, `ModelChip` and chart helpers; never ad-hoc |
| Class composition | `cn()` (clsx + tailwind-merge); variants via `cva` |
| Dark mode | Token swap via `.dark`; no `dark:` overrides of token colours inside domain components |
| Motion | Token durations; `motion-safe:` prefix for transitions |
| Density | Rows 40px (issues), 48px (tables); touch layouts add padding per [RESPONSIVE_DESIGN §6](RESPONSIVE_DESIGN.md) |

---

## 7. Performance Rules

| Rule | Detail |
|---|---|
| Virtualize long lists | `IssueList`, `ScanTable` (> 100 rows), admin tables |
| Memoize derived data | Mappers run in `useMemo` keyed by data identity; heavy ones (treemap layout) in a Web Worker if > 16 ms |
| Stable callbacks | `useCallback` for handlers passed to virtual rows; row components wrapped in `memo` |
| Narrow subscriptions | Zustand selectors per field |
| Lazy widgets | Monaco, `RepoHeatmap`, `ShapChart` (drawer only), admin pages |
| Charts | Data ≤ 365 points per series (server aggregates); animations off by default |
| Images | `next/image` for avatars; no large images in the app |

---

## 8. File and Naming Conventions

```
components/issues/IssueRow/
├── IssueRow.tsx          # component (PascalCase file = export name)
├── IssueRow.test.tsx     # Testing Library + axe
├── issue-row.fixtures.ts # props fixtures shared with the gallery
└── index.ts              # public export
```

| Item | Convention |
|---|---|
| Components | `PascalCase`; one exported component per file |
| Hooks | `useCamelCase` in `features/*/hooks/` |
| Mappers | `camelCase` pure functions in `lib/mappers/` with unit tests |
| Fixtures | Built from contract examples; no real code from users |
| Gallery | `app/(dev)/gallery/` renders every L2/L3 component with fixtures in light/dark; excluded from production builds by an env check (stand-in for Storybook to avoid a heavy dependency) |

---

## 9. Adding a New Component (checklist)

- [ ] Correct layer (§1); no upward imports
- [ ] Props contract typed; view model, not API client
- [ ] Loading, empty, error and disabled states covered
- [ ] Accessibility contract (§5) implemented and tested with axe
- [ ] Light and dark verified in the gallery
- [ ] Responsive behaviour defined ([RESPONSIVE_DESIGN](RESPONSIVE_DESIGN.md))
- [ ] Visual spec added to [DESIGN_SYSTEM §5.2](../architecture/DESIGN_SYSTEM.md) if it is a new domain component
