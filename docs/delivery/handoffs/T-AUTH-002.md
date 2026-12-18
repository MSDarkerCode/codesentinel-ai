## Handoff: T-AUTH-002 JWT plugin + JWKS; Gateway jose verification middleware; Redis denylist
- **From:** DA-BE (session 2026-12-18) → **To:** HU-OWNER (PR review, T-HUM-006), then DA-BE (T-AUTH-003, T-GW-002, T-GW-003), DA-FE (T-WEB-004)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-AUTH-002-jwt-plugin-jwks-gateway-jose-verificatio

### What was done
- Web (`apps/web`):
  - `lib/auth.ts`: Better Auth `jwt()` plugin: EdDSA/Ed25519 keys, `iss` = origin of `PUBLIC_WEB_URL`, `aud` = `JWT_AUDIENCE_GATEWAY`, `exp` 5 min, payload `{ role, jti }`, key rotation 90 d with a 1 h grace period, `disableSettingJwtHeader: true`, `disabledPaths: ["/token"]`. JWKS at `/api/auth/jwks`.
  - `lib/auth-gateway-token.ts`: `mintGatewayToken(headers)` via `auth.api.getToken` (null when signed out).
  - `lib/auth-env.ts`: `JWT_AUDIENCE_GATEWAY` (default `codesentinel-gateway`) → `config.jwtAudience`.
- Gateway (`apps/gateway`):
  - `src/modules/auth/jwt.ts`: `createUserJwtVerifier(config, { onJwksFailure, jwksCooldownMs })`; imports only `jose`. EdDSA pinned; requires `iss`, `aud`, `iat`, `exp`, `sub`, `jti`; 30 s tolerance; `maxTokenAge` 300 s; `exp − iat` must be 1..300 s. Result: `{ ok, user }` or `{ ok: false, reason: expired | invalid | jwks_unavailable }`; JWKS cache 10 min, cooldown 30 s, timeout 5 s; `warm()`.
  - `src/modules/auth/denylist.ts`: `isDenied`, `deny`, `undeny` on `cs:auth:deny`.
  - `src/http/middleware/auth.ts`: `requireUser({ verifier, denylist })`, `bearerToken`; sets `req.user` (`src/types/express.d.ts`).
  - `src/config/env.ts`: `JWKS_URL` (https in staging and prod), `JWT_AUDIENCE_GATEWAY`; `config.auth = { issuer, audience, jwksUrl }`. `src/main.ts` builds the verifier and warms it without blocking boot; `jwks_fetch_failed` is logged at most once per 30 s.
- Tests: Gateway `test/unit/{jwt,auth-middleware,env}.test.ts`, `test/integration/auth.test.ts`, helper `test/helpers/idp.ts` (EdDSA test IdP with a JWKS endpoint); Web `test/integration/gateway-jwt.test.ts`, `test/auth-{env,config}.test.ts`.
- Docs: `.env.example` (both apps), ENVIRONMENT_CONFIGURATION, DEPENDENCIES (jose row), CHANGELOG.

### Evidence
- `tools/dev/verify.sh e2e` (includes `full`) passed: `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract secrets`; skipped `ml:golden` (no `tests/golden`) and `e2e` (no compose test file or `e2e:smoke` script yet). Gateway: 259 unit tests (+ integration on real Redis); Web: 133 unit and 53 integration tests (real MongoDB and Redis).
- Acceptance "Tampered/expired/wrong-aud tokens rejected (tests)": `gateway/test/unit/jwt.test.ts` and `auth-middleware.test.ts`:
  - AUTH-13: wrong `aud`, wrong `iss`, issuer with a trailing slash, missing `iss`/`aud`/`sub`/`jti`/`iat`/`exp` → 401.
  - AUTH-14: flipped signature byte, payload swapped after signing, `alg: none` (with and without a signature part), HS256 signed with the public key, RS256 from a published key (EdDSA pin), garbage → 401. Unknown `kid`: one refetch after the cooldown, none within it.
  - AUTH-15: expired beyond 30 s → 401 `TOKEN_EXPIRED` (retryable); within 30 s accepted.
  - AUTH-16: admin claim signed by an attacker key → 401.
  - AUTH-17 (real Redis): denylisted user → 403 `ACCOUNT_DISABLED` on the next request; back after `undeny`; Redis outage → 503, no token trusted unchecked.
  - AUTH-18: JWKS down (503, refused) with nothing cached → 401 and `jwks_fetch_failed`; cached keys keep working while it is down.
  - Owner additions: `exp − iat` of 1 h and `iat` 400 s ago with a future `exp` are rejected while young or old; `iat` in the future is rejected; `JWKS_URL` https in staging and prod (config test).
  - Logs contain no token, signature or subject (marker test).
