# Frontend Architecture: CodeSentinel AI (Web service)

| Field | Value |
|---|---|
| Document ID | FE-01 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma · DA-FE (implementation) · DA-BE (Better Auth server config) |
| Date | 2026-12-16 |
| Related | [SYSTEM_DESIGN §3](../architecture/SYSTEM_DESIGN.md) · [SERVICE_BOUNDARIES §3.1](../architecture/SERVICE_BOUNDARIES.md) · [DESIGN_SYSTEM](../architecture/DESIGN_SYSTEM.md) · [AUTHENTICATION](../architecture/AUTHENTICATION.md) · [ADR-0022](../architecture/ADR/0022-frontend-state-management.md) · [ADR-0008](../architecture/ADR/0008-live-progress-sse.md) |

**Frontend documents:** FRONTEND_ARCHITECTURE (this) · [UI_UX_SPECIFICATION](UI_UX_SPECIFICATION.md) · [COMPONENT_ARCHITECTURE](COMPONENT_ARCHITECTURE.md) · [STATE_MANAGEMENT](STATE_MANAGEMENT.md) · [FRONTEND_API_INTEGRATION](FRONTEND_API_INTEGRATION.md) · [ROUTING_SPECIFICATION](ROUTING_SPECIFICATION.md) · [RESPONSIVE_DESIGN](RESPONSIVE_DESIGN.md)

---

## 1. Responsibilities

The Web service is everything the user sees, plus sign-in. It owns no domain data and never calls the ML service ([SERVICE_BOUNDARIES SB-3, SB-5](../architecture/SERVICE_BOUNDARIES.md)).

| Owns | Does not own |
|---|---|
| Pages, layouts, navigation, accessibility, themes | Scans, issues, preferences (Gateway) |
| Google sign-in and sessions (Better Auth), identity collections | Rate limits, quotas, ownership (Gateway) |
| BFF route `/api/bff/*` (allow-listed proxy that attaches the Gateway JWT) | Scoring, risk, thresholds (ML) |
| Client caching of server data, UI state, URL state | Long-running work (Worker) |
| Monaco editor, charts, live-progress client | Calls to AI providers (Gateway) |

---

## 2. Technology

