# Authentication Flow: Google OAuth 2.0, Sessions and Gateway Tokens

| Field | Value |
|---|---|
| Document ID | BE-04 |
| Version | 1.0 (Draft) |
| Owner | DA-BE (Web auth config + Gateway verification) |
| Date | 2026-12-16 |
| Related | [AUTHENTICATION](../architecture/AUTHENTICATION.md) (design and key management) · [AUTHORIZATION_RULES](AUTHORIZATION_RULES.md) · [ROUTING_SPECIFICATION §4](../frontend/ROUTING_SPECIFICATION.md) · [ADR-0006](../architecture/ADR/0006-better-auth-and-gateway-jwt.md) |

[AUTHENTICATION](../architecture/AUTHENTICATION.md) explains the design and why. This document is the **step-by-step flow and the exact checks** each component performs, plus the failure outcomes and commands.

---

## 1. Principals and Credentials

| Principal | Credential | Issued by | Lifetime | Verified by |
|---|---|---|---|---|
| Browser user | Session cookie (Better Auth, prefix `cs`, `__Secure-` in production; HttpOnly, Secure, SameSite=Lax) | Better Auth (Web) | 7 d idle, refreshed daily | Web |
| Web server acting for a user | Gateway JWT (EdDSA, `aud=codesentinel-gateway`) | Better Auth JWT plugin | 5 min | Gateway (JWKS) |
| Guest | None; identified by hashed IP | — | — | Gateway (rate tier) |
| Browser for one job stream | Stream token (HS256, `scope=job:events`) | Gateway | 60 s, single use | Gateway |
| Browser for one upload | Upload token (HS256, `scope=upload`) | Gateway | 5 min, single use | Gateway |
| Browser for one AI stream (proposed) | Stream token (`scope=assist:{kind}`) | Gateway | 60 s, single use | Gateway |
| Gateway / Worker → ML | Service JWT (HS256, `aud=codesentinel-ml`) | Gateway | 60 s | ML |
| Worker → Web internal | HMAC-SHA256 signature over method, path, timestamp, body | Gateway | 5 min clock window | Web |
| GitHub → Gateway | `X-Hub-Signature-256` | GitHub | per delivery | Gateway |
| Gateway → GitHub | App JWT → installation token | Gateway / GitHub | 10 min / ~1 h | GitHub |

---

## 2. Sign-In with Google (Web, Better Auth)

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant W as Web (Better Auth)
    participant G as Google
    participant M as MongoDB
    participant R as Redis
    B->>W: GET /login?next=/history → click "Sign in with Google"
    W->>W: create state + PKCE verifier + nonce (verification table)
    W-->>B: 302 accounts.google.com (code_challenge, state, nonce, scope=openid email profile)
    B->>G: consent / account select
    G-->>B: 302 /api/auth/callback/google?code&state
    B->>W: callback
    W->>W: verify state; exchange code + verifier
    W->>G: token request
    G-->>W: id_token + access_token
    W->>W: verify id_token (sig, iss, aud, exp, nonce); require email_verified
    W->>M: upsert user (google sub) + account; check banned
    W->>M: create session
    W->>R: cache session (ba:*)
    W-->>B: Set-Cookie session; 302 next (relative only)
```

| Step | Check | Failure → result |
|---|---|---|
| 8 | `state` matches stored value | Redirect `/login?error=state_mismatch` |
| 11 | ID token valid; `nonce` matches; `email_verified = true` | `/login?error=unverified_email` |
| 12 | User not `banned` (disabled) | `/login?error=account_disabled` |
| 15 | `next` is a relative path (`/…`, not `//…`) | Ignored → `/dashboard` |

Sign-out: `POST /api/auth/sign-out` deletes the session (Mongo + Redis), clears the cookie; the Web then clears client caches ([STATE_MANAGEMENT §8](../frontend/STATE_MANAGEMENT.md)).

---

## 3. Calling the Gateway as a User

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant W as Web (RSC or BFF)
    participant GW as Gateway
    participant J as Web JWKS
    B->>W: request with session cookie
    W->>W: auth.api.getSession() (Redis → Mongo)
    W->>W: mint JWT (sub, role, aud, iss, exp 5 min, jti) – once per request
    W->>GW: Authorization: Bearer <jwt>, X-Request-Id, traceparent
    GW->>J: (only on unknown kid / cache expiry) fetch JWKS
    GW->>GW: jwtVerify(iss, aud, exp, alg) → denylist check → ctx.user
    GW-->>W: response
    W-->>B: response
