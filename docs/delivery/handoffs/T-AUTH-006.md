## Handoff: T-AUTH-006 admin:grant script
- **From:** DA-BE (session 2026-12-19) → **To:** HU-OWNER (PR review)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-AUTH-006-admin-grant-script-pnpm-filter-web-admin · PR number in the PR list

### What was done
- `apps/web/lib/auth-admin-grant.ts`: `setUserRole(auth, email, role)` and `runAdminGrant(argv, env, io, deps)`. It finds the user with Better Auth's `internalAdapter.findUserByEmail` and sets the role with `internalAdapter.updateUser`, which also refreshes the cached sessions in Redis. Unknown email: refused. Revoking the last admin: refused (AS-3). Unchanged role: no write.
- `apps/web/scripts/admin-grant.ts`: thin entry point. `apps/web/package.json`: `admin:grant` runs `node --env-file-if-exists=.env.local scripts/admin-grant.ts`.
- `apps/web/lib/auth.ts`: its four relative imports now end in `.ts`, and `apps/web/tsconfig.json` sets `allowImportingTsExtensions`, so plain `node` can load the module (same style as the Gateway scripts). `test/integration/gateway-jwt.test.ts`: two `@ts-expect-error` lines removed because they became unused.
- `apps/web/README.md` (new): usage note. CHANGELOG line added.
- Tests: `test/auth-admin-grant.test.ts` (16, no databases) and `test/integration/admin-grant.test.ts` (4, real MongoDB and Redis, one runs the real script under `node`).

### Evidence
- `tools/dev/verify.sh full` passed: `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract ml:golden secrets`. `pnpm --filter web build` passes with the `.ts` imports.
- Acceptance "Grants and revokes admin by email": integration test (real script, mixed-case email). "Refuses an unknown email": exit code 1, user count unchanged. "Never prints secrets": the secret, the Mongo and Redis URLs and any JWT are absent from the real script's output; unit tests cover a bad configuration (names only) and a connection failure (error name only). "Role shows in the next minted JWT": an existing session mints `user`, then `admin` after the grant, then `user` after the revoke.
- Mutation checks, 5 of 5 caught and restored: last-admin guard off, unknown email accepted, `--yes` guard off, config error prints values, connections not closed.
- `check_ownership.py --task T-AUTH-006 --base main` flags 7 DA-FE paths: `apps/web/README.md`, `package.json`, `scripts/admin-grant.ts`, `tsconfig.json`, and three test files. The card names `apps/web/scripts/admin-grant`. Required reviewers DA-FE and DA-SEC. The owner adds the PR label.

### Interfaces produced or changed
- CLI: `pnpm --filter web admin:grant --email <address> [--revoke] [--yes]`. Exit codes 0 done or already so, 1 refused, 2 bad usage or configuration.
- Exports of `lib/auth-admin-grant.ts`: `setUserRole`, `runAdminGrant`, `connectFromEnv`. No contract, schema or env variable change.

### Decisions made (and why)
- The role goes through Better Auth's `updateUser`, not a raw MongoDB write: with Redis secondary storage the session copy holds the user, so a raw write leaves the old role until the session is rewritten.
- The last admin is protected (AS-3) even for this owner-run script; grant another admin first.
- `--yes` is required for preview, staging and prod, and the command prints the environment and database it uses.
- The command needs the web app's full environment (secret, Mongo, Redis, Google or test provider), because it builds the same auth instance.

### Known issues / limitations
- A token minted before the change keeps its old role until it expires (at most 5 minutes).
- The script writes no audit record; audit logging lives in the Gateway (AUDIT_LOGGING). A record for owner-run grants could be a later task.
- A grant to a user who has never signed in is refused; there is no pre-grant by email.

### Next steps
1. Owner reviews and squash-merges the PR, then runs the command once against the dev database to make the first admin.
2. T-DB-004, T-DOC-003 and the admin screens (T-GW-016) build on the `role` field.

### Watch out for
- Keep the `.ts` extension on imports that the script loads (`lib/auth.ts` and the files it imports). A new extensionless import there breaks the script; `next build` and the vitest unit tests still pass, and only the integration test that runs the real script catches it.
- The integration test starts `node scripts/admin-grant.ts` with a clean environment; it fails if the script needs a variable that the harness does not set.
