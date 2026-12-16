# State Management: CodeSentinel AI (Web)

| Field | Value |
|---|---|
| Document ID | FE-04 |
| Version | 1.0 (Draft) |
| Owner | DA-FE |
| Date | 2026-12-16 |
| Related | [ADR-0022](../architecture/ADR/0022-frontend-state-management.md) · [SYSTEM_DESIGN §3.4](../architecture/SYSTEM_DESIGN.md) · [FRONTEND_API_INTEGRATION](FRONTEND_API_INTEGRATION.md) · [ROUTING_SPECIFICATION §6](ROUTING_SPECIFICATION.md) |

---

## 1. State Categories and Their Homes

Every piece of state has exactly one home. Picking the home is the first design decision for any new feature.

| Category | Home | Examples | Rule of thumb |
|---|---|---|---|
| **Server state** | TanStack Query | Scans, scan detail, issues, trends, weaknesses, preferences, `/me`, `/config`, job state, admin data | "It came from the Gateway" |
| **Shareable view state** | URL search params | Filters, range, grouping, sort, selected scan, open issue | "Someone would want to share or bookmark it" |
| **Shared UI state** | Zustand store | Selected unit, hovered issue, highlighted model, panel sizes, palette open, editor draft (in memory) | "Several distant components need it, but it shouldn't be in the URL" |
| **Local UI state** | `useState` / `useReducer` | Dialog open, input text, hover inside one component | "Only this component cares" |
| **Form state** | React Hook Form + Zod | Settings forms, repo scan form, feedback note | "It's a form" |
| **Stream state** | Job-stream hook (reducer) feeding TanStack Query | SSE progress, AI token stream | "It arrives over time" |
| **Persisted per browser** | `localStorage` (guarded) | Editor font size, sidebar collapsed, dismissed tips, last guest language | "Personal, harmless if lost" |
| **Session** | Better Auth (cookie) + `/me` query | Signed-in user, role | "Who am I" |

Forbidden homes: user code in `localStorage`/`sessionStorage`/URL; tokens anywhere in client state except short-lived stream/upload tokens in memory; server data copied into Zustand.

```mermaid
flowchart LR
    URL[URL search params] -- parse --> Hooks[useUrlState hooks]
    Hooks -- filters --> Q[TanStack Query keys]
    Q -- data --> V[Views]
    Z[Zustand: selection, hover, panels] --> V
    V -- user actions --> URL
    V -- user actions --> Z
    V -- mutations --> M[useMutation] --> BFF[(BFF)] --> Q
    S[SSE / fetch streams] --> R[stream reducer] --> Q
```

---

## 2. Server State (TanStack Query)

### 2.1 QueryClient defaults

| Option | Value | Why |
|---|---|---|
| `staleTime` | 30 s (lists) · 5 min (`/config`, `/me`, model metadata) · `Infinity` (completed scan detail, which is immutable after completion) | Avoid refetch storms |
| `gcTime` | 10 min | Back/forward navigation is instant |
| `retry` | Up to 2 for retryable `ApiError` (`retryable: true`), 0 otherwise | Matches the error catalogue |
| `refetchOnWindowFocus` | `true` for lists and dashboard; `false` for scan detail | Fresh lists, stable detail |
| Errors | `throwOnError` for 404/403 (route boundaries), inline otherwise | — |

One `QueryClient` per request on the server (for dehydration) and one per browser tab.

### 2.2 Query keys (`lib/query/keys.ts`)

```ts
export const qk = {
  me: () => ["me"] as const,
  config: () => ["config"] as const,
  prefs: () => ["prefs"] as const,
  dashboard: (f: DashboardFilters) => ["dashboard", f] as const,
  scans: (f: HistoryFilters) => ["scans", f] as const,                 // infinite query (cursor)
  scan: (id: string) => ["scan", id] as const,
  scanIssues: (id: string, f: IssueFilters) => ["scan", id, "issues", f] as const,
  scanCode: (id: string) => ["scan", id, "code"] as const,
  scanDiff: (id: string) => ["scan", id, "diff"] as const,
  explain: (issueId: string, models: string[]) => ["explain", issueId, models] as const,
  trends: (range: Range) => ["trends", range] as const,
  weaknesses: () => ["weaknesses"] as const,
  job: (id: string) => ["job", id] as const,
  repos: () => ["repos"] as const,
  repo: (id: string) => ["repo", id] as const,
  admin: { overview: () => ["admin", "overview"] as const, queues: () => ["admin", "queues"] as const,
           users: (q: string) => ["admin", "users", q] as const, models: () => ["admin", "models"] as const },
} as const;
```

Keys are hierarchical so `invalidateQueries({ queryKey: ["scan", id] })` refreshes everything about one scan.

### 2.3 Mutations and cache updates

