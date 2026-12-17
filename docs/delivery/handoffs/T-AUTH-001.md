## Handoff: T-AUTH-001 Better Auth in Web: Google provider, MongoDB adapter, Redis secondary storage, session config
- **From:** DA-BE (session 2026-12-18) → **To:** HU-OWNER (PR review), then DA-BE (T-AUTH-002, T-AUTH-003), DA-FE (T-AUTH-004, T-WEB-004)
- **Status:** done (pending owner PR review; real Google sign-in to be confirmed by the owner)
- **Branch / PR:** task/T-AUTH-001-better-auth-in-web-google-provider-mongo

### What was done
- `apps/web/lib/auth.ts`: `createAuth(config, {mongo, redis})` and lazy `getAuth()`; Better Auth 1.7.30; Google (`openid email profile`, `prompt: select_account`); MongoDB adapter; Redis secondary storage; session 7 d idle, refreshed daily, `storeSessionInDatabase: true`; cookie prefix `cs`, HttpOnly, SameSite=Lax, Secure (and `__Secure-`) when `PUBLIC_WEB_URL` is https; `trustedOrigins` = own origin; errors to `/login`; account linking off; `encryptOAuthTokens: true` plus hooks that null Google tokens; hooks reject unverified email (`unverified_email`) and set `lastLoginAt`; additional user fields `plan`, `lastLoginAt`; Better Auth rate limit on secondary storage; origin and CSRF checks pinned on.
- `lib/auth-env.ts` (Zod config, `AuthConfigError` lists names only), `lib/auth-redis.ts` (storage with TTL on every key, prefix `ba:` or `ba:{env}:`), `lib/auth-mongo.ts`, `lib/auth-redirect.ts` (`isSafeRelativePath`, `safeNext`), `app/api/auth/[...all]/route.ts`.
- Tests: unit `test/auth-{env,config,redirect,redis}.test.ts`; integration `test/integration/auth.test.ts` with `helpers.ts`, an in-process OIDC stub `test/support/oidc-stub.ts` and `unsafe-targets.ts`; `vitest.int.config.ts`; `test:int` script in `apps/web/package.json`; `test/setup.ts` skips DOM cleanup in the node environment.
- Docs: `.env.example` (apps/web), ENVIRONMENT_CONFIGURATION (auth variables), DEPENDENCIES (jose, Web integration tests), CHANGELOG.

### Evidence
- `tools/dev/verify.sh e2e` (includes `full`) passed: `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract secrets`; skipped `ml:golden` (no `tests/golden`) and `e2e` (no compose test file or `e2e:smoke` script yet). Web: 173 unit tests, 44 integration tests (real `mongo:8.0.40` and `redis:8.6.10`); `pnpm --filter web build` succeeds.
- Acceptance "Sign-in/out works locally": integration tests drive the full OAuth flow (PKCE, state, nonce, session cookie) against the stub provider: AUTH-01 (user and account created, redirect to the requested path), AUTH-10 (same user, new session), AUTH-08 (sign-out deletes the session from MongoDB and Redis, clears the cookie, the old cookie no longer works), AUTH-02 (tampered state → `/login?error=state_mismatch`, no session), AUTH-05 (unverified email → `/login?error=unverified_email`, nothing created). Real Google: **not yet run**; the owner follows the steps in the session reply (browser console triggers `/api/auth/sign-in/social`).
- Acceptance "cookie flags correct": `cs.session_token` is HttpOnly, SameSite=Lax, Path=/, Max-Age 604800, not Secure on http; `__Secure-cs.session_token` with Secure on https (also `__Secure-cs.state`). Unit test pins the config.
- Owner rules: (1) test IdP registered only with `AUTH_TEST_MODE=1`; `loadAuthConfig` refuses it unless `APP_ENV` is `local` or `test` (unit tests for preview, staging, prod; `createAuth` throws for prod); without the flag the provider does not exist (integration: 404). (2) On 1.7.30 sessions are Redis-only with secondary storage unless `session.storeSessionInDatabase: true`; set, and tests show sign-out removes both. (3) No option exists to skip storing tokens; they are nulled in `databaseHooks.account.create/update.before` and `account.encryptOAuthTokens: true` covers anything else; a test finds no issued access, refresh or ID token anywhere in MongoDB or Redis. (4) Unsafe return-to forms (`//evil`, `https://evil`, `/\evil`, encoded and double-encoded, control characters) rejected by `lib/auth-redirect.ts` (unit) and by Better Auth against `trustedOrigins` (integration, 403).
- Mutation checks: removing `storeSessionInDatabase` failed 4 integration tests; removing the origin-check pin failed 2; passing tokens through failed the token test. All restored.
- `check_ownership.py --task T-AUTH-001 --base main` flags (all owner-approved in the session): `apps/web/package.json`, `apps/web/.env.example`, `pnpm-lock.yaml`, `docs/architecture/DEPENDENCIES.md` (DA-LEAD), `docs/operations/ENVIRONMENT_CONFIGURATION.md` (DA-DOC), and DA-FE paths `apps/web/test/**` (auth tests, helpers, stub, `setup.ts`) and `apps/web/vitest.int.config.ts`. Required reviewers: DA-FE, DA-SEC, HU-OWNER.

