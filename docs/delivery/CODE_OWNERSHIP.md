# Code Ownership: Which Agent May Modify Which Files

| Field | Value |
|---|---|
| Document ID | DEL-15 |
| Version | 1.0 (Draft) |
| Owner | DA-LEAD · Manav Sharma (approves changes) |
| Date | 2026-12-16 |
| Machine-readable | `tools/delivery/ownership.yaml` (same content as §2), checked in CI |
| Related | [AGENT_ROLES](AGENT_ROLES.md) · [MERGE_STRATEGY](MERGE_STRATEGY.md) · [SERVICE_BOUNDARIES](../architecture/SERVICE_BOUNDARIES.md) · [AGENTS.md](../../AGENTS.md) Golden Rule 3 |

---

## 1. Rules

| ID | Rule |
|---|---|
| CO-1 | A task PR may modify only paths **owned** by the task's agent role, plus paths marked **shared** with the required reviewers |
| CO-2 | Paths not listed are owned by DA-LEAD and need owner approval |
| CO-3 | Generated files are never hand-edited; change the source and regenerate (§4) |
| CO-4 | A role may *read* any file; ownership is about writing |
| CO-5 | The owner (HU-OWNER) can modify anything, but owner changes to an agent's paths are announced in the daily log so agents rebase |
| CO-6 | Exceptions are granted per task in the task card (`owned_paths_extra`) by DA-LEAD, never by the agent itself |

---

## 2. Ownership Map

Most specific pattern wins.

| Path pattern | Owner | Required reviewers (besides DA-LEAD + owner) |
|---|---|---|
| `apps/web/**` | DA-FE | — |
| `apps/web/lib/auth*`, `apps/web/app/api/auth/**`, `apps/web/app/api/internal/**`, `apps/web/migrations/**` | DA-BE | DA-SEC, DA-FE |
| `apps/web/app/api/bff/**` | DA-FE | DA-BE (allow-list), DA-SEC |
| `apps/gateway/**` | DA-BE | — |
| `apps/gateway/src/modules/assist/**`, `apps/gateway/src/clients/llm/**`, `apps/gateway/src/clients/embed/**` | DA-AI | DA-BE |
| `apps/gateway/migrations/**` | DA-BE | DA-AI (AI collections) |
| `apps/gateway/src/http/middleware/auth*`, `**/uploads/**`, `**/github/webhook*` | DA-BE | DA-SEC |
| `apps/ml/**` | DA-ML | — |
| `apps/ml/app/verify/**` | DA-ML | DA-AI |
| `ml-research/**` | DA-ML | — |
| `ml-research/kb/**`, `ml-research/evals/**`, `evals/**` | DA-AI | — |
| `rules/packs/**` | DA-ML | DA-SEC |
| `rules/docs/**` | DA-DOC | DA-ML |
| `packages/contracts/gateway.yaml`, `packages/contracts/jobs/**`, `packages/contracts/events/**` | DA-BE | DA-FE, DA-QA |
| `packages/contracts/ml.yaml`, `packages/contracts/ml/**` | DA-ML | DA-BE |
| `packages/ui-tokens/**` | DA-FE | — |
| `packages/prompts/**`, `packages/ai-config/**` | DA-AI | DA-SEC (guardrail changes) |
| `packages/config/**`, root `package.json`, `pnpm-workspace.yaml`, `turbo.json`, `tsconfig*.json`, `.eslintrc*`, `ruff.toml` | DA-INFRA | DA-LEAD |
| `infra/**`, `.github/**`, `**/Dockerfile`, `docker-compose*.yml` | DA-INFRA | DA-SEC (`.github/workflows/**`) |
| `infra/k6/**`, `e2e/**`, `**/playwright.config.*`, `**/vitest.config.*` | DA-QA | — |
| `SECURITY.md`, `THIRD_PARTY_NOTICES*` | DA-SEC | — |
| `README.md`, `docs/**` (except below) | DA-DOC | Owning role of the described area |
| `docs/frontend/**` | DA-FE | DA-DOC |
| `docs/backend/**`, `docs/data/**` | DA-BE | DA-DOC |
| `docs/ml/**`, `docs/analysis/**` | DA-ML | DA-DOC |
| `docs/ai/**` | DA-AI | DA-DOC |
| `docs/architecture/**`, `docs/requirements/**` | DA-LEAD (proposals by any role) | Owner approval always |
| `docs/architecture/ADR/**` | Any role may add *Proposed* ADRs | Owner accepts |
| `docs/delivery/**`, `tools/delivery/**`, `AGENTS.md` | DA-LEAD | Owner |
| `tools/delivery/tasks_data.py` (status fields of own tasks) | Task's agent | DA-LEAD |

---

## 3. Shared Files Protocol

| File type | Protocol |
|---|---|
| Contracts | Contract-first PR by the contract owner; all listed consumers review; implementations follow in separate PRs ([API_CONTRACTS §8](../architecture/API_CONTRACTS.md)) |
| Root configs | DA-INFRA PR; other roles request changes via a task or handoff note |
| `tasks_data.py` | Agents change only `status` of their own tasks; structure changes are DA-LEAD's |
| Lockfiles (`pnpm-lock.yaml`, `uv.lock`) | Changed only by the PR that changes dependencies; on conflict regenerate ([MERGE_STRATEGY §6](MERGE_STRATEGY.md)) |
| Migrations | Numbered files owned by DA-BE (DA-AI for AI collections); numbering conflicts resolved by renumbering the later PR |

---

## 4. Generated Files (never hand-edit)

| Generated file | Source | Command |
|---|---|---|
| `docs/delivery/*` sections between `GENERATED` markers, `docs/delivery/tasks.json` | `tools/delivery/tasks_data.py` | `python3 tools/delivery/build_delivery.py` |
| `apps/web/lib/gateway/types.gen.ts`, MSW handlers | `packages/contracts/gateway.yaml` | `pnpm --filter contracts build` |
| `docs/architecture/ADR/README.md` index | ADR files | `pnpm docs:adr-index` |
| `styles/tokens.css` | `packages/ui-tokens` | `pnpm --filter ui-tokens build` |

---

## 5. Enforcement

| Check | How |
|---|---|
| Ownership check | CI job `ownership`: reads the PR's task ID from the branch name, looks up the task's agent in `tasks.json`, and fails if any changed path's owner (per `ownership.yaml`) is a different role without a task-card exception |
| Required reviewers | The PR template lists the reviewers derived from §2; DA-LEAD confirms their approval in the review |
| Generated files | CI regenerates and fails on diff |
| Human override | Owner can merge with label `ownership-override` (logged in DECISIONS if it recurs) |

```yaml
# tools/delivery/ownership.yaml (excerpt)
rules:
  - { pattern: "apps/web/**",                     owner: DA-FE }
  - { pattern: "apps/web/lib/auth*",              owner: DA-BE, reviewers: [DA-SEC, DA-FE] }
  - { pattern: "apps/gateway/src/modules/assist/**", owner: DA-AI, reviewers: [DA-BE] }
  - { pattern: "packages/contracts/gateway.yaml", owner: DA-BE, reviewers: [DA-FE, DA-QA] }
default: { owner: DA-LEAD, reviewers: [HU-OWNER] }
```

Command (local): `python3 tools/delivery/check_ownership.py --task T-GW-005 --base main`.
