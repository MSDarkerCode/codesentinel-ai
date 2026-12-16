# Authentication and Access-Control Tests

| Field | Value |
|---|---|
| Document ID | TST-05 |
| Version | 1.0 (Draft) |
| Owner | DA-BE · DA-SEC (review) · DA-QA (E2E) |
| Date | 2026-12-16 |
| Related | [AUTHENTICATION_FLOW](../backend/AUTHENTICATION_FLOW.md) · [AUTHORIZATION_RULES](../backend/AUTHORIZATION_RULES.md) · [ROUTING_SPECIFICATION §4](../frontend/ROUTING_SPECIFICATION.md) · [SECURITY_TEST_PLAN](SECURITY_TEST_PLAN.md) · FR-AUTH-01 – 07 · NFR-SEC-02, NFR-SEC-04 |

---

## 1. OAuth Sign-In (Web, Playwright with test IdP)

| ID | Case | Expected |
|---|---|---|
| AUTH-01 | Successful sign-in | User created; cookie `HttpOnly`, `Secure`, `SameSite=Lax`; redirect to `next` |
| AUTH-02 | Tampered `state` | `/login?error=state_mismatch`; no session |
| AUTH-03 | PKCE verifier mismatch | Sign-in fails; no session |
| AUTH-04 | ID token with wrong `aud` / bad signature / expired / wrong `nonce` | Rejected |
| AUTH-05 | `email_verified = false` | `/login?error=unverified_email` |
| AUTH-06 | Banned (disabled) user | `/login?error=account_disabled` |
| AUTH-07 | Open redirect via `next` (`https://evil`, `//evil`, `/\evil`, encoded) | Ignored → `/dashboard` |
| AUTH-08 | Sign-out | Session deleted (Mongo + Redis), cookie cleared, client caches cleared |
| AUTH-09 | Idle 7 days (clock) | Redirect to sign-in |
| AUTH-10 | Second sign-in same Google account | Same user, new session |

## 2. Gateway Token Verification (integration)

| ID | Case | Expected |
|---|---|---|
| AUTH-11 | Valid JWT | `ctx.user` set |
| AUTH-12 | Missing bearer | 401 `UNAUTHENTICATED` |
| AUTH-13 | Wrong `iss` / `aud` | 401 |
| AUTH-14 | `alg: none`, HS256 token signed with a public key, unknown `kid` | 401; one JWKS refetch max per cooldown |
| AUTH-15 | Expired (beyond 30 s tolerance) | 401 `TOKEN_EXPIRED` |
| AUTH-16 | Role claim `admin` but signed by attacker key | 401 |
| AUTH-17 | Denylisted user | 403 `ACCOUNT_DISABLED` on next request |
| AUTH-18 | JWKS endpoint down, no cached key | 401 (fail closed) + `JwksFetchFailing` |

## 3. Scoped Tokens

| ID | Case | Expected |
|---|---|---|
| AUTH-19 | Stream token reuse | 401 `TOKEN_REUSED` |
| AUTH-20 | Stream token for job A used on job B | 403 |
| AUTH-21 | Upload token expired / reused | 401 |
| AUTH-22 | Token signed with previous key during rotation | Accepted until removal |
| AUTH-23 | `?st=` redacted in logs | Log capture shows `[REDACTED]` |

## 4. Service and Webhook Auth

| ID | Case | Expected |
|---|---|---|
| AUTH-24 | ML call without/with wrong service JWT | 401 |
| AUTH-25 | Webhook bad signature / missing header | 401; nothing enqueued |
| AUTH-26 | Internal Web route: bad HMAC, stale timestamp (> 300 s) | 401 |
| AUTH-27 | GitHub install `state` reused or > 10 min | 400 `VALIDATION_ERROR` |

## 5. Authorization Matrix

Generated from the route registry ([AUTHORIZATION_RULES §8](../backend/AUTHORIZATION_RULES.md)):

| ID | Case | Expected |
|---|---|---|
| AUTH-30 | Every owned route as another user | 404 |
| AUTH-31 | Every admin route as user | 403 |
| AUTH-32 | Every user route as guest | 401 (BFF: 403 before forwarding) |
| AUTH-33 | Admin reading another user's scan via user routes | 404 (admins have no cross-user content access) |
| AUTH-34 | Admin disabling self / last admin | 409/403 per AS-3 |
| AUTH-35 | Similar-code search never returns another user's units | Seeded data check (vector filter) |
| AUTH-36 | Flagged routes with flag off | 404 |
| AUTH-37 | Web `/admin/**` as user | 403 page |

## 6. Commands

| Scope | Command |
|---|---|
| Gateway auth + matrix | `pnpm --filter gateway test:int -- auth authz-matrix` |
| Web OAuth flows | `pnpm e2e -- e2e/auth` |
| ML service auth | `cd apps/ml && uv run pytest tests/api -k auth` |
