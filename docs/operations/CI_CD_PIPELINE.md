# CI/CD Pipeline: Build, Test and Deployment Automation

| Field | Value |
|---|---|
| Document ID | OPS-04 |
| Version | 1.0 (Draft) |
| Owner | DA-INFRA · DA-SEC (security jobs, `.github/workflows/**` review) |
| Date | 2026-12-16 |
| Related | [MERGE_STRATEGY §2, §8](../delivery/MERGE_STRATEGY.md) (required checks, branch protection) · [TESTING_STRATEGY](../delivery/TESTING_STRATEGY.md) · [DEPLOYMENT](DEPLOYMENT.md) · [DOCKER_ARCHITECTURE](DOCKER_ARCHITECTURE.md) · NFR-PORT-03 · T-INF-002, T-INF-006 |

This document is authoritative for workflows, job names and gates. TESTING_STRATEGY defines what the suites contain.

---

## 1. Workflows

| File | Trigger | Purpose |
|---|---|---|
| `.github/workflows/ci.yml` | `pull_request`, `push` to `main` | Required checks (§2) |
| `.github/workflows/nightly.yml` | `schedule` 02:17 UTC daily, manual | Full E2E, axe, Lighthouse, ZAP, dependency audit, restore test (weekly) |
| `.github/workflows/deploy.yml` | `push` to `main` (after `ci` success), manual `workflow_dispatch` with `env` input | Build/push images, deploy staging, smoke, promote to prod (§4) |
| `.github/workflows/model-release.yml` | Manual, input `model_set` | Fetch + verify bundle, build ML image, gate report, deploy (§5) |
| `.github/workflows/ai-evals.yml` | PRs touching `apps/gateway/src/modules/assist/**`, prompts; manual | AI eval suite ([EVALUATION](../ai/EVALUATION.md)) |
| `.github/workflows/rollback.yml` | Manual, inputs `env`, `target` | Redeploy recorded previous images / Web deployment ([ROLLBACK_PLAN §3](ROLLBACK_PLAN.md)) |
| `.github/workflows/release.yml` | Tag `v*` | Release notes from CHANGELOG, attach SBOMs |

## 2. PR Pipeline (`ci.yml`)

| Job | Contents | Required | Budget |
|---|---|---|---|
| `static` | ESLint, Ruff, Prettier/ruff format check, `tsc --noEmit`, mypy, `build_delivery.py --check` | ✅ | 3 min |
| `contracts` | OpenAPI lint, oasdiff breaking-change check, generated types up to date | ✅ | 2 min |
| `unit` | Vitest (web, gateway) and pytest (ml) with coverage gates | ✅ | 5 min |
| `integration` | Gateway Testcontainers suites, ML API + contract tests, job/event schemas | ✅ | 7 min |
| `security-fast` | Gitleaks, `pnpm audit --audit-level high`, pip-audit, Semgrep on own code, licence check | ✅ | 3 min |
| `build` | Docker builds (gateway, ml with fixture models), Trivy (fail on critical), image size check | ✅ | 5 min |
| `e2e-smoke` | Compose up + Playwright `@smoke` (chromium) | ✅ when `apps/**` changed | 6 min |
| `ownership` | `tools/delivery/check_ownership.py` against the PR's task | ✅ | < 1 min |
| `env-names` | `.env.example` names ⇔ env schemas | ✅ | < 1 min |
| `golden-ml` | ML golden outputs ([MODEL_REGRESSION_TESTING §3](../testing/MODEL_REGRESSION_TESTING.md)) | ✅ when `apps/ml/**` changed | 2 min |

Independent jobs run in parallel; the PR feedback target is ≤ 12 min wall time (TG-2). Path filters (`dorny/paths-filter`) skip unaffected services, but the required-check names always report (skipped = success).

## 3. Workflow Rules

| Rule | Detail |
|---|---|
| CI-1 | Actions pinned by commit SHA; Renovate updates them |
| CI-2 | `permissions:` minimal per job (default `contents: read`); deploy jobs use GitHub Environments with required reviewer (owner) for `prod` |
| CI-3 | No secrets available to `pull_request` from forks; `pull_request_target` is not used |
| CI-4 | Caches: pnpm store, uv cache, Docker layer cache (`type=gha`); keys include lockfile hashes |
| CI-5 | Secrets never echoed; `set -x` forbidden in steps that use secrets |
| CI-6 | Agents MUST NOT edit workflows or branch protection without a DA-SEC-reviewed task ([AGENTS.md](../../AGENTS.md)) |
| CI-7 | Every image pushed is tagged with the git SHA and accompanied by an SBOM (Syft) |
| CI-8 | Failed `main` build ⇒ revert per [MERGE_STRATEGY §7](../delivery/MERGE_STRATEGY.md) |

## 4. Deploy Pipeline (`deploy.yml`)

```
main green ─▶ build & push images (sha tag) ─▶ migrate staging ─▶ deploy staging
           ─▶ smoke staging (E2E @smoke + /readyz) ─▶ [owner approval: prod environment]
           ─▶ migrate prod (expand-only) ─▶ deploy prod (gateway, worker, ml) ─▶ smoke prod
           ─▶ watch 15 min (error rate, latency) ─▶ done | auto-rollback
```

| Step | Detail |
|---|---|
| Build & push | Gateway and ML images to the host's registry (or GHCR); ML image only rebuilt when `apps/ml/**` or `MODEL_SET` changed |
| Web | Vercel Git integration builds previews per PR and production on `main`; Vercel production promotion waits for the backend deploy via a deploy hook (§4 of [DEPLOYMENT](DEPLOYMENT.md)) |
| Migrations | `pnpm --filter gateway migrate --env <env>` as a one-off job **before** the new code; only expand steps in the same release ([DATA_MIGRATION](../data/DATA_MIGRATION.md)) |
| Smoke | `pnpm e2e -- --grep @smoke` against the environment + `curl -fsS https://api.<domain>/readyz` |
| Watch | Script polls metrics: 5xx > 5% or p95 > 2× baseline for 5 min ⇒ trigger [ROLLBACK_PLAN §3](ROLLBACK_PLAN.md) |

## 5. Model Release Pipeline (`model-release.yml`)

1. Fetch bundle for `model_set` from the model store; verify hashes and signatures (MODEL_REGISTRY §5).
2. Run `eval/gate.py` report retrieval; fail if the stored gate report is missing or blocking.
3. Build `codesentinel-ml:<sha>-<model_set>`; run golden + API tests with the real set; benchmark B-1/B-2.
4. Deploy to staging → smoke → owner approval → prod.
5. Record the deployed set in `docs/delivery/CHANGELOG.md` (PR opened by the workflow; owner merges).

## 6. Commands

| Task | Command |
|---|---|
| Run CI locally (subset) | `pnpm turbo run lint typecheck test` · `cd apps/ml && uv run ruff check && uv run mypy app && uv run pytest` |
| Lint workflows | `actionlint` |
| Trigger deploy manually | `gh workflow run deploy.yml -f env=staging` |
| Trigger model release | `gh workflow run model-release.yml -f model_set=<set>` |
| Watch a run | `gh run watch` |
