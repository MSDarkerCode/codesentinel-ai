## Handoff: T-WEB-001 Web skeleton: Next.js 16 App Router, Tailwind 4, shadcn init, ui-tokens package, theme provider
- **From:** DA-FE (session 2026-12-17) → **To:** HU-OWNER (PR review), then DA-FE (T-WEB-002, T-WEB-003), DA-INFRA (T-INF-003), DA-BE (T-AUTH-001)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-WEB-001-web-skeleton-next-js-16-app-router-tailw

### What was done
- `packages/ui-tokens`: `tokens.css` (light on `:root`, dark on `:root[data-theme="dark"]`, and the same dark values in `@media (prefers-color-scheme: dark) { :root:not([data-theme]) }`); `src/index.ts` (typed token names); `test/tokens.test.ts`; `vitest.config.ts`; package exports `.` and `./tokens.css`.
- `apps/web` (placeholder `src/` removed, `app/` layout per FRONTEND_ARCHITECTURE §4): `app/layout.tsx` (Inter and JetBrains Mono via `next/font/google`, `lang="en"`, `suppressHydrationWarning`, skip link), `app/page.tsx` (token showcase), `app/not-found.tsx`, `styles/globals.css` (Tailwind 4, token import, `@custom-variant dark`, `@theme inline` colour map including shadcn semantic aliases), `components/theme-provider.tsx`, `components/theme-toggle.tsx`, `components/ui/button.tsx`, `lib/utils.ts`, `components.json`, `next.config.ts`, `postcss.config.mjs`, `tsconfig.json`, `eslint.config.js` (adds `eslint-config-next`), `vitest.config.ts`, `.gitignore` (`next-env.d.ts`), `test/*`.
- `pnpm-lock.yaml` updated for the new dependencies.

### Evidence
- `tools/dev/verify.sh full`: passed `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit research:ruff research:mypy research:test node:test:int node:test:contract ml:api ml:contract secrets`; skipped `ml:golden` (no `tests/golden`). `verify.sh e2e` also passed; its e2e step was skipped (no `infra/docker-compose.test.yml` or `e2e:smoke` script yet).
- Acceptance "Builds": `pnpm --filter web build` succeeds (Next 16.5.2, Turbopack); `/` and `/_not-found` prerendered; fonts fetched at build. `pnpm --filter web typecheck` passes with no `next-env.d.ts` and no `.next`.
- Acceptance "light/dark tokens render": 22 token tests (parity, no-theme-only fallback, contrast computed from hex incl. tints over the surface; documented ratios match) and 33 web tests (theme provider and toggle, Button, layout and page landmarks, stylesheet wiring, no raw hex). Mutation check: switching the provider to `class` and dropping `[data-theme=dark] *` from the custom variant made the tests fail.
- Real browser (production server, Playwright): dark OS and nothing stored gives `data-theme=dark` (`#0b0b0b` page, `#191919` surface, `#222222` raised, `#242424` subtle); choosing Light on that dark OS gives light and stores `theme=light`; removing the attribute falls back to the OS theme. Screenshots (git-ignored): `.playwright-mcp/web-dark.png`, `.playwright-mcp/web-light-on-dark-os.png`; attach to the PR by hand.
- `check_ownership.py --task T-WEB-001 --base main`: one flag, `pnpm-lock.yaml` (DA-LEAD) from adding dependencies; required reviewer HU-OWNER.

### Interfaces produced or changed
- `ui-tokens/tokens.css` (CSS custom properties; names listed in `packages/ui-tokens/src/index.ts`), imported by `apps/web/styles/globals.css` as `ui-tokens/tokens.css`.
- Tailwind colour utilities from tokens: `bg-page|surface|raised|subtle`, `text-fg|fg-muted|fg-disabled`, `border-line*`, `brand*`, `danger`, `sev-*`, `model-*`, `metric`, plus shadcn names (`background`, `primary`, `border`, `ring`, …).
- Theme: `next-themes` with `attribute="data-theme"`, `defaultTheme="system"`, `enableSystem`, `disableTransitionOnChange`; `dark:` utilities follow `data-theme`.

### Decisions made (and why)
- `data-theme` (DESIGN_SYSTEM §9), not the `class` strategy (owner decision).
- The media-query dark fallback applies only to `:root:not([data-theme])`, so an explicit Light choice stays light on a dark OS (owner decision). A test keeps the two dark blocks identical.
- Pinned the newest releases older than one day (pnpm's release-age rule): `next` and `eslint-config-next` 16.5.2, `lucide-react` 1.93.0; exact versions in `apps/web/package.json`.
- Vitest 5 runs on Vite 8, so JSX uses `oxc: { jsx: { runtime: "automatic" } }`.
- Radius, shadow, font and ease tokens reuse Tailwind's theme variable names, so `rounded-*`, `shadow-*` and `font-*` pick up our values (shadows become `none` in dark).
- `next-env.d.ts` is git-ignored in `apps/web/.gitignore` (generated); root `.gitignore` untouched.

### Known issues / limitations
- Peer warning: `eslint-config-next` plugins (react, import, jsx-a11y) declare ESLint ≤ 9; the repo uses ESLint 10. Lint runs clean (one rule set verified).
- No favicon yet, so the browser console shows one 404 for `/favicon.ico`.
- No coverage tooling; UT-R5 (web ≥ 70%) is not measured yet.
- The no-raw-hex rule (DESIGN_SYSTEM §10) is a unit test, not an ESLint rule. The module-boundary lint rules (FRONTEND_ARCHITECTURE §5) are not added.
- Dark `--danger-fill` with white text is 4.4:1; the destructive Button is semibold, but the 16px+ size rule (§2.2) is not enforced for small sizes.

### Next steps
1. HU-OWNER: review and squash-merge the PR; approve the `pnpm-lock.yaml` flag.
2. T-INF-003 (compose) and T-WEB-002 / T-WEB-003 (app shell, routes) can build on `apps/web`; add shadcn primitives with the CLI (`components.json` is set up; semantic names already map to tokens).
3. T-AUTH-001: `lib/auth*` and `app/api/auth/**` are DA-BE paths; none exist yet.

### Watch out for
- Dependencies younger than one day are refused by pnpm; pick an older patch.
- Keep TypeScript at 6.0.3 (ADR-0026).
- The dark token values exist twice in `tokens.css`; change both (the test fails if they drift).
- Next dev/build may rewrite `tsconfig.json`; review those diffs.
- `apps/web/.env.local` exists locally and was not read.

### Proposed new tasks (out of scope here)
- Doc fixes (DA-LEAD/owner): FRONTEND_ARCHITECTURE §8 says "class strategy", should say `data-theme`; DESIGN_SYSTEM §9 imports `@codesentinel/ui-tokens`, the package is `ui-tokens`; DEPENDENCIES §3 lacks `class-variance-authority`, `clsx`, `tailwind-merge`, `@tailwindcss/postcss`, `jsdom`, `@testing-library/*`.
- Web coverage reporting (`@vitest/coverage-v8`) and axe checks · DA-QA (T-QA-001)
- ESLint `no-restricted-imports` for module boundaries and a raw-hex rule · DA-FE
- Favicon and app icons · DA-FE
