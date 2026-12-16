# Authentication & Authorization: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-07 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [SECURITY](SECURITY.md) · [DATA_FLOW §3](DATA_FLOW.md) · [ADR-0006](ADR/0006-better-auth-and-gateway-jwt.md) · FR-AUTH-01–07 |

---

## 1. Summary

| Layer | Mechanism |
|---|---|
| **User sign-in** | Google OAuth 2.0 / OpenID Connect via **Better Auth** in the Web service (Authorization Code + PKCE, `state`, `nonce`) |
| **Browser session** | Better Auth session cookie (HttpOnly, Secure, SameSite=Lax); sessions stored in MongoDB with Redis as secondary storage |
| **Web → Gateway** | Short-lived **JWT** (≤ 5 min) issued by Better Auth's JWT plugin, verified by the Gateway against the Web's **JWKS** |
| **Browser → Gateway (SSE, uploads)** | Single-use, scoped **stream tokens** (60 s) and **upload tokens** (5 min) minted by the Gateway |
| **Gateway → ML** | **Service JWT** (HS256, 60 s, `aud=codesentinel-ml`) + private network |
| **Worker → Web (identity purge)** | Signed internal request (HMAC) to a non-public route |
| **GitHub → Gateway** | Webhook HMAC-SHA256 signature |
| **Gateway → GitHub** | GitHub App JWT → installation access tokens |
| **Authorization** | Roles (`user`, `admin`) + resource ownership on every query + feature-level checks |

Better Auth APIs and option names below must be checked against the pinned version at P1 ([ADR-0006](ADR/0006-better-auth-and-gateway-jwt.md), ARCHITECTURE AR-6).

---

## 2. Identity Provider Configuration (Google)

| Setting | Value |
|---|---|
| OAuth client type | Web application |
| Authorized JavaScript origin | `https://<domain>` (+ `http://localhost:3000` for dev client) |
| Authorized redirect URI | `https://<domain>/api/auth/callback/google` |
| Scopes | `openid`, `email`, `profile` **only** (NFR-PRIV-01) |
| Consent screen | App name, support email, homepage, **privacy policy URL** (C-BUS-02); Testing status for beta users, Production before public launch (A-16) |
| Separate clients | One per environment (dev, staging, prod) |

---

## 3. Sign-In and Session Lifecycle

### 3.1 Better Auth server configuration (sketch)

```ts
// apps/web/lib/auth.ts
import { betterAuth } from "better-auth";
import { mongodbAdapter } from "better-auth/adapters/mongodb";
import { admin, jwt } from "better-auth/plugins";

export const auth = betterAuth({
  baseURL: env.PUBLIC_WEB_URL,
  secret: env.BETTER_AUTH_SECRET,
  database: mongodbAdapter(mongoDb),
  secondaryStorage: redisSecondaryStorage(redis, { prefix: "ba:" }),
  socialProviders: {
    google: { clientId: env.GOOGLE_CLIENT_ID, clientSecret: env.GOOGLE_CLIENT_SECRET, prompt: "select_account" },
  },
  session: { expiresIn: 60 * 60 * 24 * 7, updateAge: 60 * 60 * 24 },   // 7 d idle, refreshed daily
  user: { additionalFields: { plan: { type: "string", defaultValue: "free" }, lastLoginAt: { type: "date" } } },
  advanced: { useSecureCookies: true, cookiePrefix: "cs" },
  plugins: [
    admin({ defaultRole: "user", adminRoles: ["admin"] }),
    jwt({ jwt: { issuer: env.PUBLIC_WEB_URL, audience: "codesentinel-gateway", expirationTime: "5m",
                 definePayload: ({ user }) => ({ role: user.role ?? "user" }) } }),
  ],
  databaseHooks: { session: { create: { after: async (s) => markLastLogin(s.userId) } } },
  rateLimit: { enabled: true, storage: "secondary-storage" },
});
```

### 3.2 Rules

| Rule | Detail | Requirement |
|---|---|---|
| Email must be verified | Reject Google profiles with `email_verified = false` | FR-AUTH-01 |
| Return-to | `callbackURL` must be a **relative** path on our origin (open-redirect guard) | FR-AUTH-04 |
| Idle expiry | 7 days; refreshed at most daily while active | FR-AUTH-02 |
| Sign-out | Deletes the session (MongoDB + Redis) and clears the cookie | FR-AUTH-02 |
| Banned / disabled | Better Auth admin plugin `banned = true` blocks sign-in; Gateway denylist blocks API calls | FR-AUTH-07 |
| Account linking | Only Google is enabled; no email/password, so no linking attacks | OOS-04 |

### 3.3 Route protection in Web

