## Handoff: T-AUTH-003 Roles and bans: admin plugin, requireAdmin, disabled-user handling
- **From:** DA-BE (session 2026-12-18) → **To:** HU-OWNER (PR review), then DA-BE (T-GW-002, T-GW-009, T-GW-016), DA-FE (T-AUTH-004)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-AUTH-003-roles-and-bans-admin-plugin-requireadmin

### What was done
- Gateway (`apps/gateway`):
  - `src/http/middleware/authorize.ts`: `requireRole("admin")` and `requireAdmin`. No `req.user` → 401 (a route that forgot `requireUser` fails closed); role other than `admin` → 403 `FORBIDDEN`.
  - `src/modules/auth/denylist.ts`: `replaceAll(ids)` replaces the set in one MULTI (DEL plus batched SADD), so no request sees a half-built list.
  - `src/modules/auth/disabled-users.ts`: `createDisabledUsers({ limits, denylist, log })` with `rebuild()`, `disable(userId, { adminId, reason })`, `enable(userId, { adminId })`. Source of truth `user_limits.disabled`.
  - `src/main.ts`: rebuilds the denylist after both stores connect and before `listen`; failure logs `denylist_rebuild_failed` and exits 1 (same fail-fast as the stores). Logs a count only.
- Web (`apps/web/lib/auth.ts`):
  - `admin({ defaultRole: "user", adminRoles: ["admin"] })` for the `role`, `banned`, `banReason`, `banExpires` fields; `definePayload` already reads `user.role`.
  - `ADMIN_PLUGIN_PATHS`: all 15 HTTP endpoints of the plugin are in `disabledPaths`.
  - `bannedUserGate`: a small local plugin placed before `admin()`; refuses a session to a banned user with `account_disabled` (an expired timed ban no longer counts).
- Tests:
  - Gateway unit `test/unit/{authorize,disabled-users}.test.ts`; integration `test/integration/disabled-users.test.ts` (real Mongo and Redis); `process.test.ts` gained the boot-rebuild case.
  - Web unit `test/auth-admin.test.ts`; integration `test/integration/admin.test.ts`; `auth-config.test.ts` updated for the new plugin list and path list.

### Evidence
- `tools/dev/verify.sh e2e` (includes `full`) passed: `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract secrets`; skipped `ml:golden` (no `tests/golden`) and `e2e` (no compose test file or `e2e:smoke` script yet).
- Acceptance "Non-admin 403": `authorize.test.ts` (AUTH-31, FR-AUTH-05) and `integration/disabled-users.test.ts` ("non-admin gets 403 and an admin gets 200"). Unknown role values (`Admin`, `superuser`, `admin,user`, empty, array, object, boolean) are plain users.
- Acceptance "disabled user 403 within one request": `integration/disabled-users.test.ts`: the same still-valid token gets 200, then 403 `ACCOUNT_DISABLED` straight after `disable`, then 200 after `enable`. A disabled admin is refused before the role check.
- AUTH-06: `integration/admin.test.ts`: banned user → `/login?error=account_disabled`, no session; lifted ban → signs in; expired timed ban → signs in; running timed ban → refused.
- AUTH-16: a user cannot raise their own role (`role` is not accepted as input on `update-user`).
- Rebuild: stale members dropped, empty set, 2500 users (more than one SADD batch), a Redis flush restored by `rebuild`, and the real process rebuilds before `server_started` (no user ID in the log).
- Mutation checks, all fail the tests and were restored: admin paths removed from `disabledPaths`; `bannedUserGate` removed; the ban condition forced false; the role comparison forced true; `replaceAll` removed from `rebuild`; the Redis `deny` removed from `disable`.
- `check_ownership.py --task T-AUTH-003 --base main` flags three DA-FE test files: `apps/web/test/auth-admin.test.ts`, `apps/web/test/auth-config.test.ts`, `apps/web/test/integration/admin.test.ts`. Required reviewers DA-FE and DA-SEC. Same kind of flag the owner approved for the earlier auth tests; the owner confirms in the PR (label added by the owner, not by me).

