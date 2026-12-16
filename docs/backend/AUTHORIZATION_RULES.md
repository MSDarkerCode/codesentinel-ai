# Authorization Rules: Roles and Resource Permissions

| Field | Value |
|---|---|
| Document ID | BE-05 |
| Version | 1.0 (Draft) |
| Owner | DA-BE · DA-SEC (review) |
| Date | 2026-12-16 |
| Related | [AUTHENTICATION §6](../architecture/AUTHENTICATION.md) · [AUTHENTICATION_FLOW](AUTHENTICATION_FLOW.md) · [API_SPECIFICATION](API_SPECIFICATION.md) · [SECURITY](../architecture/SECURITY.md) · NFR-SEC-04 · FR-AUTH-05 |

Authentication answers *who is calling*. This document answers *what they may do*. Every rule is enforced in the **Gateway**; the Web's checks are for user experience only.

---

## 1. Principals and Roles

| Principal | How identified | Role |
|---|---|---|
| Guest | No token; `?guest=true` via BFF; hashed IP | `guest` |
| User | Gateway JWT `sub` | `user` |
| Admin | Gateway JWT `role = "admin"` (set via Better Auth admin plugin; only the owner grants it) | `admin` (also has all `user` permissions on **own** data) |
| Scoped token holder | Stream/upload/AI token | Acts as its `sub`, limited to one scope + one resource |
| Worker | Internal process (no HTTP identity) | Acts as the `userId` in the job payload |
| GitHub | Webhook signature | Can only trigger webhook handling |
| ML service | — | Has no access to Gateway data |

There are exactly two persistent roles (`user`, `admin`) (FR-AUTH-05). Roles come only from the signed JWT claim; a request body or header can never set a role.

---

## 2. Authorization Principles

| ID | Rule |
|---|---|
| AZ-1 | **Deny by default.** A route without an explicit `auth` and rule in the registry fails to register (startup error) |
| AZ-2 | **Ownership on every query.** User data is always filtered by `userId = ctx.user.id` inside the repository function, not only in the route |
| AZ-3 | **404 for others' resources.** A resource that exists but belongs to someone else returns `404 NOT_FOUND`, identical to a missing one (no ID probing, NFR-SEC-04) |
| AZ-4 | **403 for role failures.** A non-admin calling an admin endpoint gets `403 FORBIDDEN` (FR-AUTH-05). The Web shows a 403 page for `/admin/**` |
| AZ-5 | **Admins don't read user content.** No admin endpoint returns user code, issue messages or ranges of other users; only metadata and aggregates (privacy by design) |
| AZ-6 | **Feature flags are enforced server-side.** A disabled feature returns `404 NOT_FOUND` for its routes |
| AZ-7 | **Least privilege for tokens.** Scoped tokens authorize one action on one resource, once |
| AZ-8 | **Writes are attributable.** Admin writes are audited; user writes carry `userId` and `requestId` |

---

## 3. Permission Matrix

✅ allowed · ⛔ 403 · 🚫 404 (treated as not found) · — not applicable

| Capability | Endpoints | Guest | User (own) | User (other's) | Admin (own) | Admin (other's) |
|---|---|:-:|:-:|:-:|:-:|:-:|
| Public config | #2 | ✅ | ✅ | — | ✅ | — |
| Analyze snippet (not saved) | #3 `?guest=true` | ✅ (5/day/IP) | — | — | — | — |
| Analyze snippet (saved) | #3, #17 | ⛔ 401 | ✅ | — | ✅ | — |
| Read/delete scans, issues, code, diff, export | #11–#19 | ⛔ 401 | ✅ | 🚫 | ✅ | 🚫 |
| Explanations | #20 | ⛔ 401 | ✅ | 🚫 | ✅ | 🚫 |
| Feedback | #21, #22 | ⛔ 401 | ✅ | 🚫 | ✅ | 🚫 |
| Dashboard, trends, insights, preferences | #23–#27 | ⛔ 401 | ✅ | — (always own) | ✅ | — |
| Similar-code search | #28 | ⛔ 401 | ✅ corpus + own units | 🚫 (never returned) | ✅ same as user | 🚫 |
| Uploads, jobs, stream tokens, cancel | #4–#10 | ⛔ 401 | ✅ | 🚫 | ✅ | 🚫 |
| GitHub connect, repos, PR bot | #29–#33 | ⛔ 401 | ✅ | 🚫 | ✅ | 🚫 |
| Delete own account | #34 | ⛔ 401 | ✅ | — | ✅ (not the last admin) | — |
| AI consent, AI features, AI feedback | A1–A7 | ⛔ 401 | ✅ | 🚫 | ✅ | 🚫 |
| Admin overview, queues, models, AI usage | #36, #37, #42, A8 | ⛔ | ⛔ 403 | — | ✅ | ✅ (aggregates) |
| Retry/discard jobs | #38, #39 | ⛔ | ⛔ 403 | — | ✅ | ✅ (audited) |
| Search users, disable, quotas | #40, #41 | ⛔ | ⛔ 403 | — | ✅ (not self-disable) | ✅ (audited, reason required) |
| Feedback export | #43 | ⛔ | ⛔ 403 | — | ✅ | ✅ (code only if opted in) |