- `proxy.ts` (Next.js request proxy) does an **optimistic** cookie-presence check and redirects to `/login?next=…`.
- Every Server Component and route handler that needs a user calls `auth.api.getSession()` (the **authoritative** check).
- `/admin/**` additionally requires `session.user.role === "admin"` on the server; the UI never relies on hiding links.

---

## 4. Web → Gateway Tokens

### 4.1 Token minting

On each server-side Gateway call (Server Component or BFF route), Web obtains a JWT for the current session (Better Auth JWT plugin, cached per request).

| Claim | Value |
|---|---|
| `iss` | `https://<domain>` (Web origin) |
| `aud` | `codesentinel-gateway` |
| `sub` | Better Auth user ID |
| `role` | `user` \| `admin` |
| `iat`, `exp` | `exp − iat` = 300 s |
| `jti` | random |
| Header `kid` | Current signing key ID |
| Algorithm | Better Auth default asymmetric algorithm (EdDSA / Ed25519 at the time of writing; verify at P1) |

The token is sent as `Authorization: Bearer …` **from the Web server only**.

### 4.2 Gateway verification

```ts
const JWKS = createRemoteJWKSet(new URL(env.JWKS_URL), { cacheMaxAge: 10 * 60_000, cooldownDuration: 30_000 });

export async function authenticate(req, _res, next) {
  const token = bearer(req);
  if (!token) return next(unauthenticated());
  const { payload } = await jwtVerify(token, JWKS, {
    issuer: env.PUBLIC_WEB_URL, audience: "codesentinel-gateway", clockTolerance: 30,
  });
  if (await redis.sismember("cs:auth:deny", payload.sub)) return next(forbidden("ACCOUNT_DISABLED"));
  req.ctx.user = { id: payload.sub, role: payload.role === "admin" ? "admin" : "user" };
  next();
}
```

- Unknown `kid` → JWKS refetch (rate-limited by `cooldownDuration`).
- `exp` ≤ 5 min bounds the window in which a revoked session can still call the Gateway. The denylist closes that window for disabled users immediately.

---

## 5. Other Tokens

### 5.1 Stream and upload tokens (browser → Gateway)

| Property | Stream token | Upload token |
|---|---|---|
| Issued by | `POST /jobs/{id}/stream-token` (via BFF) | `POST /uploads/token` (via BFF) |
| Format | Compact JWS, HS256 with `STREAM_TOKEN_KEY` / `UPLOAD_TOKEN_KEY` | Same |
| Claims | `sub`, `jobId`, `scope: "job:events"`, `jti`, `exp` 60 s | `sub`, `scope: "upload"`, limits, `jti`, `exp` 300 s |
| Single use | `SET cs:st:{jti} 1 NX EX 60` on first use; reuse rejected | Same, 300 s |
| Transport | Query `?st=` (EventSource cannot set headers) | `Authorization: Upload …` header |
| Leak controls | Query string redacted in all logs; `Referrer-Policy: no-referrer` on the SSE route; 60 s lifetime + single use + job binding | Header only |

### 5.2 Service JWT (Gateway/Worker → ML)

| Claim | Value |
|---|---|
| `iss` | `codesentinel-gateway` |
| `aud` | `codesentinel-ml` |
| `exp` | 60 s |
| `sub` | `gateway-api` or `gateway-worker` |
| `rid` | request ID |

ML verifies with PyJWT (HS256, `ML_SERVICE_JWT_KEY`, leeway 10 s) on every request except `/healthz` and `/readyz`. The ML service has **no public ingress** (defence in depth).

### 5.3 Key management and rotation

| Key | Store | Rotation | Procedure |
|---|---|---|---|
| Better Auth JWT signing keys | `jwks` collection (private key encrypted with `BETTER_AUTH_SECRET`) | Every 90 days or on suspicion | Generate a new key; publish both in JWKS; new tokens use the new `kid`; remove the old key after > 5 min (max token life) |
| `BETTER_AUTH_SECRET` | Host secrets | On compromise | Rotating invalidates sessions; announce |
| `ML_SERVICE_JWT_KEY` | Host secrets (gateway, ml) | 180 days | Support two keys (`current`, `previous`) during rollout |
| `STREAM_TOKEN_KEY`, `UPLOAD_TOKEN_KEY` | Host secrets (web, gateway) | 180 days | Two-key overlap |
| `INTERNAL_HMAC_KEY` (worker → web purge) | Host secrets | 180 days | Two-key overlap |
| GitHub App private key | Host secrets | Yearly or on compromise | Generate in GitHub settings; deploy; revoke old |
| GitHub webhook secret | Host secrets | Yearly | Update in GitHub + host |
| Google client secret | Host secrets | On compromise | Rotate in Google console |

---

## 6. Authorization Model

### 6.1 Roles and permissions