### Interfaces produced or changed
- Gateway: `requireAdmin`, `requireRole`; `Denylist.replaceAll`; `createDisabledUsers(...) → { rebuild, disable, enable }`. No new env variable, no new error code (`FORBIDDEN` and `ACCOUNT_DISABLED` existed).
- Web: `ADMIN_PLUGIN_PATHS`; user fields `role` (`user` | `admin`), `banned`, `banReason`, `banExpires` in the `user` collection; JWT `role` is `admin` only for the exact stored value `admin`.
- No contract change.

### Decisions made (and why)
- **All admin-plugin HTTP endpoints are disabled.** AS-1 says admin is granted only by the owner outside the product, AZ-5 says admins do not read user content (impersonation would), and admin screens use the Gateway. Server-side `auth.api.*` still works for the later `admin:grant` script.
- **Order of the two writes** in `disable` (Redis, then MongoDB) and `enable` (MongoDB, then Redis): a half-failure always leaves the user blocked, never wrongly unblocked.
- **A local plugin for the ban gate.** Better Auth runs plugin hooks before the top-level `databaseHooks`, so the admin plugin's own check answered first with `BANNED_USER`. AUTH-06 and AUTHENTICATION_FLOW say `account_disabled`, so our check runs earlier, by plugin order. A test pins the order.
- The rebuild is part of boot, before `listen`, so no request is served against an empty copy.

### Known issues / limitations
- `disable` and `enable` are not called by any route yet. The admin endpoints (FR-ADM-03, T-GW-016) must also: require `reason`, refuse self-disable and the last admin (AS-3, AUTH-34), write the audit record in the same transaction (AUDIT_LOGGING), and mirror the ban into Better Auth's `user.banned` through an internal Web route (the Gateway does not write the `user` collection). Until then a disabled user can still sign in to the Web, but every Gateway call answers 403.
- A ban set only on the Web side (`user.banned`, for example by a manual DB edit) does not reach the denylist: existing sessions keep minting tokens until they expire. Banning through the Better Auth API revokes sessions; a DB edit does not.
- A rebuild running at the same moment as an admin disable on another instance can drop that one entry (narrow window, startup only). A Redis flush or eviction at runtime also loses the copy until the next restart; a periodic rebuild is not in the spec and is proposed below.
- A demoted admin keeps `role: admin` in an already-minted token for up to 5 minutes.
- The first admin must be set by editing the user's `role` in MongoDB; the `admin:grant` script (AS-1) does not exist yet.

### Next steps
1. HU-OWNER: review the PR, squash-merge.
2. T-GW-002: build `requireUser` into the route registry; `auth: "admin"` composes `requireUser` and `requireAdmin`; the authz matrix (AUTH-31) covers every admin route.
3. T-AUTH-004 (DA-FE): the login page maps `?error=account_disabled` to a clear message (FR-AUTH-07); `/admin/**` uses `session.user.role`.

### Watch out for
- Keep `bannedUserGate` before `admin()` in `plugins`; the config test fails otherwise.
- Never add an admin-plugin path back to the browser; if Better Auth adds an endpoint, `auth-admin.test.ts` fails until it is listed.
- `cs:auth:deny` is still the only key set without a TTL; only `replaceAll`, `deny` and `undeny` write it.

### Proposed new tasks or doc changes (out of scope here)
- `admin:grant` script (AS-1) and the Web internal route that mirrors a Gateway disable into `user.banned`, with HMAC (AUTH-26) · DA-BE.
- Periodic denylist reconcile (for example every 5 minutes) to cover a Redis flush · DA-BE.
- REDIS_DESIGN §4.4 line 115 says the source is `user.disabled`; it is `user_limits.disabled` (DATABASE_SCHEMA §6.2) · DA-DOC, fits T-DOC-003.
- AUTHENTICATION §3.1 snippet: add the admin plugin as built, with the disabled paths · T-DOC-003.
