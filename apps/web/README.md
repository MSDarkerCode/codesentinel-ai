# Web (Next.js)

Renders the product and handles sign-in (Better Auth). Rules: `docs/frontend/FRONTEND_ARCHITECTURE.md`, `.claude/rules/web.md`.

## Grant or revoke the admin role

The first admin is granted by the owner, outside the product (AUTHORIZATION_RULES AS-1). The user must have signed in once, so the account exists.

```sh
pnpm --filter web admin:grant --email you@example.com            # grant admin
pnpm --filter web admin:grant --email you@example.com --revoke   # back to user
```

- Reads the same environment as the web app (`apps/web/.env.local` when present; see `.env.example` for names). It prints the environment and database it changed, never a secret.
- An unknown email is refused and no user is created. The last admin cannot be revoked (AS-3): grant another admin first.
- When `APP_ENV` is `preview`, `staging` or `prod` it asks for `--yes`.
- The new role shows in the user's next Gateway JWT (minted at most 5 minutes old), with no sign-out needed. A token minted before the change keeps its old role until it expires.
- Exit codes: 0 done (or already so), 1 refused, 2 bad usage or configuration.