| Mutation | Endpoint | Optimistic? | On success | On error |
|---|---|---|---|---|
| Analyze snippet | `POST /analyze` | No (shows progress state) | `setQueryData(qk.scan(id))`; invalidate `["scans"]`, `["dashboard"]`, `["trends"]` | Error panel with catalogue message |
| Set feedback | `PUT /issues/{id}/feedback` | **Yes**: update issue verdict in `scanIssues` caches | Invalidate `["weaknesses"]` | Roll back + toast |
| Clear feedback (undo) | `DELETE /issues/{id}/feedback` | Yes | — | Roll back + toast |
| Re-evaluate policy | `POST /scans/{id}/reevaluate` | No (client relabels instantly from thresholds; server call persists) | Replace `scan` data | Toast, keep client labels |
| Update preferences | `PATCH /preferences` | Yes | Invalidate `["prefs"]`, `["me"]` | Roll back + inline error |
| Delete scan | `DELETE /scans/{id}` | Yes: remove from lists | Invalidate lists; navigate away if on the scan | Restore + toast |
| Start repo scan / upload | `POST /jobs`, `POST /uploads` | No | Navigate to `/scans/{scanId}` (progress view) | Inline error |
| Cancel job | `POST /jobs/{id}/cancel` | Yes: status `cancelling` | Stream delivers `cancelled` | Roll back |
| Admin retry / discard / user update | Admin endpoints | No | Invalidate admin keys | Toast |

Optimistic pattern (feedback example):

```ts
useMutation({
  mutationFn: (v: Verdict) => bff.put(`/issues/${issueId}/feedback`, v, { idempotent: true }),
  onMutate: async (v) => {
    await qc.cancelQueries({ queryKey: ["scan", scanId, "issues"] });
    const snapshots = qc.getQueriesData<IssuesPage>({ queryKey: ["scan", scanId, "issues"] });
    snapshots.forEach(([key, page]) => qc.setQueryData(key, setVerdict(page, issueId, v)));
    return { snapshots };
  },
  onError: (_e, _v, ctx) => ctx?.snapshots.forEach(([key, page]) => qc.setQueryData(key, page)),
  onSettled: () => qc.invalidateQueries({ queryKey: ["weaknesses"] }),
});
```

### 2.4 Policy switching without a request (US-021)

Scan detail includes each unit's ensemble probability and the three thresholds. `useEffectivePolicy()` returns the policy from the URL (`?policy=`) or preferences; a pure selector `labelUnits(units, thresholds[policy])` recomputes labels in memory (< 200 ms for 1,000 units, AC-F05-3). The server `reevaluate` call runs in the background only when the user chooses "Save as this scan's policy".

---

## 3. Server → Client Hand-off (RSC dehydration)

```tsx
// app/(app)/scans/[scanId]/layout.tsx (sketch)
export default async function ScanLayout({ params, children }) {
  const { scanId } = await params;
  const qc = makeServerQueryClient();
  await qc.prefetchQuery({ queryKey: qk.scan(scanId), queryFn: () => gatewayServer.getScan(scanId) });
  return <HydrationBoundary state={dehydrate(qc)}><ScanHeader scanId={scanId} />{children}</HydrationBoundary>;
}
```

Rule: a page's **first** data is fetched on the server; client components read it with `useQuery` (same key) and never refetch on mount because `staleTime` covers it.

---

## 4. Shared UI State (Zustand)

### 4.1 Store shape (`stores/ui.ts`)

```ts
type UiState = {
  // selection (scan views)
  selectedUnitId: string | null;
  hoveredIssueId: string | null;
  highlightedModel: "codebert" | "xgboost" | "gboost" | null;   // FR-MOD-05
  heatmapOn: boolean;                                            // token heatmap toggle
  // layout
  sidebarCollapsed: boolean;                                     // persisted
  analyzeSplit: number;                                          // editor/results ratio, persisted
  paletteOpen: boolean;
  // editor draft (memory only; never persisted)
  draft: { code: string; language: Lang | "auto" };
  actions: {
    selectUnit(id: string | null): void; hoverIssue(id: string | null): void;
    highlightModel(m: UiState["highlightedModel"]): void; toggleHeatmap(): void;
    setSidebar(c: boolean): void; setSplit(r: number): void; setPalette(o: boolean): void;
    setDraft(d: Partial<UiState["draft"]>): void; resetScanSelection(): void;
  };
};
```

| Rule | Detail |
|---|---|
| Selectors only | Components subscribe with narrow selectors (`useUi(s => s.hoveredIssueId)`) to avoid re-renders |
| Actions grouped | `actions` object is stable; components import `useUiActions()` |
| Persistence | `persist` middleware with a **partialize** that keeps only `sidebarCollapsed` and `analyzeSplit`; storage wrapped in try/catch |
| Reset | `resetScanSelection()` runs when `scanId` changes |
| SSR | Store created per request via a provider (no module singleton on the server) |
| Draft code | Kept in memory so navigating between Analyze and a result doesn't lose it; cleared on sign-out; never written to storage (privacy rule) |

### 4.2 Cross-view linking on the dashboard (FR-DASH-02)

Selections that should survive reload and be shareable (scan, category, model, range) go to the **URL**; transient linking (hover highlights between the issue list and the editor or chart) goes to **Zustand**.