```

### 3.1 Gateway `authenticate` variants

```ts
// http/middleware/auth.ts (sketch)
export const authenticate = (kind: AuthKind) => async (req, _res, next) => {
  switch (kind) {
    case "user": case "admin":
      req.ctx.user = await verifyUserJwt(bearer(req) ?? fail("UNAUTHENTICATED")); break;
    case "optionalUser": {
      const t = bearer(req);
      if (t) req.ctx.user = await verifyUserJwt(t);
      else if (req.query.guest === "true") req.ctx.guest = { ipHash: hashIp(req.ip) };
      else fail("UNAUTHENTICATED");
      break;
    }
    case "streamToken": req.ctx.user = await consumeScopedToken(req.query.st ?? bearerScheme(req, "Stream"), scopeFor(req)); break;
    case "uploadToken": req.ctx.user = await consumeScopedToken(bearerScheme(req, "Upload"), { scope: "upload" }); break;
    case "webhook": await verifyGithubSignature(req.rawBody, req.get("x-hub-signature-256")); break;
    case "none": break;
  }
  next();
};

async function verifyUserJwt(token: string) {
  const { payload } = await jwtVerify(token, JWKS, {
    issuer: env.PUBLIC_WEB_URL, audience: env.JWT_AUDIENCE_GATEWAY,
    algorithms: [env.JWT_ALG],  /* "EdDSA" per AUTHENTICATION §4.1; pinned, never "none"/HS* */  clockTolerance: 30,
  });
  return { id: String(payload.sub), role: payload.role === "admin" ? "admin" : "user" } as const;
}
```

### 3.2 Checks and outcomes

| Check | Order | Failure code | HTTP |
|---|---|---|---|
| `Authorization: Bearer` present (user routes) | 1 | `UNAUTHENTICATED` | 401 |
| Signature valid with a JWKS key; algorithm pinned | 2 | `UNAUTHENTICATED` | 401 |
| `iss` = Web origin, `aud` = `codesentinel-gateway` | 3 | `UNAUTHENTICATED` | 401 |
| `exp` not passed (30 s tolerance) | 4 | `TOKEN_EXPIRED` (BFF re-mints and retries once) | 401 |
| `sub` not in `cs:auth:deny` | 5 (`denylist` middleware) | `ACCOUNT_DISABLED` | 403 |
| Role sufficient | 6 (`authorize`) | `FORBIDDEN` | 403 |

JWKS client: `createRemoteJWKSet(JWKS_URL, { cacheMaxAge: 10 min, cooldownDuration: 30 s })`; warmed at startup. If the Web's JWKS is unreachable and no cached key matches ⇒ `UNAUTHENTICATED` (fail closed), plus alert `JwksFetchFailing`.

---

## 4. Scoped Single-Use Tokens (stream, upload, AI stream)

### 4.1 Issue

```ts
// modules/jobs/tokens.ts (sketch)
export async function issueScopedToken(ctx: Ctx, scope: Scope, bind: Record<string, string>, ttlSec: number) {
  const jti = ids.random();
  const token = await new SignJWT({ scope, ...bind })
    .setProtectedHeader({ alg: "HS256", kid: keys.current.kid })
    .setSubject(ctx.user!.id).setJti(jti).setIssuedAt().setExpirationTime(`${ttlSec}s`)
    .setAudience("codesentinel-gateway-scoped").sign(keys.current.secret);
  return { token, expiresAt: new Date(ctx.now.getTime() + ttlSec * 1000).toISOString() };
}
```

Issue only after an ownership check (job/scan/issue belongs to `ctx.user.id`).

### 4.2 Consume

| Check | Failure |
|---|---|
| HS256 signature with current or previous key (`kid`) | `UNAUTHENTICATED` |
| `aud = codesentinel-gateway-scoped`, `exp` valid | `TOKEN_EXPIRED` |
| `scope` equals the route's scope; bound ID (`jobId`, `issueId`) equals the path/body ID | `FORBIDDEN` |
| `SET cs:st:{jti} 1 NX EX ttl` succeeds (first use) | `TOKEN_REUSED` |
| `sub` not in denylist | `ACCOUNT_DISABLED` |

Transport and leak controls: stream tokens in `?st=` (EventSource cannot send headers) with logs redacting `st`, `Referrer-Policy: no-referrer` on SSE routes; upload and AI tokens in `Authorization: Upload …` / `Authorization: Stream …`.

---

## 5. Service-to-Service

### 5.1 Gateway/Worker → ML

```ts
// clients/ml-auth.ts (sketch): cached for 50 s, minted per process
const serviceJwt = () => new SignJWT({ rid: requestId() })
  .setProtectedHeader({ alg: "HS256" }).setIssuer("codesentinel-gateway").setAudience("codesentinel-ml")
  .setSubject(isWorker ? "gateway-worker" : "gateway-api").setIssuedAt().setExpirationTime("60s")
  .sign(env.ML_SERVICE_JWT_KEY);
