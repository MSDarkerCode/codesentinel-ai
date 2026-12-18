# ADR-0006: Better Auth for Google sign-in; short-lived JWTs for the Gateway

| Field | Value |
|---|---|
| Status | **Accepted with amendments** (2026-12-18, owner; see [D-014](../../delivery/DECISIONS.md)) |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | FR-AUTH-01–07, OQ-04, C-TEC-01 |

## Context

Phase 1 planned Auth.js (NextAuth v5). As of 2026-12-16, NextAuth v5 is still published only as a beta on npm, and the Auth.js project has announced that it is now maintained by the Better Auth team, with Better Auth recommended for new projects while Auth.js receives security fixes. The Gateway (a separate Express service) needs a way to trust the signed-in user without sharing session storage logic.

## Decision

Use **Better Auth** (pinned 1.7.x) in the Web service with: the **Google** social provider (Authorization Code + PKCE, scopes `openid email profile`); the **MongoDB adapter** for users/sessions/accounts; **Redis secondary storage** for session lookups and auth rate limits; the **admin plugin** (roles, bans); and the **JWT plugin** to issue **5-minute JWTs** (`aud=codesentinel-gateway`) published via a **JWKS** endpoint. The Gateway verifies those JWTs with `jose` against the JWKS and checks a Redis denylist for disabled users. The JWTs are minted and used **server-side only**. Phase 1's `POST /auth/sync` is dropped: Better Auth creates/updates users itself and the Gateway creates preferences lazily. The spike (T-AUTH-001, T-AUTH-002) confirmed the plugin options on the pinned version; the as-built details are under Amendments.

## Amendments (accepted 2026-12-18)

As built and verified on Better Auth **1.7.30** (exact pin):

- Sessions live in MongoDB and Redis (`session.storeSessionInDatabase: true`); sign-out removes both.
- Google tokens are not kept: they are nulled in the `account` create and update hooks, with `encryptOAuthTokens: true` as a backstop (Better Auth has no option to skip storing them).
- Gateway JWT: EdDSA (Ed25519), 5 minutes, claims `iss`, `aud`, `sub`, `role`, `jti`, `iat`, `exp` (`jti` is set in `definePayload`). It is minted server-side only: `/api/auth/token` is disabled (`disabledPaths`) and `disableSettingJwtHeader: true`. Keys rotate every 90 days with a 1-hour grace period.
- The Gateway verifies against `/api/auth/jwks`, fails closed, and keeps a Redis denylist for disabled users.
- Origin and CSRF checks are pinned on, because Better Auth turns them off when `NODE_ENV=test`.
- The OAuth state is a cookie (`cs.state`), not a `verification` row.

## Alternatives Considered

- Auth.js / NextAuth v5 beta: familiar, but beta-only and steered toward Better Auth.
- NextAuth v4: stable but legacy for the App Router era.
- Hand-rolled OIDC: more security risk for a solo developer.
- Hosted auth (Clerk, Auth0): vendor lock-in and cost; less to learn and explain.
- Sharing session cookies with the Gateway: couples services and requires cross-domain cookies.

## Consequences

- (+) Actively maintained library; first-class Next.js and MongoDB support.
- (+) Stateless verification at the Gateway via JWKS; key rotation without redeploying the Gateway.
- (+) Instant revocation for disabled users via denylist; 5-minute token window otherwise.
- (−) Plugin APIs may change; mitigated by exact pinning and a single auth wrapper module (ARCHITECTURE AR-6).
- (−) Web and Gateway share the MongoDB cluster (separate users and collection ownership).

## Related

[AUTHENTICATION](../AUTHENTICATION.md), [DATABASE_SCHEMA §5](../DATABASE_SCHEMA.md), [TECH_STACK §9](../TECH_STACK.md)
