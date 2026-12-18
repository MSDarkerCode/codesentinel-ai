## Handoff: T-WEB-004 BFF proxy route with allow-list + typed Gateway client
- **From:** DA-FE (session 2026-12-18) → **To:** HU-OWNER (PR review), then DA-FE (T-WEB-005 and later screens)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-WEB-004-bff-proxy-route-with-allow-list-typed-ga

### What was done
- Allow-list `apps/web/lib/bff/allowlist.ts`: FRONTEND_API_INTEGRATION §3.1 table (method, pattern, access `guest | guestFlag | user | admin`) and `matchRoute`. Segments must match `[A-Za-z0-9_-]{1,64}`, so dots, `%`, `//`, `\`, NUL, trailing slashes and absolute URLs never match. Never-proxied paths are absent from the table.
- Proxy `apps/web/lib/bff/proxy.ts` (`createBffHandler(deps)`, everything injected), `errors.ts` (BFF-made envelopes), `server.ts` (production wiring, `sessionReader`), route `apps/web/app/api/bff/[...path]/route.ts` (GET, POST, PUT, PATCH, DELETE, `force-dynamic`).
- Client `apps/web/lib/gateway.ts` (browser-safe: `createGatewayClient`, `ApiError`, `bffTransport`, `gateway`, `newRequestId`, `newIdempotencyKey`; types from `contracts`) and `lib/gateway-server.ts` (`serverTransport(headers)`, `gatewayServer`; drops a caller-supplied `Authorization`).
- Config `apps/web/lib/gateway-env.ts` (`GATEWAY_URL`, origin only, https when deployed, default `http://localhost:8080` locally) and `apps/web/.env.example`.
- `apps/web/package.json`: `contracts` workspace dependency (types only), `pnpm-lock.yaml` +3 lines.
- Follow-ups logged in `tools/delivery/tasks_data.py`: T-INF-011 (turbo cache inputs); T-DOC-003 scope extended. Delivery docs regenerated (138 tasks).

### Evidence
- `tools/dev/verify.sh full` and `e2e` passed: `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract secrets`; skipped `ml:golden` (no tests/golden) and `e2e` (no compose test file or `e2e:smoke` script yet). Web: 307 unit, 10 new integration tests.
- Acceptance "JWT never reaches the browser (test)": unit `bff-proxy.test.ts` (hostile upstream sets `Authorization`, `Set-Cookie`, `set-auth-jwt`; none reach the response, the token appears only in the upstream request) and integration `bff.test.ts` (real 5-minute EdDSA JWT verified against the Web's JWKS; headers, body and cookie jar contain no token; a reflecting Gateway leaks nothing). `bff-client-boundary.test.ts` (FS-1): no `"use client"` file can reach auth, the proxy, the server transport or a server package.
- Owner decision 1 (401 for a known user route without a session, 403 for unknown or never-proxied paths and non-admin on `/admin/**`, no upstream call): tests in `bff-proxy.test.ts` "AUTH-32" and integration "AUTH-32 ... real sessions".
- SEC-16: foreign, `null`, look-alike, other-port and missing `Origin` on unsafe methods are refused before the session is read.
- Upstream URL guard: tricks (`//evil`, `@evil`, encoded, absolute, backslash) never change host; every fetched URL is on the Gateway origin under `/api/v1/` (unit, 13 paths, plus `buildUpstreamUrl` cases).
- TOKEN_EXPIRED retry: second request carries the new token and an identical body; never a third attempt (unit and integration with real minting).
- Logs: marker test (query, cookie, body, token, idempotency key, IDs) finds none; entries have exactly method, route pattern, status, duration, request ID.
- Error envelopes validate against `ErrorEnvelope` via `contracts/harness`.
- Mutation checks (22): allow-list segments, header filters, forced `no-store`, Origin check, missing-Origin rule, body cap (stream and Content-Length), retry token and attempt count, cookie and Authorization forwarding, guest and admin checks, `guest` flag, redirects, 3xx handling, prefix guard, logging of the query, analyze timeout, JSON-only bodies, X-Forwarded-For. 21 caught; one survivor (a redundant trailing-slash check) removed. All restored.
- `check_ownership.py --task T-WEB-004 --base main`: flags `pnpm-lock.yaml`, `docs/delivery/TASK_BREAKDOWN.md`, `docs/delivery/TASK_DEPENDENCIES.md` (all owner-approved: the contracts dependency, and generated docs from logging the follow-ups). Required reviewers DA-BE, DA-SEC, HU-OWNER.

### Interfaces produced or changed
- `/api/bff/*` (Web, same origin): see allow-list; errors use the contract envelope; responses are `no-store`.
- Env: `GATEWAY_URL` (Web, server only).
- Client: `gateway.get("/me")` etc.; `ApiError { status, code, retryable, requestId, details }`. Only paths with a 200 JSON response in `gateway.yaml` type-check (`/me`, `/config` today).
- No contract change.

### Decisions made (and why)
- **Owner-approved:** (1) option (b) for session-less user routes (401), (2) types imported from `contracts`, no second codegen, (3) a missing `Origin` on an unsafe method is rejected; the owner also required the upstream-origin check, the single re-mint retry and the log marker test.
- Unsafe methods require a JSON content type when a body is present (400 `VALIDATION_ERROR` otherwise); query strings over 2048 characters are refused.
- The client IP for guest limits is the left-most valid IP of `X-Forwarded-For`; anything else is dropped.
- 3xx from the Gateway, an unreachable Gateway and any unexpected failure all map to 503 `DEPENDENCY_UNAVAILABLE`; a timeout to 504 `UPSTREAM_TIMEOUT`.
- Session role comes from the cached Better Auth session; the Gateway still reads the role from each JWT and stays authoritative.

### Known issues / limitations
- A failure in the session store or token signing returns 503 without a logged reason (the log shape is fixed on purpose); T-OBS-001 should add redacted error logging.
- Allow-list entries beyond `/me` and `/config` are tested only against the table and a fake Gateway; those routes arrive with later tasks.
- No TanStack Query hooks yet (T-WEB-005 and later); the bundle-grep CI step (§8) is not done, the static import guard covers FS-1 for now.
- The session is read twice per request (`getSession` and `getToken`); both are Redis-cached.

### Next steps
1. Owner reviews and squash-merges the PR; DA-BE and DA-SEC review `app/api/bff/**`.
2. Add each new Gateway route to `ENTRIES` in `lib/bff/allowlist.ts` in the same PR that adds it to `gateway.yaml` (also its test row).
3. T-DOC-003: AUTH-32 and AUTHORIZATION_RULES §3 say 401 for a known user route without a session (403 for unknown paths and roles); FRONTEND_API_INTEGRATION §2 says types come from `packages/contracts`, not `lib/gateway/types.gen.ts`.
4. T-INF-011: turbo inputs so `web#typecheck` and `web#test:int` depend on the Gateway files the Web tests import.

### Watch out for
- A role granted in MongoDB reaches the BFF at the next sign-in (cached session); the Gateway sees it within the JWT lifetime.
- The URL parser normalizes `/api/bff/me/../admin/x` to `/api/bff/admin/x` before the BFF sees it; that is correct and subject to the normal admin check. Encoded traversal is refused.
- Do not import `lib/auth*`, `lib/gateway-server`, `lib/gateway-env` or `lib/bff/*` from a `"use client"` file; `bff-client-boundary.test.ts` fails the build if you do.
- Run the clean-clone check: the Web imports `contracts` types and Gateway files in tests.

### Proposed new tasks (out of scope here)
- None beyond T-INF-011 and the T-DOC-003 scope, both already logged.