- Cross-service check (committed): `apps/web/test/integration/gateway-jwt.test.ts` imports the Gateway's own `loadConfig` and `createUserJwtVerifier`, serves the Web's real `/api/auth/jwks`, and verifies a token real Better Auth minted, for `PUBLIC_WEB_URL` with a plain origin, a trailing slash, and a path plus query. A different audience or a tampered payload is rejected.
- Mutation checks: dropping the audience, the lifetime check or `maxTokenAge`, or the `algorithms` pin (after adding the RS256 test) fails tests; on the Web, opening `/token`, re-enabling the JWT header, dropping `jti` or a raw issuer with a trailing slash fails tests. All restored.
- `check_ownership.py --task T-AUTH-002 --base main` flags (owner-approved): `docs/architecture/DEPENDENCIES.md`, `docs/operations/ENVIRONMENT_CONFIGURATION.md`, `pnpm-lock.yaml`, `apps/web/.env.example`, and the DA-FE test files `apps/web/test/auth-config.test.ts`, `apps/web/test/auth-env.test.ts`, `apps/web/test/integration/gateway-jwt.test.ts`. `apps/web/lib/auth*` is DA-BE with reviewers DA-SEC and DA-FE. Required reviewers: DA-FE, DA-SEC, HU-OWNER.

### Interfaces produced or changed
- Gateway JWT: `EdDSA`, header `kid`; claims `iss` (Web origin), `aud` (`codesentinel-gateway`), `sub` (Better Auth user ID), `role` (`user`|`admin`), `jti`, `iat`, `exp` = `iat + 300`.
- Web: `mintGatewayToken(headers, auth?) → string | null`; `GET /api/auth/jwks`; `/api/auth/token` is 404.
- Gateway: `requireUser(deps)` → `req.user = { id, role }`; `createUserJwtVerifier`; `createDenylist(redis, keys)`; `Config.auth`; env `JWKS_URL`, `JWT_AUDIENCE_GATEWAY`. Error codes: `UNAUTHENTICATED` 401, `TOKEN_EXPIRED` 401, `ACCOUNT_DISABLED` 403, `DEPENDENCY_UNAVAILABLE` 503.

### For T-HUM-006: verified on better-auth 1.7.30 (ADR-0006 spike)
- `jwt({ jwks: { keyPairConfig, keyPairConfigs, rotationInterval, gracePeriod, jwksPath, remoteUrl, disablePrivateKeyEncryption }, jwt: { issuer, audience, expirationTime, definePayload, getSubject, sign }, disableSettingJwtHeader, sessionCookieCache, schema, adapter })`. Defaults: key `EdDSA`/`Ed25519`, JWKS path `/jwks` (`/api/auth/jwks`), `expirationTime` 15 m (we set 5 m), grace period 30 d (we set 1 h), no rotation (we set 90 d).
- `auth.api.getToken({ headers })` mints server-side; HTTP `GET /token` is blocked with `disabledPaths: ["/token"]` (404) while `auth.api.getToken` keeps working.
- The plugin does not set `jti`: added in `definePayload`. `iat`, `exp`, `iss`, `aud`, `sub` are set by the plugin. The private key in `jwks` is stored encrypted (not a JWK). With `disableSettingJwtHeader: true` no response carries a JWT.
- Differences from AUTHENTICATION.md §3.1: `expirationTime: "5m"`; `definePayload` returns `role` from `user.role` (the admin field arrives with T-AUTH-003); `jwksPath` unchanged. Plugin endpoints for other providers (genericOAuth) use the core `/sign-in/social` (T-AUTH-001).

