# Deployment Process

| Field | Value |
|---|---|
| Document ID | OPS-05 |
| Version | 1.0 (Draft) |
| Owner | DA-INFRA (pipelines) · Manav Sharma (prod approval, accounts) |
| Date | 2026-12-16 |
| Related | [CI_CD_PIPELINE](CI_CD_PIPELINE.md) · [DOCKER_ARCHITECTURE](DOCKER_ARCHITECTURE.md) · [ENVIRONMENT_CONFIGURATION](ENVIRONMENT_CONFIGURATION.md) · [ROLLBACK_PLAN](ROLLBACK_PLAN.md) · ADR-0021 (hosting, Proposed) · [IMPLEMENTATION_PLAN §8](../delivery/IMPLEMENTATION_PLAN.md) · T-INF-005, T-INF-006, T-INF-007, T-REL-001 – 004 |

Hosting: Web on Vercel; Gateway API, Worker and ML on one container host chosen by spike T-INF-005 (ADR-0021, Proposed); MongoDB Atlas and managed Redis in the **same region**. Host-specific commands below use `<host-cli>` until the spike decides.

---

## 1. One-Time Setup (owner, T-HUM-*)

Accounts and billing are owner actions; agents MUST NOT create accounts or enter payment details.

| Step | Who | Output |
|---|---|---|
| Create Vercel project linked to the repo (root `apps/web`) | Owner | Preview + production deployments |
| Create container host projects `staging` and `prod`; private network between services | Owner | Service URLs |
| Create Atlas project, clusters/DBs, per-service DB users, IP access list | Owner | `MONGODB_URI` per service and env |
| Create Redis instances (staging, prod) with TLS + ACL | Owner | `REDIS_URL` |
| Google OAuth clients (staging, prod) with redirect URIs | Owner | Client ID/secret |
| GitHub App (staging, prod) | Owner | App ID, key, webhook secret |
| Enter secrets in Vercel and host secret stores ([ENVIRONMENT_CONFIGURATION §3](ENVIRONMENT_CONFIGURATION.md)) | Owner | — |
| Configure GitHub Environments `staging`, `prod` (prod requires owner approval) | Owner | Gated deploys |
| DNS: `<domain>` → Vercel, `api.<domain>` → Gateway; managed TLS | Owner | HTTPS |
| Uptime probes on `/`, `api.<domain>/readyz` | DA-INFRA (config), owner (account) | `ServiceDown` alert |

## 2. Release Types

| Type | What changes | Path |
|---|---|---|
| Routine | Code on `main` | Automatic staging; prod after owner approval ([CI_CD_PIPELINE §4](CI_CD_PIPELINE.md)) |
| Model set | ML image with new `MODEL_SET` | `model-release.yml` ([CI_CD_PIPELINE §5](CI_CD_PIPELINE.md)) |
| Config only | Env var / flag | Update store → restart service; record in CHANGELOG |
| Hotfix | Fix on `hotfix/*` branch | Same pipeline, expedited review ([MERGE_STRATEGY §7](../delivery/MERGE_STRATEGY.md)) |
| Milestone release (R1, R2, R3) | Tagged `v1.0.0`, … | Release checklist §4 + `release.yml` |

## 3. Deployment Order (each release)

| # | Step | Why |
|---|---|---|
| 1 | Run migrations (expand only) | New code expects new indexes/fields; old code tolerates them |
| 2 | Deploy ML | Gateway tolerates either ML version (additive contract, [API_CONTRACTS §8](../architecture/API_CONTRACTS.md)) |
| 3 | Deploy Worker | Drains current jobs (SIGTERM, checkpoint) |
| 4 | Deploy Gateway API | Rolling/blue-green per host; health-gated on `/readyz` |
| 5 | Promote Web | Calls only endpoints that now exist |
| 6 | Smoke + watch 15 min | Auto-rollback on regression |
| 7 | Contract migrations (if any) | In a **later** release, after the old code is gone |

Zero-downtime requirement: the host must support health-gated rolling deploys (spike criterion). If it does not, schedule deploys at low traffic and accept a short blip (documented in ADR-0021).

## 4. Release Checklist (R-milestones)

- [ ] All required checks green on the release commit; nightly green for 3 consecutive nights
- [ ] Performance targets met on staging ([PERFORMANCE_TEST_PLAN](../testing/PERFORMANCE_TEST_PLAN.md)); report in `reports/load/`
- [ ] Security: no open high/critical; ZAP baseline clean; threat model reviewed ([SECURITY_TEST_PLAN §3](../testing/SECURITY_TEST_PLAN.md))
- [ ] Model gate passed and model card updated ([MODEL_CARD](../ml/MODEL_CARD.md))
- [ ] Backups verified within the last 7 days ([BACKUP_AND_RECOVERY §6](BACKUP_AND_RECOVERY.md))
- [ ] Rollback target identified (previous SHA + model set) ([ROLLBACK_PLAN §2](ROLLBACK_PLAN.md))
- [ ] Privacy notice and terms published and matching behaviour ([PRIVACY_POLICY_REQUIREMENTS](../security/PRIVACY_POLICY_REQUIREMENTS.md))
- [ ] CHANGELOG updated; tag pushed by owner

## 5. Verification After Deploy

| Check | Command / place |
|---|---|
| Health | `curl -fsS https://api.<domain>/readyz` → `{"mongo":"ok","redis":"ok","ml":"ok"}` |
| Version | `curl -fsS https://api.<domain>/version` → git SHA + model set |
| Smoke | `E2E_BASE_URL=https://<domain> pnpm e2e -- --grep @smoke` |
| Metrics | Grafana "Service overview": 5xx, p95, breaker state |
| Logs | Search `level>=error` since deploy time |

## 6. Commands

| Task | Command |
|---|---|
| Deploy staging manually | `gh workflow run deploy.yml -f env=staging` |
| Promote to prod | Approve the `prod` environment in the workflow run (owner) |
| Run migrations manually | `pnpm --filter gateway migrate --env staging --dry-run` then without `--dry-run` |
| Deploy a specific image | `<host-cli> deploy gateway --image <registry>/codesentinel-gateway:<sha>` |
| Vercel production promotion | `vercel promote <deployment-url> --scope <team>` |