### Interfaces produced or changed
- `getAuth()` / `createAuth()` (`lib/auth.ts`), `auth.api.getSession({ headers })` for Server Components and handlers; `/api/auth/*` routes; `isSafeRelativePath`, `safeNext` for the `next` parameter (T-AUTH-004).
- Web env: `PUBLIC_WEB_URL`, `BETTER_AUTH_SECRET`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `MONGODB_URI`, `MONGODB_DB`, `REDIS_URL`, `REDIS_KEY_ENV`, `APP_ENV`, `AUTH_TEST_MODE`, `AUTH_TEST_IDP_URL`.
- Sign-in endpoint: `POST /api/auth/sign-in/social` with `{ provider: "google", callbackURL }`; sign-out `POST /api/auth/sign-out`. Error redirects: `/login?error=state_mismatch|unverified_email|…`.
- Mongo collections written by Web: `user`, `account`, `session` (plus `verification` and `jwks` later); user fields `plan`, `lastLoginAt`.

### Decisions made (and why)
- Test provider via the `genericOAuth` plugin and a local OIDC stub (owner-approved); in 1.7.30 plugin providers use the core `/sign-in/social` and `/callback/:id` routes. The real Google ID-token verification path is covered only by the manual check.
- `accountLinking.enabled: false` (only Google exists).
- Stripping tokens in hooks rather than relying on encryption alone; encryption is the fallback.
- Per-harness `REDIS_KEY_ENV` in tests isolates Better Auth's rate-limit counters.
- Web auth config lives in `lib/auth-env.ts`; ENVIRONMENT_CONFIGURATION §4 names `apps/web/env.ts`; a shared Web env module can absorb it when more Web variables arrive.
- Better Auth sets the OAuth state in the `cs.state` cookie here; the `verification` collection is not used for it (AUTHENTICATION_FLOW §2 says verification table).

### Known issues / limitations
- Real Google sign-in not yet verified by the owner. No login page (T-AUTH-004): sign-in is started from the browser console.
- Better Auth creates its own indexes on first use: `user.email` unique, `session.token` unique, `session.userId`, `account.userId`. DATABASE_SCHEMA §5 and DATABASE_INDEXING also expect a TTL on `session.expiresAt`, a TTL on `verification.expiresAt` and a unique `{providerId, accountId}` on `account`; they are missing, so expired session documents stay in MongoDB until sign-out or Better Auth cleanup.
- AUTH-03/04/06/07 (full) and AUTH-09 are Playwright or later-task cases; AUTH-06 needs T-AUTH-003. `lastLoginAt` is set on every session create.
- Rate-limit counters key on the client IP Better Auth sees; behind Vercel's proxy this depends on its forwarded-header handling and is not configured here.
- Compose `web` container still has no Mongo or Redis (auth runs on the host in dev, owner-approved).
- Peer warnings for ESLint and TypeScript from pnpm are pre-existing.

### Next steps
1. HU-OWNER: test real Google sign-in (steps in the session), add `ownership-approved`, review and squash-merge.
2. T-AUTH-002: JWT plugin and JWKS (`/api/auth/jwks`), Gateway verification; confirm the JWT plugin option names on 1.7.30 (T-HUM-006 accepts ADR-0006).
3. T-AUTH-003: admin plugin (`role`, `banned`); the `session.create.before` hook already blocks unverified users, add the banned check.
4. T-AUTH-004 (DA-FE): `proxy.ts`, `/login` page showing `?error=` codes, sign-out UI; use `safeNext` for `next`; replace the console snippet.

### Watch out for
- Better Auth turns origin and CSRF checks off when `NODE_ENV=test`; `disableOriginCheck` and `disableCSRFCheck` are pinned `false`: keep them.
- Importing `lib/auth.ts` is safe at build time; `getAuth()` reads the environment on the first request and throws `AuthConfigError` (names only) if it is wrong.
- Every `ba:*` key must keep a TTL; `redisSecondaryStorage` falls back to 7 days if none is given.
- Pin `better-auth` exactly; upgrades re-run the integration tests (DEPENDENCIES §8).
- Web imports are extensionless (Next bundler), unlike the Gateway.

### Proposed new tasks or doc changes (out of scope here)
- Web migration for the missing identity indexes (TTL on `session.expiresAt` and `verification.expiresAt`, unique `{providerId, accountId}`), `apps/web/migrations/**` · DA-BE.
- DOCKER_ARCHITECTURE §4 and the compose comment say Mongo and Redis are never reachable from Web; the Web now needs both (Vercel reaches Atlas and Redis directly). Reword; add them to the Compose `web` service when the container is used for auth e2e · DA-INFRA/DA-DOC.
- AUTHENTICATION_FLOW §2 says OAuth state is stored in the verification table; with Better Auth 1.7.30 it is a cookie · DA-DOC.
- ENVIRONMENT_CONFIGURATION §4 names `apps/web/env.ts` · DA-DOC.