### Decisions made (and why)
- **Owner-approved:** `/api/auth/token` blocked over HTTP; `EdDSA` pinned as a constant (no `JWT_ALG`); `req.user` until T-GW-002's `Ctx`.
- **Owner-approved:** `iat`/`exp` required, `maxTokenAge` 5 min, plus an explicit `exp − iat ≤ 300` check (so a long-lived token is rejected while still young); `JWKS_URL` https when deployed; issuer derived from the origin of `PUBLIC_WEB_URL` on both sides.
- The verifier file imports only `jose` so the Web's tests can run the real Gateway code; its failures are returned as results and mapped to `AppError` in the middleware.
- Only a token whose `exp` has passed is `TOKEN_EXPIRED`; everything else, including an unreachable JWKS, is `UNAUTHENTICATED` (fail closed).
- The cooldown can be injected in tests (`jwksCooldownMs`); tests move `Date` with fake timers, no sleeps.

### Known issues / limitations
- `requireUser` is not attached to any route (no routers yet); `main.ts` only builds and warms the verifier. T-GW-002 builds `requireUser` in its route registry and copies `req.user` into `Ctx`.
- The denylist is only read and written by helpers: nothing fills it yet. Rebuild from `user_limits.disabled` at startup and on admin change is T-AUTH-003.
- `optionalUser` (guest), stream, upload and webhook authentication are not part of this task.
- No `dev:token` script (AUTHENTICATION_FLOW §8): it needs a local JWKS the Gateway trusts. Proposed below.
- The Web test imports Gateway source (`apps/gateway/src/config/env.ts` and `modules/auth/jwt.ts`) with `@ts-expect-error TS5097`; it is a test-only cross-service import, and both files must stay free of other imports for it to work.
- `role` is always `user` until the admin plugin adds the field.

### Next steps
1. HU-OWNER: review the PR (add `ownership-approved`), squash-merge; T-HUM-006 can confirm the spike from the section above and accept ADR-0006.
2. T-AUTH-003: admin plugin (`role`, `banned`; `definePayload` already reads `user.role`), `requireAdmin`, denylist rebuild at startup and on admin change, ban check in `session.create.before`.
3. T-GW-002: route registry with `requireUser`, `Ctx` from `req.user`.
4. T-WEB-004 (BFF): call `mintGatewayToken` once per request and retry once on `TOKEN_EXPIRED`.

### Watch out for
- The Web and the Gateway must derive the issuer from the same `PUBLIC_WEB_URL` origin and share `JWT_AUDIENCE_GATEWAY`; the cross-check test fails if they drift.
- Never add a Web route that returns the JWT to the browser; `/api/auth/token` stays disabled and `disableSettingJwtHeader` stays true.
- Never log tokens, signatures or `sub` in auth paths (marker test in `auth-middleware.test.ts`).
- Better Auth rotates keys; the Gateway keeps the old key for up to the JWKS cache (10 min), so the Web grace period (1 h) must stay above it.
- The denylist is the only key set without a TTL (REDIS_DESIGN TTL-1).

### Proposed new tasks or doc changes (out of scope here)
- `dev:token` script plus a local JWKS for Gateway-only development (AUTHENTICATION_FLOW §8) · DA-BE.
- AUTHENTICATION_FLOW §3.1 sketch uses `env.JWT_ALG`; EdDSA is a pinned constant now · DA-DOC.
- AUTHENTICATION §3.1 snippet sets `audience` and `definePayload` without `jti`; update it to the as-built config · DA-DOC.
