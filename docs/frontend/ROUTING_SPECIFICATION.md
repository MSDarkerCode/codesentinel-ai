# Routing Specification: CodeSentinel AI (Web)

| Field | Value |
|---|---|
| Document ID | FE-06 |
| Version | 1.0 (Draft) |
| Owner | DA-FE · DA-BE (auth checks) |
| Date | 2026-12-16 |
| Related | [FRONTEND_ARCHITECTURE](FRONTEND_ARCHITECTURE.md) · [AUTHENTICATION §3.3](../architecture/AUTHENTICATION.md) · [UI_UX_SPECIFICATION](UI_UX_SPECIFICATION.md) · [STATE_MANAGEMENT §5](STATE_MANAGEMENT.md) |

---

## 1. Access Levels

| Level | Who | Check |
|---|---|---|
| 🌐 **Public** | Anyone | None |
| 👤 **Guest-capable** | Anyone; extra features when signed in | Session optional |
| 🔒 **User** | Signed-in, not disabled | Session required |
| 👑 **Admin** | Signed-in with `role = "admin"` | Session + role on the server |

---

## 2. Route Map

| Path | Group | Access | Release | Page purpose | Key stories |
|---|---|---|---|---|---|
| `/` | marketing | 🌐 | R1 | Landing: value, example snippets, "Try it" and "Sign in" | US-041, US-042 |
| `/demo` | marketing | 👤 | R1 | Guest editor + results (limited) | US-041, US-042 |
| `/privacy` | marketing | 🌐 | Beta | Privacy notice (OQ-17) | — |
| `/docs/errors` | marketing | 🌐 | R1 | Error code explanations (linked from error envelopes) | NFR-USE-03 |
| `/login` | auth | 🌐 | R1 | Google sign-in; `?next=` return path | US-001 |
| `/dashboard` | app | 🔒 | R1 | Unified dashboard: results · model outputs · history | US-029 |
| `/analyze` | app | 🔒 | R1 | Editor + results for a new snippet; upload entry (R2) | US-004 – US-007 |
| `/scans/[scanId]` | app | 🔒 | R1 | Scan detail; tabs Issues · Models · Explain · Diff; job progress while running | US-008, US-013 – US-022, US-027 |
| `/history` | app | 🔒 | R1 | Scan list, filters, risk trend | US-023, US-024, US-028 |
| `/insights` | app | 🔒 | R2 | Recurring weaknesses and lessons | US-025 |
| `/repos` | app | 🔒 | R2 | Connected repositories, connect GitHub | US-009, US-031 |
| `/repos/[repoId]` | app | 🔒 | R2 | Repo scans, heatmap, PR bot toggle, new scan | US-009, US-030 |
| `/search` | app | 🔒 | R3 (flag `semanticSearch`) | Similar-code search | US-035 |
| `/settings` | app | 🔒 | R1 | Redirects to `/settings/preferences` | — |
| `/settings/preferences` | app | 🔒 | R1 | Policy, minimum severity, theme, save-code opt-in | US-036 |
| `/settings/privacy` | app | 🔒 | R2 | AI consent per provider, data export, account deletion | US-003, FR-AI-07 |
| `/settings/integrations` | app | 🔒 | R2 | GitHub App status | US-031 |
| `/admin` | app | 👑 | R1 | Overview: health, usage | US-038 |
| `/admin/queues` | app | 👑 | R2 | Queues and DLQ | US-039 |
| `/admin/users` | app | 👑 | R2 | Users, disable, quotas | US-040 |
| `/admin/models` | app | 👑 | R2 | Model versions, metrics | US-038 |
| `/admin/ai` | app | 👑 | R2 (flag `assist`) | AI usage and spend | FR-AI-12 |
| `/api/auth/*` | api | (Better Auth) | R1 | Sign-in flow, session, JWKS | — |
| `/api/bff/*` | api | 👤/🔒/👑 per allow-list | R1 | Proxy to Gateway | — |

Routes behind a feature flag return `notFound()` when the flag is off (server check), and their nav items are hidden.

---

## 3. App Router File Structure

