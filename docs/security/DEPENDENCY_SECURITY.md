# Dependency Security

| Field | Value |
|---|---|
| Document ID | SEC-06 |
| Version | 1.0 (Draft) |
| Owner | DA-SEC · each code-owning agent for its package |
| Date | 2026-12-16 |
| Related | [DEPENDENCIES](../architecture/DEPENDENCIES.md) (pinned versions, licences) · [CI_CD_PIPELINE §2](../operations/CI_CD_PIPELINE.md) · [DOCKER_ARCHITECTURE §3](../operations/DOCKER_ARCHITECTURE.md) · T18, T26, T27 · NFR-SEC-10 |

DEPENDENCIES lists *which* packages and versions are used. This document defines how third-party code, images, models and actions are admitted, monitored and updated.

---

## 1. Scope

| Kind | Manifest / lock | Scanner |
|---|---|---|
| npm packages | `package.json`, `pnpm-lock.yaml` | `pnpm audit`, OSV-Scanner |
| Python packages | `pyproject.toml`, `uv.lock` | pip-audit, OSV-Scanner |
| Container base images | Dockerfiles (pinned by digest) | Trivy |
| GitHub Actions | Workflow files (pinned by SHA) | Renovate, actionlint |
| Pretrained models / tokenizers | Model manifest (revision hash) | Hash verification, manual review |
| Semgrep/Bandit rules | Vendored rule files with version | Review on update |

## 2. Admission Rules (new dependency)

A PR adding a dependency MUST state in its description:

| Check | Requirement |
|---|---|
| DEP-1 Need | Not achievable in < ~50 lines of own code or with an existing dependency |
| DEP-2 Health | Maintained (release or commit in the last 12 months), > 1 maintainer or widely used |
| DEP-3 Licence | On the allow-list: MIT, Apache-2.0, BSD-2/3, ISC, MPL-2.0 (file-level), Python-2.0, PSF; anything else needs owner approval ([DEPENDENCIES §6](../architecture/DEPENDENCIES.md)) |
| DEP-4 Vulnerabilities | No open high/critical advisories |
| DEP-5 Install scripts | npm packages with `postinstall` scripts need justification; pnpm `onlyBuiltDependencies` allow-list in `package.json` |
| DEP-6 Footprint | Transitive dependency count noted; prefer smaller |
| DEP-7 Pinning | Exact versions in lockfiles; ranges only in libraries we publish (none) |
| DEP-8 Remote code | No `trust_remote_code=True` without a pinned revision hash and reviewed code (DEPENDENCIES note on voyage-4-nano) |

DA-SEC reviews every PR that changes a lockfile with new top-level packages.

## 3. Monitoring and Updates

| Activity | Tool | Cadence | SLA |
|---|---|---|---|
| Vulnerability scan on PRs | `security-fast` job | Every PR | Block on high/critical |
| Full audit incl. transitive | Nightly workflow | Daily | Triage within 2 days |
| Update PRs | Renovate (grouped: minor/patch weekly, majors individually) | Weekly; security immediately | Merge security updates first |
| Image rebuild for base patches | Renovate digest updates + nightly Trivy | Weekly | Critical ≤ 7 d |
| Advisory with no fix | Assess reachability; mitigate or replace; document in DECISIONS | — | Per severity ([SECURITY §9](../architecture/SECURITY.md)) |

Fix deadlines: critical ≤ 7 days, high ≤ 30 days, medium next release, low backlog. An exception requires an entry in `security/exceptions.yaml` (advisory ID, reason, expiry ≤ 30 days), which the audit job honours until expiry.

## 4. Supply-Chain Integrity

| Control | Detail |
|---|---|
| Lockfile enforcement | `pnpm install --frozen-lockfile`, `uv sync --frozen` in CI and images |
| Registry | Default public registries only; no git URL dependencies |
| SBOM | Syft SBOM (SPDX JSON) for every image, attached to releases |
| Provenance | Build provenance attestations (`actions/attest-build-provenance`) for pushed images |
| Model artefacts | Hash manifest verified at image build and service boot (MODEL_REGISTRY §5) |
| Typosquatting | Renovate + review; names checked against intended package page |

## 5. Commands

| Task | Command |
|---|---|
| Audit Node | `pnpm audit --audit-level high` |
| Audit Python | `cd apps/ml && uv run pip-audit` |
| OSV scan all lockfiles | `osv-scanner scan -r .` |
| Licence report | `pnpm licenses list --prod` · `cd apps/ml && uv run pip-licenses --from=mixed --format=markdown` |
| SBOM | `syft codesentinel-gateway:local -o spdx-json > sbom-gateway.json` |
| Why is a package here | `pnpm why <pkg>` · `uv tree --invert <pkg>` |