| User action | Updates | Effect |
|---|---|---|
| Click a scan in History view | URL `scan=` | Results and Model views load that scan |
| Click a category bar | URL `category=` | Results filter; History shows scans containing that category |
| Click a model in Model view | URL `model=` + Zustand `highlightedModel` | Results highlight that model's findings |
| Hover an issue | Zustand `hoveredIssueId` | Editor line highlight, chart point emphasis |

---

## 5. URL State

`lib/url-state/` provides typed hooks built on `useSearchParams` + `useRouter().replace` (no extra dependency):

```ts
const issueFilters = defineParams({
  severity: p.enumList(["critical", "high", "medium", "low"]),
  category: p.stringList(),
  source: p.enumList(["rule", "ensemble"]),
  group: p.enum(["none", "file", "severity", "category", "source"]).default("none"),
  sort: p.enum(["-severity", "line", "-confidence"]).default("-severity"),
  issue: p.string().optional(),
});
const [filters, setFilters] = useUrlState(issueFilters);   // parsed + validated; invalid values dropped
```

| Rule | Detail |
|---|---|
| Replace vs push | Filter changes use `replace` (no history spam); opening a scan or issue uses `push` (Back closes it) |
| Defaults | Not written to the URL |
| Debounce | Text filters debounce 300 ms before writing |
| Server parity | Server Components parse the same schema from `searchParams`, so the first render matches |
| Query keys | Parsed filter objects are used directly in query keys (stable, sorted) |

Route-by-route parameters: [ROUTING_SPECIFICATION §6](ROUTING_SPECIFICATION.md).

---

## 6. Stream State

### 6.1 Job progress (`useJobStream(jobId)`)

A reducer over [API_CONTRACTS §5](../architecture/API_CONTRACTS.md) events:

```ts
type JobView = { status: "queued"|"running"|"completed"|"failed"|"cancelled"|"cancelling";
                 phase?: Phase; done: number; total: number; file?: string;
                 partials: { file: string; risk: number; issues: number }[];  // capped at last 200
                 transport: "sse" | "polling" | "idle"; error?: ApiError; lastSeq: number };
```

| Event | Reducer effect | Cache effect |
|---|---|---|
| `state` | Replace view | — |
| `progress` | Update counts/phase/file | — |
| `partial` | Append (dedupe by file) | — |
| `completed` | `status = completed` | Invalidate `qk.scan(scanId)`, `["scans"]`, `["dashboard"]` |
| `failed` / `cancelled` | Set status + error | Invalidate `qk.scan(scanId)` |

Events with `seq ≤ lastSeq` are ignored (duplicates after reconnect). Transport switching (SSE ↔ polling) is described in [FRONTEND_API_INTEGRATION §5.2](FRONTEND_API_INTEGRATION.md).

### 6.2 AI explanation stream (`useAssistStream`)

Holds `{ status, text (accumulated), citations, interactionId, fallback?: DeterministicExplanation }`. Text is appended in animation frames (not per token) to keep INP low. Completed results are written to the query cache under `["assist", "explain", issueId]` so reopening the drawer is instant.

---

## 7. Forms

| Form | Schema source | Submit |
|---|---|---|
| Preferences | Generated Zod from `gateway.yaml` (`PreferencesPatch`) | `PATCH /preferences` (optimistic) |
| Repo scan | `CreateJobRequest` | `POST /jobs` |
| Feedback note | Local schema (≤ 500 chars) | With verdict |
| Admin user update | `AdminUserPatch` | `PATCH /admin/users/{id}` |
| AI consent | `ConsentRequest` | `PUT /assist/consent` |

Server validation errors (`VALIDATION_ERROR` with `details.fields`) are mapped onto RHF fields with `setError`.

---

## 8. Session and Identity

- `useSession()` (Better Auth client) tells whether a session cookie is valid; **`/me`** (TanStack Query) gives role, limits, preferences and recent scans.
- On sign-out: `queryClient.clear()`, Zustand `reset()`, draft cleared, then redirect to `/`.
- On 401 from the BFF: show "Session expired" dialog; after re-sign-in, resume at the same URL (state is in the URL).

---

## 9. Anti-Patterns (rejected in review)

| Don't | Do |
|---|---|
| Copy query data into Zustand or `useState` | Read it with `useQuery` and derive with selectors |
| `useEffect` to fetch data | `useQuery` / RSC prefetch |
| Store filters only in component state | URL state hooks |
| One giant context for everything | Narrow providers (flags, theme, query) and Zustand selectors |
| Refetch everything after a mutation | Invalidate the narrowest keys (§2.3) |
| Persist anything containing user code | Memory only |

---

## 10. Tests

| Test | Tool |
|---|---|
| Query key factory stability; filter normalization | Vitest |
| Optimistic feedback with rollback on 500 | Vitest + MSW |
| Policy relabel performance (1,000 units < 200 ms) | Vitest benchmark |
| URL state parse/serialize round-trip; invalid values dropped | Vitest |
| Job stream reducer (duplicates, out-of-order, reconnect) | Vitest |
| Sign-out clears caches and draft | Playwright |