```
app/
├── layout.tsx                    # html/body, fonts, ThemeProvider, FlagsProvider, QueryProvider, Toaster
├── not-found.tsx  forbidden.tsx  global-error.tsx
├── (marketing)/
│   ├── layout.tsx                # marketing header/footer
│   ├── page.tsx                  # /
│   ├── demo/page.tsx
│   ├── privacy/page.tsx
│   └── docs/errors/page.tsx
├── (auth)/
│   └── login/page.tsx
├── (app)/
│   ├── layout.tsx                # requireSession(); AppShell (sidebar, top bar, ⌘K)
│   ├── loading.tsx  error.tsx
│   ├── dashboard/page.tsx
│   ├── analyze/page.tsx
│   ├── scans/[scanId]/
│   │   ├── layout.tsx            # header (risk hero, metadata), TabNav
│   │   ├── page.tsx              # → issues tab (default)
│   │   ├── models/page.tsx
│   │   ├── explain/page.tsx
│   │   ├── diff/page.tsx
│   │   └── not-found.tsx
│   ├── history/page.tsx
│   ├── insights/page.tsx
│   ├── repos/page.tsx  repos/[repoId]/page.tsx
│   ├── search/page.tsx
│   ├── settings/layout.tsx  settings/page.tsx  settings/{preferences,privacy,integrations}/page.tsx
│   └── admin/
│       ├── layout.tsx            # requireAdmin()
│       ├── page.tsx  queues/page.tsx  users/page.tsx  models/page.tsx  ai/page.tsx
└── api/
    ├── auth/[...all]/route.ts
    └── bff/[...path]/route.ts
```

**Scan tabs are nested routes** (`/scans/scn_1/models`) rather than a `?tab=` param, so each tab has its own loading/error boundary and can be linked. Filters inside tabs use search params ([STATE_MANAGEMENT §5](STATE_MANAGEMENT.md)).

---

## 4. Route Protection

Three layers, from cheapest to authoritative ([AUTHENTICATION §3.3](../architecture/AUTHENTICATION.md)):

| Layer | Where | Check | On failure |
|---|---|---|---|
| L1 Optimistic | `proxy.ts` | Session cookie present for `(app)` paths | 307 → `/login?next={path}` |
| L2 Authoritative | `(app)/layout.tsx` → `requireSession()`; `admin/layout.tsx` → `requireAdmin()` | `auth.api.getSession()`; user not disabled; role for admin | `redirect("/login?next=…")`; admin → `forbidden()` → 403 page (FR-AUTH-05, [AUTHORIZATION_RULES AZ-4](../backend/AUTHORIZATION_RULES.md)) |
| L3 Data | Gateway | JWT, role, ownership | 401 / 403 / 404 surfaced by the UI |

```ts
// proxy.ts (sketch)
export const config = { matcher: ["/((?!_next|api/auth|favicon|.*\\..*).*)"] };
const APP = /^\/(dashboard|analyze|scans|history|insights|repos|search|settings|admin)(\/|$)/;
export function proxy(req: NextRequest) {
  if (APP.test(req.nextUrl.pathname) && !hasSessionCookie(req)) {
    const url = new URL("/login", req.url);
    url.searchParams.set("next", req.nextUrl.pathname + req.nextUrl.search);
    return NextResponse.redirect(url);
  }
  return NextResponse.next({ headers: securityHeaders(req) });   // CSP nonce etc.
}
```

```ts
// lib/auth-guards.ts (sketch)
export async function requireSession() {
  const s = await auth.api.getSession({ headers: await headers() });
  if (!s) redirect(`/login?next=${encodeURIComponent(currentPath())}`);
  if (s.user.disabled) redirect("/login?error=account_disabled");
  return s;
}
export async function requireAdmin() {
  const s = await requireSession();
  if (s.user.role !== "admin") forbidden();   // renders app/forbidden.tsx with HTTP 403 (FR-AUTH-05)
  return s;
}
```

### 4.1 Redirect rules

| Situation | Behaviour |
|---|---|
| Signed-in user opens `/login` | Redirect to `next` (if safe) or `/dashboard` |
| Signed-in user opens `/` | Show landing with "Go to dashboard" (no forced redirect, so the landing stays shareable) |
| Guest opens `/demo` after reaching the guest limit | Page loads; Analyze shows the sign-in prompt (`GUEST_LIMIT_REACHED`) |
| `next` parameter | Accepted only if it starts with `/` and not `//`; otherwise ignored (open-redirect guard, FS-7) |
| Session expires while on a page | Next BFF call returns 401 → client shows "Session expired" dialog → sign in → return to the same URL with state restored from the URL |
| Account disabled mid-session | BFF returns 403 `ACCOUNT_DISABLED` → sign out → `/login?error=account_disabled` |
| Deleted or someone else's scan | Gateway 404 → segment `not-found.tsx` ("We couldn't find that scan") |

---

## 5. Navigation

### 5.1 Sidebar (app shell)