Guests calling a user endpoint get `401 UNAUTHENTICATED` (the BFF normally blocks them earlier with 403 from its allow-list).

---

## 4. Ownership Enforcement

### 4.1 Repository rule

```ts
// modules/scans/repo.ts (sketch)
export async function findOwnedScan(ctx: Ctx, scanId: string, projection = DEFAULT_PROJECTION) {
  const _id = ids.decode("scn", scanId);                         // malformed → NOT_FOUND, not 400 (no oracle)
  const scan = await ScanModel.findOne({ _id, userId: ctx.user!.id }, projection).lean();
  if (!scan) throw new AppError("NOT_FOUND", { resource: "scan" });
  return scan;
}
```

| Resource | Owner field | Helper |
|---|---|---|
| Scan | `scans.userId` | `findOwnedScan` |
| Issue | `issues.userId` | `findOwnedIssue` |
| Job | `scans.userId` via `scans.job.jobId`, or job data `userId` | `findOwnedJob` |
| Repo link | `repo_links.userId` | `findOwnedRepo` |
| AI interaction / thread | `ai_interactions.userId` | `findOwnedInteraction` |
| Preferences, limits, weaknesses | keyed by `userId` (always own) | — |

The registry's `owned: "scan" | "issue" | "job" | "repo"` calls the helper **before** the handler and puts the document in `input.resource`, so handlers can't forget the check.

### 4.2 Lists and aggregates

All list and aggregate queries MUST start their filter or `$match` with `{ userId: ctx.user.id }`. Vector searches over user code units MUST include a `userId` filter in the `$vectorSearch` pre-filter (never post-filter only).

### 4.3 Workers

| Rule | Detail |
|---|---|
| W-1 | Jobs are created only by authenticated routes or verified webhooks; the payload's `userId` comes from `ctx`, never from the client body |
| W-2 | Every write in a processor includes the job's `userId` |
| W-3 | PR scans run as the repo link's owner (`repo_links.userId`) |

### 4.4 Lint and review guard

- Custom ESLint rule `cs/require-user-filter`: flags `Model.find*`, `updateOne/Many`, `deleteOne/Many`, `aggregate` in `modules/**` whose filter has no `userId`, except in `modules/admin/**`, `modules/account/**` (purge) and `workers/maintenance/**`, which need a `// authz-reviewed: <reason>` comment.
- PR checklist item: "New queries scoped by userId (AZ-2)".

---

## 5. Middleware

```ts
// http/middleware/authorize.ts (sketch)
export const requireRole = (role: "admin") => (req, _res, next) =>
  req.ctx.user?.role === role ? next() : next(new AppError("FORBIDDEN"));

export const requireFlag = (flag: FlagName) => (req, _res, next) =>
  flags.isOn(flag) ? next() : next(new AppError("NOT_FOUND"));

export const loadOwned = (kind: OwnedKind, param: string) => async (req, _res, next) => {
  req.resource = await OWNED[kind](req.ctx, req.params[param]);   // throws NOT_FOUND
  next();
};
```

Order (from [BACKEND_ARCHITECTURE §5](BACKEND_ARCHITECTURE.md)): `authenticate` → `denylist` → `requireRole` / `requireFlag` → rate limit → quota → idempotency → validate → `loadOwned` → handler. `loadOwned` runs after validation so malformed IDs are handled consistently (still reported as `NOT_FOUND` for path IDs).

---

## 6. Admin Safeguards

| Rule | Detail |
|---|---|
| AS-1 | Admin role is granted only by the owner (Better Auth admin API or DB script `pnpm --filter web admin:grant --email …`), never through the product UI |
| AS-2 | Admin writes require `reason` where they affect a user (disable, quota) and are audited (BR-13.2) |
| AS-3 | An admin cannot disable themselves or demote/disable the last admin |
| AS-4 | Admin responses use dedicated view models (`AdminUserView`, `AdminJobView`) that omit code, issue messages and file paths of user repos |
| AS-5 | Admin endpoints have their own rate tier and are excluded from the BFF for non-admin sessions |

---

## 7. Feature Flags and Releases

| Flag | Routes gated (404 when off) |
|---|---|
| `uploads` | #4, #10 |
| `repoScan` | #5, #29–#33 |
| `prBot` | Webhook PR handling (installation events still processed) |
| `mlExplain` | #20 |
| `semanticSearch` | #28 |
| `assist` | A1–A7, A8 |
| `guestMode` | Guest path of #3 (`GUEST_LIMIT_REACHED` → sign-in prompt when off) |

---

## 8. Testing (authz matrix)

The matrix in §3 is executable:

```ts
// test/integration/authz-matrix.spec.ts (sketch)
for (const route of registry) {
  it(`${route.id}: guest`, () => expectStatus(callAs(null, route), route.auth === "optionalUser" ? 200 : 401));
  if (route.owned) it(`${route.id}: other user's resource → 404`, async () => {
    const res = await createAsUserA(route.owned);
    expectStatus(await callAs(userB, route, res.id), 404);
  });
  if (route.auth === "admin") it(`${route.id}: non-admin → 403`, () => expectStatus(callAs(userA, route), 403));
}
```

Run: `pnpm --filter gateway test:int -- authz-matrix`. A new route without a matrix entry fails the suite.
