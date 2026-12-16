## Handoff: T-INF-001 Monorepo scaffold: pnpm workspaces, Turborepo, shared tsconfig/eslint/prettier, folder layout
- **From:** DA-INFRA (session 2026-12-17) → **To:** DA-INFRA (T-INF-002, T-INF-003, T-INF-004), DA-FE (T-WEB-001), DA-BE (T-GW-001, T-CON-001)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-INF-001-monorepo-scaffold-pnpm-workspaces-turbor

### What was done
- `package.json`: `packageManager: pnpm@12.29.0`, `engines.node >=24`, root script contract from CLAUDE.md (`lint`, `typecheck`, `test`, `test:int`, `test:contract`, `e2e`, `e2e:smoke` → `turbo run <name>`; `format` / `format:check` → Prettier). Root Prettier config points at `@codesentinel/config/prettier`.
- `pnpm-workspace.yaml`: workspaces `apps/*`, `packages/*`; **catalog** pins shared tool versions (TypeScript exact `6.0.3`; eslint ^10.17, typescript-eslint ^8.76, prettier ^3.10, turbo ^2.11.15, @eslint/js, globals). Workspaces reference them as `"catalog:"`.
- `turbo.json`: tasks `build`, `lint`, `typecheck` (after `^build`), `test` (outputs `coverage/**`), and uncached `test:int`, `test:contract`, `e2e`, `e2e:smoke`.
- `packages/config` (`@codesentinel/config`): `eslint.js` (flat config: `@eslint/js` recommended + typescript-eslint `strict`, Node globals, `no-explicit-any` error), `prettier.js` (printWidth 100, trailing commas), `tsconfig/base.json` (strict, `noUncheckedIndexedAccess`, `verbatimModuleSyntax`, ES2024), `tsconfig/node.json` (nodenext), `tsconfig/next.json` (bundler, DOM, `jsx: preserve`, `noEmit`).
- Placeholders (**owner-approved exception**): `apps/web`, `apps/gateway`, `packages/contracts`, `packages/ui-tokens`, each `package.json` (`lint`, `typecheck`), `tsconfig.json`, `eslint.config.js`, `src/index.ts` (`export {}`).
- `.node-version` (26), `.prettierignore` (docs, Markdown, Python paths, generated output), `pnpm-lock.yaml`.

### Evidence
- Acceptance from a clean install: `pnpm i && pnpm turbo lint` → `Tasks: 5 successful, 5 total`, exit 0.
- `pnpm typecheck` 4/4; `test`, `test:int`, `test:contract`, `e2e`, `e2e:smoke` exit 0 with no tasks yet; `pnpm format:check` clean.
- Negative check: an unused `any` variable in `apps/gateway/src/index.ts` → 2 lint errors (`no-unused-vars`, `no-explicit-any`); reverted, not committed.
- `tools/dev/verify.sh e2e`: passed `task-data node:lint node:typecheck node:test node:test:int node:test:contract`; skipped `ml` (T-INF-002), `secrets` (gitleaks not installed), `e2e` (no compose test file yet).
- `check_ownership.py --task T-INF-001 --base main`: flags only the approved placeholders (DA-FE, DA-BE), generated delivery docs from the status change, and `.node-version`, `.prettierignore`, `pnpm-lock.yaml` (default owner DA-LEAD).

### Interfaces produced or changed
- Root script contract (CLAUDE.md), consumed by `tools/dev/verify.sh` and CI (T-INF-004). Workspaces opt in by defining a script of the same name.
- Shared config imports: `@codesentinel/config/eslint`, `@codesentinel/config/prettier`, `@codesentinel/config/tsconfig/{base,node,next}.json`.
- Package names are unscoped (`web`, `gateway`, `contracts`, `ui-tokens`) so documented commands such as `pnpm --filter gateway …` and `pnpm --filter contracts build` work as written.

### Decisions made (and why)
- Turbo pinned to 2.11.15, not 2.11.16: 2.11.16 was ~14 h old and pnpm's default minimum release age (1 day) held it back; pnpm auto-added a `minimumReleaseAgeExclude` entry, which was removed rather than bypass the supply-chain delay.
- Tool versions in a pnpm catalog so a version bump is one line.
- Vitest and Playwright are not installed; they belong to T-QA-001.

### Known issues / limitations
- **Doc gap (Corepack):** TECH_STACK §2 says "pnpm via Corepack", but Node 25+ no longer ships Corepack. pnpm is installed with Homebrew and pinned through `packageManager`. Proposed wording for TECH_STACK (DA-LEAD/owner): "pnpm 12.x, installed standalone (Homebrew or the pnpm installer) and pinned via `packageManager`; Corepack is not bundled with Node ≥ 25."
- gitleaks is not installed locally, so the secrets step of `verify.sh full` is skipped.
- `pnpm` reports TypeScript 7 as newer; intentional (ADR-0026 pins 6.0.3).

### Next steps
1. T-WEB-001, T-GW-001, T-CON-001: replace the placeholder `package.json`/`src` in your folder; keep `lint` and `typecheck` scripts and extend `@codesentinel/config` (web adds `eslint-config-next` and uses `tsconfig/next.json`).
2. T-INF-004: CI calls the root scripts plus `pnpm format:check`; then the owner adds the job names as required checks on `main`.
3. T-INF-002: Python toolchain in `apps/ml` (not a pnpm workspace; no `package.json` there).

### Watch out for
- New dependencies younger than one day are refused by pnpm by default; pick an older patch release instead of adding exclusions.
- Keep TypeScript at 6.0.3 until typescript-eslint supports 6.1+/7 (ADR-0026).
- `.prettierignore` excludes all Markdown and `docs/`; formatting docs with Prettier would rewrite the hand-formatted specs.

### Proposed new tasks (out of scope here)
- Update TECH_STACK/DEPENDENCIES for the Corepack change · DA-LEAD
- Install gitleaks locally (owner) so `verify.sh full` runs the secrets step · HU-OWNER