| Item | Path | Icon (lucide) | Shown when |
|---|---|---|---|
| Dashboard | `/dashboard` | `LayoutDashboard` | Always |
| Analyze | `/analyze` | `Code2` | Always |
| History | `/history` | `History` | Always |
| Insights | `/insights` | `Lightbulb` | R2 |
| Repositories | `/repos` | `GitBranch` | Flag `repoScan` |
| Search | `/search` | `Search` | Flag `semanticSearch` |
| Settings | `/settings/preferences` | `Settings` | Always (bottom) |
| Admin | `/admin` | `Shield` | Role admin (bottom) |

Active item: `aria-current="page"` + 2px indicator; the sidebar collapses per [RESPONSIVE_DESIGN §4](RESPONSIVE_DESIGN.md).

### 5.2 Top bar

Logo (→ `/dashboard` or `/`), search / ⌘K button, **New scan** (→ `/analyze`), theme toggle, avatar menu (Settings, Privacy, Sign out).

### 5.3 Breadcrumbs

Shown on nested pages: `History › Scan scn_…` · `Repositories › octo/demo` · `Settings › Privacy` · `Admin › Queues`.

### 5.4 Command palette (⌘K, FR-UX-01, R2)

Navigation to every sidebar item, "New scan", "Open last scan", "Toggle theme", "Switch policy: Balanced / Precision / Recall", recent scans (from `cs:mem:{uid}:recent` via `/me`), and, on scan pages, "Go to issue…".

---

## 6. Search Parameters (URL state)

Defined and typed in `lib/url-state/` ([STATE_MANAGEMENT §5](STATE_MANAGEMENT.md)).

| Route | Params | Example |
|---|---|---|
| `/dashboard` | `range`, `lang`, `severity`, `category`, `model`, `scan` | `?range=30d&lang=c&scan=scn_1` |
| `/history` | `range`, `lang`, `minRisk`, `q`, `cursor`, `sort` | `?minRisk=50&sort=-createdAt` |
| `/scans/[id]` (issues) | `severity`, `category`, `source`, `group`, `sort`, `issue` | `?group=file&issue=iss_9` |
| `/scans/[id]/models` | `model`, `agreement`, `policy` | `?agreement=disagree` |
| `/analyze` | `example` (guest/demo), `lang` | `?example=c-strcpy` |
| `/repos/[repoId]` | `branch`, `scan` | `?branch=main` |
| `/login` | `next`, `error` | `?next=%2Fhistory` |

Rules: defaults are omitted from the URL; unknown or invalid values are dropped (not errors); `issue` opens the issue drawer, so sharing a link opens the same finding.

---

## 7. Page Metadata

| Route | `<title>` | Indexing |
|---|---|---|
| `/` | CodeSentinel AI: explainable code risk analysis | index |
| `/demo` | Try CodeSentinel AI | index |
| `/privacy`, `/docs/errors` | … · CodeSentinel AI | index |
| All `(app)` and `/login` | `{Page} · CodeSentinel AI` | `noindex` (also `X-Robots-Tag`) |

Each page sets a single `<h1>` matching the title's first part; route changes move focus to the `<h1>` and announce the page title ([UI_UX_SPECIFICATION §8](UI_UX_SPECIFICATION.md)).

---

## 8. Error and Empty Routes

| File | When | Content |
|---|---|---|
| `forbidden.tsx` (root) | Non-admin on `/admin/**` | "You don't have access to this page." + Dashboard link; HTTP 403. Uses Next's `forbidden()` (enable `experimental.authInterrupts` if the pinned version still requires it; otherwise render the same component with status 403) |
| `not-found.tsx` (root) | Unknown path | "Page not found" + links to Dashboard/Home |
| `scans/[scanId]/not-found.tsx` | 404 from Gateway | "We couldn't find that scan. It may have been deleted." + History link |
| `(app)/error.tsx` | Render or data error | Message from catalogue + "Try again" (`reset()`) + reference request ID |
| `global-error.tsx` | Root layout failure | Minimal page with reload button |
| `loading.tsx` | Segment loading | Skeleton of the real layout (no spinners for page loads) |

---

## 9. Tests

| Test | Covers |
|---|---|
| Playwright: unauthenticated access to every 🔒 route redirects to `/login?next=…` | L1 + L2 |
| Playwright: non-admin on `/admin/**` gets the 403 page | L2 |
| Unit: `next` sanitizer (absolute URLs, `//evil`, encoded variants) | FS-7 |
| Playwright: deep link with `?issue=` opens the drawer on that issue | §6 |
| Unit: URL param parsers drop invalid values | §6 |
