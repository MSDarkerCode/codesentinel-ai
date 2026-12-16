# ADR-0006: Better Auth for Google sign-in; short-lived JWTs for the Gateway

| Field | Value |
|---|---|
| Status | **Proposed** |
| Date | 2026-12-16 |
| Deciders | Manav Sharma |
| Drivers | FR-AUTH-01–07, OQ-04, C-TEC-01 |

## Context

Phase 1 planned Auth.js (NextAuth v5). As of 2026-12-16, NextAuth v5 is still published only as a beta on npm, and the Auth.js project has announced that it is now maintained by the Better Auth team, with Better Auth recommended for new projects while Auth.js receives security fixes. The Gateway (a separate Express service) needs a way to trust the signed-in user without sharing session storage logic.

## Decision

Use **Better Auth** (pinned 1.7.x) in the Web service with: the **Google** social provider (Authorization Code + PKCE, scopes `openid email profile`); the **MongoDB adapter** for users/sessions/accounts; **Redis secondary storage** for session lookups and auth rate limits; the **admin plugin** (roles, bans); and the **JWT plugin** to issue **5-minute JWTs** (`aud=codesentinel-gateway`) published via a **JWKS** endpoint. The Gateway verifies those JWTs with `jose` against the JWKS and checks a Redis denylist for disabled users. The JWTs are minted and used **server-side only**. Phase 1's `POST /auth/sync` is dropped: Better Auth creates/updates users itself and the Gateway creates preferences lazily. Status stays *Proposed* until the P1 spike confirms plugin option names on the pinned version.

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