| Concern | Choice | Version | Notes |
|---|---|---|---|
| Framework | Next.js App Router | 16.5.x | Server Components, route handlers, `proxy.ts` (Next 16's name for middleware) |
| UI runtime | React | 19.3.x | `useOptimistic` not used for server data (TanStack Query handles optimistic updates) |
| Language | TypeScript `strict` | 6.0.x (pinned, ADR-0026) | |
| Styling | Tailwind CSS v4 + CSS variables from `packages/ui-tokens` | 4.3.x | Tokens per [DESIGN_SYSTEM §9](../architecture/DESIGN_SYSTEM.md) |
| Primitives | shadcn/ui (Radix), lucide-react icons | CLI 4.x / 1.x | Code copied into `components/ui` |
| Server state | TanStack Query | 5.x | |
| Client state | Zustand | 5.x | One small store + slices |
| Forms | React Hook Form + Zod | 7.x / 4.x | |
| Editor | `@monaco-editor/react` + monaco-editor | 4.7.x / 0.58.x | Client-only, lazy |
| Charts | Recharts; d3-hierarchy/d3-scale for the treemap | 3.x / 7.x | |
| Lists | TanStack Virtual | 3.x | |
| Palette, toasts, themes | cmdk, sonner, next-themes | 1.x / 2.x / 0.4.x | |
| Auth | Better Auth (server + client) | 1.7.x | Google provider, JWT plugin |
| API types | openapi-typescript + a thin fetch wrapper | 7.x | Generated from `packages/contracts/gateway.yaml` |
| Tests | Vitest, Testing Library, MSW, Playwright, axe | per [TESTING_STRATEGY](../delivery/TESTING_STRATEGY.md) | |

New runtime dependencies need an entry in [DEPENDENCIES](../architecture/DEPENDENCIES.md) and a licence check.

---

## 3. High-Level Structure

```mermaid
flowchart TB
    subgraph Browser
      RSC[Server-rendered HTML + RSC payload]
      CC[Client Components<br/>TanStack Query · Zustand · Monaco · charts]
      ES[EventSource / fetch streams]
    end
    subgraph Web[Next.js server]
      PX[proxy.ts<br/>optimistic auth redirect]
      SC[Server Components<br/>first payload]
      BFF[/api/bff/* route handler/]
      AUTH[/api/auth/* Better Auth/]
    end
    GW[Gateway /api/v1]
    G[Google OIDC]
    CC -->|cookie| BFF --> |Bearer JWT| GW
    SC -->|Bearer JWT, server-side| GW
    ES -->|stream/upload token| GW
    AUTH --> G
    PX --> SC
```

Three paths to the Gateway, each with one purpose:

| Path | Used for | Auth on the wire |
|---|---|---|
| **Server Component → Gateway** | First render of authenticated pages (dashboard, scan detail, history) | JWT minted server-side; never sent to the browser |
| **Client → BFF → Gateway** | All client-side reads and mutations | Session cookie to BFF; JWT from BFF to Gateway |
| **Client → Gateway directly** | SSE job progress, file uploads, AI streams (proposed) | Single-use scoped tokens from the BFF ([FRONTEND_API_INTEGRATION §5](FRONTEND_API_INTEGRATION.md)) |

---

## 4. Source Layout

```
apps/web/
├── app/
│   ├── (marketing)/            # /, /demo, /privacy, /docs/errors (static or static shell)
│   ├── (auth)/login/           # sign-in
│   ├── (app)/                  # authenticated shell: layout.tsx = sidebar + top bar + ⌘K
│   │   ├── dashboard/ analyze/ scans/[scanId]/ history/ insights/
│   │   ├── repos/ repos/[repoId]/ search/ settings/
│   │   └── admin/              # role-gated server-side
│   ├── api/auth/[...all]/route.ts    # Better Auth
│   ├── api/bff/[...path]/route.ts    # allow-listed proxy
│   ├── layout.tsx  global-error.tsx  not-found.tsx
├── components/
│   ├── ui/                     # shadcn primitives (owned copies)
│   ├── layout/ editor/ issues/ models/ history/ charts/ jobs/ assist/ admin/ feedback/ common/
├── features/                   # feature modules: hooks + components + tests per feature (§5)
│   ├── analyze/ scan/ dashboard/ history/ insights/ repos/ search/ settings/ admin/ assist/
├── lib/
│   ├── auth.ts auth-client.ts  # Better Auth server/client
│   ├── gateway/                # server client, browser (BFF) client, errors, generated types
│   ├── query/                  # QueryClient factory, query keys, defaults
│   ├── stream/                 # SSE client + polling fallback; fetch-stream parser
│   ├── url-state/              # typed search-param hooks
│   ├── flags.ts  config.ts  telemetry.ts  a11y.ts  format.ts
├── stores/                     # Zustand store and slices
├── styles/                     # globals.css, tokens.css (generated), monaco themes
├── proxy.ts
└── test/                       # Vitest setup, MSW handlers (generated from contract examples)
```

---

## 5. Module Boundaries inside the Web App

| Layer | May import | Must not import |
|---|---|---|
| `app/**` (routes) | `features/*`, `components/*`, `lib/*` | — |
| `features/<x>/` | `components/*`, `lib/*`, `stores/*`, **its own** files | Other features' internals (use their exported hooks via `features/<y>/index.ts`) |
| `components/<domain>/` | `components/ui`, `lib/format`, `lib/a11y` | `lib/gateway`, `stores`, TanStack Query (presentational only) |
| `components/ui/` | Radix, Tailwind utilities | Anything domain-specific |
| `lib/gateway/` | Generated types, `lib/config` | React |

Enforced with ESLint `no-restricted-imports` rules. The split keeps domain components reusable and testable with plain props ([COMPONENT_ARCHITECTURE §2](COMPONENT_ARCHITECTURE.md)).

---

## 6. Rendering Strategy

| Route | Mode | First data | Notes |
|---|---|---|---|
| `/` | Static (prerendered) | — | Marketing, example snippets list |
| `/demo` | Static shell + client editor | `GET /config` at build/revalidate 5 min | Guest analysis via BFF |
| `/login` | Dynamic | — | Redirects if already signed in |
| `/dashboard` | Dynamic RSC shell + client views | `GET /dashboard/summary` server-side, handed to TanStack Query via `HydrationBoundary` | `no-store` |
| `/analyze` | Client-heavy | `GET /preferences` (RSC) | Monaco lazy-loaded |
| `/scans/[scanId]` | Dynamic RSC + client tabs | `GET /scans/{id}?include=models,files` | Shows job progress if status is `queued`/`running` |
| `/history`, `/insights` | Dynamic RSC + client charts | Trends / weaknesses | |
| `/repos/**`, `/search`, `/settings` | Dynamic RSC + client | Per page | |
| `/admin/**` | Dynamic RSC, server role check | Admin APIs | |

Rules:
- User-specific data is **never cached on the server** (`cache: "no-store"`; no `"use cache"` on user data).
- Server Components fetch **once** and pass data into TanStack Query via dehydration, so client components never refetch on mount (`staleTime` > 0, [STATE_MANAGEMENT §3](STATE_MANAGEMENT.md)).
- Each route segment has `loading.tsx` (skeletons matching final layout) and `error.tsx`.
- Mutations go through TanStack Query → BFF. **Server Actions are not used for domain mutations**, so there is one mutation path to test and secure.

---

## 7. Configuration and Feature Flags

| Variable | Where | Purpose |
|---|---|---|
| `GATEWAY_URL` | server | Gateway base for RSC and BFF |
| `NEXT_PUBLIC_GATEWAY_PUBLIC_URL` | browser | Gateway base for SSE, uploads and AI streams |
| `BETTER_AUTH_SECRET`, `BETTER_AUTH_URL` | server | Auth |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | server | OAuth |
| `MONGODB_URI`, `REDIS_URL` | server | Identity storage, session cache |
| `AUTH_TEST_MODE` | server (local/CI only) | Test Google stub; startup fails if set in production |

Validated at startup by a Zod schema in `lib/config.ts`; the app refuses to start on invalid config.

Feature flags come from `GET /api/v1/config` (public: the [SYSTEM_DESIGN §10](../architecture/SYSTEM_DESIGN.md) flags `uploads`, `repoScan`, `prBot`, `mlExplain`, `semanticSearch`, `llmFix`, `guestMode`, `maintenance`, `statusBanner`, plus limits and supported languages; no `assist` flag while [D-010](../delivery/DECISIONS.md) keeps the AI layer off). The root layout fetches them server-side (revalidate 60 s) and provides them through `FlagsProvider`. **Flags hide UI; the Gateway enforces them** (a hidden feature is also rejected server-side).

---

## 8. Cross-Cutting Concerns

| Concern | Approach | Detail |
|---|---|---|
| Errors | Segment `error.tsx`, `global-error.tsx`; typed `ApiError` from the Gateway envelope; user messages from the catalogue | [FRONTEND_API_INTEGRATION §6](FRONTEND_API_INTEGRATION.md) |
| Error reporting | Client errors beaconed to `POST /client-errors` (rate-limited, no code or PII) | NFR-OBS-01 |
| Telemetry | Web Vitals (LCP, INP, CLS) + product events (`scan_completed`, `issue_viewed`, …) via the BFF | [SUCCESS_METRICS §8](../requirements/SUCCESS_METRICS.md) |
| Tracing | BFF creates/propagates `traceparent`; request ID shown in error toasts ("Reference: req_…") | ADR-0023 |
| Accessibility | Radix primitives, skip link, landmarks, live regions, focus management | [DESIGN_SYSTEM §7](../architecture/DESIGN_SYSTEM.md) |
| Theming | `next-themes` with `class` strategy; tokens for light/dark | FR-PREF-03 |
| Security | CSP with nonces, `frame-ancestors 'none'`, no JWT in JS, no `dangerouslySetInnerHTML` except sanitized Markdown in AI output | [SECURITY](../architecture/SECURITY.md), §9 |
| Privacy | User code never in analytics, logs or `localStorage`; only in memory and the editor | ADR-0014 |
| i18n | English only; strings centralised in `lib/copy.ts` per feature to allow later translation | — |

---

## 9. Security Rules for Frontend Code

| ID | Rule |
|---|---|
| FS-1 | The Gateway JWT exists only on the server (BFF, RSC). Never in client bundles, `localStorage` or URLs |
| FS-2 | Stream and upload tokens are single-use, held in memory only, never logged |
| FS-3 | Render user code only through Monaco or text nodes. AI Markdown is rendered with a sanitizing renderer (no raw HTML, links `rel="noopener noreferrer nofollow"`) |
| FS-4 | CSP: `default-src 'self'`; `script-src 'self' 'nonce-…'`; `connect-src 'self' ${GATEWAY_PUBLIC_URL}`; `worker-src 'self' blob:` (Monaco workers); `img-src 'self' data: https://lh3.googleusercontent.com` (avatars) |
| FS-5 | The BFF is an allow-list, not an open proxy (method + path pattern + required role) |
| FS-6 | Admin UI is protected server-side; hiding links is cosmetic only |
| FS-7 | `next` redirect parameters accept only same-origin relative paths |

---

## 10. Performance Budgets

| Budget | Target | Check |
|---|---|---|
| Landing JS (gzip) | ≤ 100 KB | Bundle analyzer in CI |
| App shell JS excl. Monaco (gzip) | ≤ 250 KB | Bundle analyzer |
| Monaco | Loaded only on editor routes, after first paint; workers from same origin | Network panel |
| LCP / INP / CLS | ≤ 2.5 s / ≤ 200 ms / ≤ 0.1 | Lighthouse CI, Web Vitals (NFR-PERF-04, -05) |
| Issue list | ≥ 50 fps with 1,000 issues | NFR-PERF-09 |
| Lighthouse | Performance ≥ 85, Accessibility ≥ 90 | SM-17 |

Techniques: Server Components for static chrome; `next/dynamic` for Monaco, charts below the fold and admin views; `next/font` with `display: swap`; virtualized lists; memoized chart data; avoid client-side waterfalls by prefetching in RSC.

---

## 11. Build, Test and Deploy

| Item | Detail |
|---|---|
| Build | `pnpm --filter web build` (Turborepo cache); generated API types must be up to date (CI check) |
| Tests | Unit/component (Vitest + Testing Library + MSW), E2E (Playwright), a11y (axe), Lighthouse CI ([TESTING_STRATEGY §4.1](../delivery/TESTING_STRATEGY.md)) |
| Deploy | Vercel (or the host chosen in OQ-09); preview deployments per PR with a staging Gateway |
| Ownership | DA-FE owns `apps/web` except `lib/auth.ts` and `app/api/auth/**` (DA-BE) |