| Permission | Guest | User | Admin |
|---|:-:|:-:|:-:|
| Snippet analysis (not persisted) | ✅ (5/day/IP) | — | — |
| Snippet analysis (persisted) | — | ✅ | ✅ |
| Uploads, repo scans, PR bot | — | ✅ | ✅ |
| Read/delete **own** scans, issues, feedback, preferences | — | ✅ | ✅ (own) |
| Read **other** users' scans or code | — | ❌ | ❌ (no admin access to user code) |
| Admin overview, queues, model metrics | — | — | ✅ |
| Disable users, change quotas | — | — | ✅ (audited) |
| Export feedback dataset | — | — | ✅ (audited; code only for opted-in users) |

Admins **cannot read user code or individual findings**. Admin tools work on metadata and aggregates (privacy by design).

### 6.2 Enforcement points

| Layer | Check |
|---|---|
| Web | Session present; role for `/admin`; BFF path allow-list |
| Gateway route | `requireUser`, `requireAdmin`, or `allowGuest` middleware per route |
| Gateway module | Every repository method takes `userId` and adds it to the query filter: `scans.findOne({ _id, userId })` |
| Not-found semantics | Another user's resource returns **404**, never 403, so IDs cannot be probed (NFR-SEC-04) |
| Worker | Job payload carries `userId`; every write includes it; jobs are created only by authenticated routes or verified webhooks |
| ML | Trusts only the service JWT; receives no user identity beyond the request ID |
| Database | Per-service DB users with collection-level roles ([DATABASE_SCHEMA §2](DATABASE_SCHEMA.md)) |

### 6.3 Ownership helper (Gateway)

```ts
export async function getOwnedScan(ctx: Ctx, scanId: string) {
  const scan = await Scan.findOne({ _id: decodeId("scn", scanId), userId: ctx.user.id }).lean();
  if (!scan) throw new AppError("NOT_FOUND", { resource: "scan" });
  return scan;
}
```
Lint rule (custom ESLint, or code review checklist): **no** `Model.find*(` call in `modules/` without `userId` in the filter, except in `admin/` and `maintenance/` (reviewed).

---

## 7. GitHub Integration Auth

| Step | Mechanism |
|---|---|
| Connect | User clicks *Connect GitHub* → Gateway returns the App install URL with a signed `state` (`userId`, nonce, 10 min) |
| Callback | GitHub redirects with `installation_id` + `state` → Gateway verifies `state`, then checks the installation via the App API → links to `userId` |
| API calls | App JWT (RS256, 10 min) → installation access token (short-lived; cached in memory until 5 min before expiry) |
| Webhooks | HMAC-SHA256 on the raw body with `GITHUB_WEBHOOK_SECRET`; constant-time compare; delivery-ID dedupe |
| Least privilege | Repository permissions: *Contents: read*, *Pull requests: write*, *Metadata: read*; events: `pull_request`, `installation`, `installation_repositories` ([INTEGRATIONS §3](INTEGRATIONS.md)) |

---

## 8. Threats Specific to Auth

| Threat | Control |
|---|---|
| OAuth code interception | PKCE |
| CSRF on login | `state` stored server-side (verification table) |
| ID token replay | `nonce`; `exp` check |
| Open redirect after login | Relative `callbackURL` only |
| Session fixation | New session ID on sign-in |
| Cookie theft via XSS | HttpOnly cookies; strict CSP; React escaping; no `dangerouslySetInnerHTML` with user content |
| Token leakage to browser | Gateway JWTs minted and used server-side only |
| Stream token leak via logs/referrers | Redaction, `no-referrer`, 60 s single-use |
| Stolen JWT reuse | 5 min expiry; audience binding; denylist |
| Privilege escalation | Role taken from a signed claim and re-checked against `user_limits.disabled`; admin actions audited |
| Brute force / enumeration | Rate limits; uniform 404 for foreign resources |

---

## 9. Testing Checklist

- [ ] Sign-in succeeds with a verified Google account; fails with `email_verified=false` (mocked provider).
- [ ] Tampered JWT signature, wrong `aud`, wrong `iss`, expired token → 401 with the right code.
- [ ] Unknown `kid` triggers one JWKS refetch; repeated unknown `kid` is throttled.
- [ ] Disabled user: Gateway 403 within one request of the admin action; sign-in blocked.
- [ ] User A cannot read/delete/export User B's scan (404) across every scan, issue, job and feedback endpoint.
- [ ] Stream token: wrong job → 403; reused → 401; expired → 401.
- [ ] ML rejects requests without a valid service JWT (401), even from inside the network.
- [ ] Webhook with a bad signature → 401; duplicate delivery → processed once.
- [ ] `callbackURL=https://evil.example` is ignored.