```

ML verifies with PyJWT (HS256, leeway 10 s) on every route except `/healthz`, `/readyz`; missing/invalid ⇒ 401. ML has no public ingress.

### 5.2 Worker → Web internal routes (identity purge, ban sync)

| Header | Value |
|---|---|
| `X-CS-Timestamp` | Unix seconds; rejected if > 300 s skew |
| `X-CS-Signature` | `hex(HMAC_SHA256(INTERNAL_HMAC_KEY, method + "\n" + path + "\n" + timestamp + "\n" + sha256(body)))` |

Web routes `/api/internal/*` are not in the BFF allow-list, are blocked from browsers by requiring the signature, and are idempotent.

### 5.3 GitHub

| Direction | Steps |
|---|---|
| Install | `GET /integrations/github/install-url` → signed `state` (userId, nonce, 10 min) → GitHub → callback with `installation_id` + `state` → verify state (single use) → confirm installation via App API → link to user |
| Webhooks | Read raw body → `@octokit/webhooks` `verify(secret, body, signature)` (constant time) → dedupe by `X-GitHub-Delivery` → enqueue → 202 |
| API calls | App JWT (RS256, 10 min) → installation token cached until 5 min before expiry |

---

## 6. Guests

| Rule | Detail |
|---|---|
| Identification | `ipHash = sha256(clientIp + dailySalt)`; `clientIp` from `req.ip` with `trust proxy = TRUST_PROXY_HOPS` (never from a raw `X-Forwarded-For` the client can spoof) |
| Allowed | `POST /analyze?guest=true` and `GET /config` only (BFF + Gateway both enforce) |
| Never | Persistence, tokens, uploads, jobs |

---

## 7. Session and Token Revocation

| Event | Effect | Max delay |
|---|---|---|
| User signs out | Session deleted; next BFF call has no session | Immediate (Web); outstanding Gateway JWTs live ≤ 5 min but only the server holds them |
| Admin disables user | Denylist add + Better Auth ban + sessions revoked via internal route | Immediate at Gateway (denylist); next Web request for sessions |
| Account deletion starts | Denylist add | Immediate |
| Signing key compromise | Rotate keys ([AUTHENTICATION §5.3](../architecture/AUTHENTICATION.md)); old `kid` removed | ≤ 5 min for JWTs |

---

## 8. Local Development

| Need | How |
|---|---|
| Google client for localhost | Owner creates a test OAuth client with redirect `http://localhost:3000/api/auth/callback/google` (T-HUM-005); values in `.env.local` (never committed) |
| Without Google (tests, CI) | `AUTH_TEST_MODE=1` enables a test identity provider stub in the Web; startup fails if `NODE_ENV=production` |
| Generate local secrets | `openssl rand -base64 32` for `BETTER_AUTH_SECRET`, `STREAM_TOKEN_KEY`, `UPLOAD_TOKEN_KEY`, `ML_SERVICE_JWT_KEY`, `INTERNAL_HMAC_KEY` |
| Mint a test Gateway JWT | `pnpm --filter gateway dev:token --sub usr_test --role user` (test JWKS served by the test helper) |
| Call the Gateway directly | `curl -H "Authorization: Bearer $(pnpm -s --filter gateway dev:token --sub usr_test)" localhost:8080/api/v1/me` |

---

## 9. Tests (minimum set)

| Test | Layer |
|---|---|
| Valid JWT → `ctx.user`; wrong `aud`/`iss`/alg/signature → 401; expired → `TOKEN_EXPIRED` | Gateway integration |
| Unknown `kid` triggers one JWKS refetch; second unknown within cooldown → 401 | Gateway unit |
| Denylisted user → 403 `ACCOUNT_DISABLED` on the next request | Gateway integration |
| Scoped tokens: wrong scope, wrong bound ID, reuse, expiry, rotated key | Gateway integration |
| Guest: `?guest=true` only on allowed routes; spoofed `X-Forwarded-For` ignored | Gateway integration |
| Webhook: bad signature 401; redelivery processed once | Gateway integration |
| OAuth: tampered state, unverified email, banned user, unsafe `next` | Web (Playwright + stub IdP) |
| Internal HMAC: bad signature, stale timestamp | Web route tests |
