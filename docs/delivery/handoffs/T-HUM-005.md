## Handoff: T-HUM-005 Create Google OAuth clients (dev/staging/prod) and consent screen (testing mode)
- **From:** HU-OWNER (recorded by Claude Code, session 2026-12-17) → **To:** DA-BE (T-AUTH-001), DA-INFRA (T-INF-007), HU-OWNER (T-HUM-014, T-HUM-015)
- **Status:** done
- **Branch / PR:** owner/T-HUM-005

### What was done
- Google Cloud project `codesentinelai`, no billing account or card (D-010 respected).
- Consent screen: Testing, External, 1 test user (owner); scopes `openid`, `userinfo.email`, `userinfo.profile` only.
- Web application clients: `codesentinel-dev` (origin `http://localhost:3000`, redirect `http://localhost:3000/api/auth/callback/google`), `codesentinel-staging`, `codesentinel-prod` (no URIs yet).
- Credentials in the owner's vault; dev values in `apps/web/.env.local`.
- Repo: `apps/web/.env.example` (new) with `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` placeholders; [D-011](../DECISIONS.md); B-002 resolved in [BLOCKERS](../BLOCKERS.md).

### Evidence
- Owner-reported console state, 2026-12-17 (agents cannot see the Google console).
- `git check-ignore -v apps/web/.env.local` → `.gitignore:3:.env.*`; the file is untracked and was not opened.
- `git check-ignore apps/web/.env.example` → not ignored (the `!.env.example` rule applies), so the placeholder file is committed.

### Interfaces produced or changed
- Env names for the Web service: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` (SYSTEM_DESIGN §9), now in `apps/web/.env.example`.

### Decisions made (and why)
- One Cloud project for all three clients (D-011): simplest with basic scopes.

### Known issues / limitations
- Acceptance "Dev sign-in possible" can only be demonstrated once T-AUTH-001 adds Better Auth; the dev client is configured for it.
- Staging and prod clients have no JavaScript origins or redirect URIs; under D-010 their addresses will likely be free platform subdomains, not a custom domain.
- `apps/web/.env.example` is in a DA-FE path (owner edit, CODE_OWNERSHIP CO-5); T-WEB-001 should keep these two lines when it replaces the placeholder app.

### Next steps
1. T-AUTH-001 (DA-BE): read the two variables from `apps/web/.env.local`; prove sign-in with the owner's test account.
2. T-INF-007 (DA-INFRA + owner): add staging origin/redirect URIs to `codesentinel-staging` and put its values in the Vercel Preview/staging env.
3. Before R1: same for `codesentinel-prod`; T-HUM-014 adds homepage and privacy policy URL for Production status; T-HUM-015 adds beta testers as test users while in Testing.

### Watch out for
- Google may show a client secret only at creation; if lost, create a new secret in the console and update the vault and env stores.
- Testing status caps the test-user list; only listed accounts can sign in.

### Proposed new tasks (out of scope here)
- Decide the free staging/prod addresses (Vercel subdomain, container host subdomain) under D-010 · HU-OWNER, before T-INF-007
