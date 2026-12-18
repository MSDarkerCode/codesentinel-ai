## Handoff: T-AUTH-004 Route protection (proxy.ts), login page, return-to, sign-out UI
- **From:** DA-FE (session 2026-12-18) → **To:** HU-OWNER (PR review), then DA-FE (T-WEB-002, T-WEB-003)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-AUTH-004-route-protection-proxy-ts-login-page-ret

### What was done
- `apps/web/proxy.ts`: L1 check (ROUTING_SPECIFICATION §4). A request for `/dashboard`, `/analyze`, `/scans`, `/history`, `/insights`, `/repos`, `/search`, `/settings` or `/admin` (each with a path boundary) without a Better Auth session cookie gets a 307 to `/login?next=<path+query>` with `Cache-Control: no-store`. The cookie is detected with `getSessionCookie` and the `cs` prefix (plain and `__Secure-`). Matcher skips `_next/`, `/api/*` and files.
- `apps/web/app/(auth)/login/page.tsx`: server page, `force-dynamic`, `noindex`. Signed-in users are redirected to `safeNext(next)`; shows the mapped `?error=` message in an alert; passes the sanitized `next` to the button.
- `apps/web/lib/login-errors.ts`: `state_mismatch`, `unverified_email`, `account_disabled`, `access_denied`; any other code gets a generic message and is never echoed.
- `apps/web/components/sign-in-button.tsx` (`POST /api/auth/sign-in/social` with `{provider: "google", callbackURL}`, follows only an http(s) URL, disabled while pending, error alert) and `sign-out-button.tsx` (`POST /api/auth/sign-out`, then a full page load to `/`, which drops in-memory caches and the draft; error alert).
- `apps/web/lib/auth-paths.ts`: `COOKIE_PREFIX` and `LOGIN_PATH` moved out of `lib/auth.ts` (re-exported there) so the proxy imports no Mongo or Redis code.
- Tests: unit `proxy.test.ts`, `login-errors.test.ts`, `login-page.test.tsx`, `auth-buttons.test.tsx`; integration `test/integration/route-protection.test.ts`.
- No contract, env or dependency change.

### Evidence
- `tools/dev/verify.sh full` and `e2e` passed: `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract secrets`; skipped `ml:golden` (no tests/golden) and `e2e` (no compose test file or `e2e:smoke` script yet). Web: 390 unit tests, 4 new integration tests. `pnpm build` succeeds (`/login` dynamic, Proxy listed).
- Acceptance "Protected pages redirect and return correctly": `proxy.test.ts` (13 protected paths → `/login?next=<path>`, query string kept, cookie variants pass, look-alikes such as `/dashboardx` and `/administrator` untouched, redirect built on the request origin); `login-page.test.tsx` (`next` reaches the sign-in call; AUTH-07/FS-7: `https://…`, `//evil`, `/\evil`, encoded and double-encoded, `javascript:`, CRLF → `/dashboard`; signed-in user redirected to a safe `next` or `/dashboard`); integration (real Better Auth, http and https): signed out → `/login?next=/history?page=2`, sign-in with `safeNext(next)` lands on `/history?page=2`, the real cookie (`cs.session_token`, `__Secure-cs.session_token`) passes the proxy, and after sign-out the proxy redirects again (AUTH-08).
- Manual: `next start`: `/history?page=2` → 307 `/login?next=%2Fhistory%3Fpage%3D2`; with a cookie the proxy lets it through.
- Mutation checks (16): protection off, any cookie accepted, default cookie prefix, `next` without query, `admin` unprotected, no path boundary, redirect not `no-store`, signed-in not redirected, `next` unsanitized, error code echoed, prototype keys treated as known, any URL followed, buttons not disabled while pending, callback ignoring `next`, sign-out failure ignored. All caught.
- `check_ownership.py --task T-AUTH-004 --base main`: flags `apps/web/lib/auth.ts` and `apps/web/lib/auth-paths.ts` (DA-BE paths, the constants move). Required reviewer: DA-SEC.

### Interfaces produced or changed
- `/login?next=<relative path>&error=<code>` (Web page); `proxy` and `config` exports of `proxy.ts`.
- `SignInButton({ next })`, `SignOutButton()` (client components); `loginErrorMessage(code)`.
- `COOKIE_PREFIX`, `LOGIN_PATH` now live in `lib/auth-paths.ts` and are still exported from `lib/auth.ts`.

### Decisions made (and why)
- Plain `fetch` to the Better Auth endpoints instead of its client library: no extra bundle, no new import path to guard (FS-1).
- Sign-out leaves with `window.location.assign("/")`: a full load clears TanStack Query, Zustand and the draft without those stores existing yet (STATE_MANAGEMENT §8).
- The proxy skips `/api/*`; the BFF answers 401 itself.
- `/` stays public and is not touched (landing stays shareable, ROUTING_SPECIFICATION §4.1).

### Known issues / limitations
- No L2 guard yet: `requireSession()` and `requireAdmin()` arrive with the `(app)` layout (T-WEB-002). Until then a forged or expired cookie passes the proxy; no protected page exists to be affected.
- The sign-out button is not placed anywhere yet (the shell, T-WEB-002, owns the placement).
- No Playwright journey: `e2e/` does not exist yet; the real Google round trip stays a manual check.
- Security headers and the CSP nonce that the routing sketch shows in the proxy are not part of this task.
- `access_denied` is mapped although no test provokes it with a real Google cancel.

### Next steps
1. Owner reviews and squash-merges the PR (DA-SEC reviews the proxy; DA-BE path flags noted above).
2. T-WEB-002: add `lib/auth-guards.ts` (`requireSession`, `requireAdmin`) to the `(app)` layout and place `SignOutButton` in the shell; add the Playwright "unauthenticated access to every protected route redirects" case once `e2e/` exists.
3. Extend `PROTECTED` in `proxy.ts` when a new protected top-level route is added.

### Watch out for
- The cookie name comes from `COOKIE_PREFIX`; change it in `lib/auth-paths.ts` only.
- `next` must always go through `safeNext`; never pass a raw query value to `redirect()`.
- Client components must not import `lib/auth*`; `bff-client-boundary.test.ts` enforces it.

### Proposed new tasks (out of scope here)
- None.
