# Security: CodeSentinel AI

| Field | Value |
|---|---|
| Document ID | ARCH-08 |
| Version | 1.0 (Draft) |
| Owner | Manav Sharma |
| Date | 2026-12-16 |
| Related | [AUTHENTICATION](AUTHENTICATION.md) · [DATA_FLOW](DATA_FLOW.md) · [ERROR_HANDLING](ERROR_HANDLING.md) · NFR-SEC-01–13, NFR-PRIV-01–06 |

---

## 1. Security Objectives

| # | Objective | Measure |
|---|---|---|
| SO-1 | Users' code is never exposed to other users, admins or third parties without consent | 0 cross-tenant reads in tests; no code in logs |
| SO-2 | The platform cannot be used to run untrusted code | No execution paths exist (architecture review) |
| SO-3 | Identity and tokens are protected | OAuth best practices; short-lived tokens; rotation |
| SO-4 | Abuse cannot exhaust free-tier resources | Rate limits, quotas, upload limits |
| SO-5 | Known vulnerabilities do not ship | 0 high/critical findings at release (SM-16) |

---

## 2. Security Policies

| ID | Policy |
|---|---|
| SP-01 | **No execution:** user code is only read, parsed and tokenized. No `eval`, `exec`, `compile`, `import` or subprocess that interprets user input. Semgrep/Bandit run on temp files with timeouts and no network, as analyzers only |
| SP-02 | **Least privilege:** each service gets the minimum credentials (separate DB users, Redis ACL users where supported, scoped GitHub permissions) |
| SP-03 | **Deny by default:** routes require auth unless explicitly marked guest; CORS allows only the Web origin; ML has no public ingress |
| SP-04 | **Minimize data:** basic OAuth scopes; code stored only with opt-in; analytics use hashed IDs |
| SP-05 | **Secrets never in code:** environment-injected only; secret scanning in CI; rotate on suspicion |
| SP-06 | **Validate everything at the edge:** schemas on every input; reject unknown fields |
| SP-07 | **Encrypt in transit everywhere;** rely on provider encryption at rest |
| SP-08 | **Log for security, not for content:** auth events and admin actions logged; code and PII never logged |
| SP-09 | **Patch quickly:** critical CVEs fixed within 7 days, high within 30 days |
| SP-10 | **Honest scope:** the tool does not claim to guarantee security (C-BUS-08) |

---

## 3. Threat Model (summary)

The threat register is maintained in [THREAT_MODEL](../security/THREAT_MODEL.md) (assets D1–D7, trust boundaries B1–B8, threats T1–T32 with likelihood, impact, controls, residual risk and the test that verifies each). IDs T1–T20 are unchanged from the original STRIDE table that stood here.

Highest residual risks: T12 ML resource exhaustion, T14 guest bots, T15 Redis memory, T18 supply chain, T19 analyzer exploit, T21 prompt injection.

---

## 4. Application Security Controls

### 4.1 Input validation

| Input | Validation |
|---|---|
| JSON bodies | Zod (Gateway), Pydantic (ML); `strict()` objects; max lengths |
| Code | UTF-8 decode (invalid → `VALIDATION_ERROR`); ≤ 2,000 lines / 200 KB; NUL bytes rejected |
| IDs | Prefix + 24-hex check before DB use |
| Query params | Enums and ranges; `limit` ≤ 100 |
| Uploads | Count, size, extension allow-list (`.c .h .cpp .cc .hpp .py .js .mjs .cjs`), ZIP checks (§4.4) |
| Webhooks | Raw-body signature first, then JSON parse and schema |

### 4.2 Output encoding and headers

| Header | Value |
|---|---|
| `Content-Security-Policy` (Web) | `default-src 'self'; script-src 'self' 'nonce-{n}'; style-src 'self' 'unsafe-inline'; img-src 'self' https://lh3.googleusercontent.com data:; connect-src 'self' https://api.<domain>; worker-src 'self' blob:; frame-ancestors 'none'; base-uri 'self'; form-action 'self' https://accounts.google.com` (Monaco workers need `blob:`) |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` |
| `X-Content-Type-Options` | `nosniff` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` (`no-referrer` on SSE) |
| `Permissions-Policy` | `camera=(), microphone=(), geolocation=()` |
| Gateway CSP | `default-src 'none'; frame-ancestors 'none'` (API only) |

### 4.3 CORS

Gateway allows `Origin: https://<domain>` only, for: SSE (`GET`), uploads (`POST`, `OPTIONS`). Credentials are not used on these routes (tokens are explicit). All other Gateway routes are server-to-server and do not need CORS.

### 4.4 ZIP handling

1. Reject if the uploaded size exceeds `UPLOAD_MAX_ZIP_BYTES`.
2. Read the central directory with `yauzl` (lazy entries).
3. For each entry: reject absolute paths, `..` segments, symlinks (external attributes), nested archives (`.zip`, `.tar`, `.gz`, `.7z`, `.rar`).
4. Track the running uncompressed total; abort if it exceeds `UPLOAD_MAX_UNZIPPED_BYTES` or the ratio exceeds `ZIP_MAX_RATIO`, **measured while streaming, not from headers**.
5. Keep allow-listed extensions only; decode as UTF-8 (skip binary).
6. Contents stay in memory (or an `os.tmpdir()` subfolder deleted in `finally`).

### 4.5 Analyzer sandboxing (ML container)

Full specification: [CODE_EXECUTION_SANDBOX](../security/CODE_EXECUTION_SANDBOX.md) (user code is never executed; controls SB-1 – SB-11). Summary:

| Control | Setting |
|---|---|
| User | Non-root UID |
| Filesystem | Read-only root; writable `/tmp` (tmpfs) only |
| Network | Egress denied where the host supports it; the service needs none at runtime |
| Subprocesses | Only Semgrep / Bandit binaries, fixed arguments, `timeout`, no shell (`shell=False`) |
| Resource limits | Per-request parse timeout (2 s / file), Semgrep timeout (10 s / batch), container memory limit |
| tree-sitter | In-process; inputs capped by size |

### 4.6 Authentication and session security

See [AUTHENTICATION](AUTHENTICATION.md). Highlights: PKCE + state + nonce, HttpOnly cookies, 5 min Gateway JWTs, denylist, key rotation.

### 4.7 Rate limiting and abuse

Tiers, quotas, IP blocks and responses: [RATE_LIMITING](../security/RATE_LIMITING.md) (authoritative). Guest analysis cannot trigger uploads, repo scans, explanations or search.

---

## 5. Data Protection

| Control | Implementation |
|---|---|
| In transit | TLS 1.2+ for all external and DB/Redis connections; HSTS |
| At rest | Provider-managed encryption (Atlas, Redis provider, host volumes) |
| Field-level | Better Auth encrypts JWT private keys; OAuth tokens in `account` are minimal |
| Code retention | Opt-in persistence; 24 h transient copy for viewing ([ADR-0014](ADR/0014-source-code-retention.md)) |
| Deletion | Scan deletion and account purge (DATA_FLOW §9) |
| Backups | Atlas snapshots (tier-dependent) or weekly `mongodump` encrypted with `age`, 4 copies (28 days); deleted users' data ages out of backups within 28 days (stated in the privacy notice); procedure in [BACKUP_AND_RECOVERY](../operations/BACKUP_AND_RECOVERY.md) |
| Analytics | Hashed user IDs with a secret salt; no PII; 180-day TTL |
| Privacy notice | Published page: what is stored, why, retention, deletion, third parties (NFR-PRIV-05); requirements in [PRIVACY_POLICY_REQUIREMENTS](../security/PRIVACY_POLICY_REQUIREMENTS.md) |

---

## 6. Infrastructure Security

| Area | Control |
|---|---|
| Network | Worker has no public listener. **Hosted ML (lite profile on Render free) is a public endpoint**, because free web services cannot receive private-network traffic (ADR-0021). Compensating controls: service JWT on every `/v1` route (short-lived; `aud` and `iss` checked); only `/healthz` and `/readyz` unauthenticated; request-size and rate limits at the ML edge; the ML URL is never exposed to browsers or the Web. Locally (Docker Compose) ML stays on the `internal` network |
| Database | Atlas IP access list = host egress IPs (where stable) plus TLS and SCRAM; separate DB users per service |
| Redis | TLS; ACL user with command restrictions (`-flushall -flushdb -config -debug`) where the provider supports it |
| Containers | Minimal base images (`node:26-slim`, `python:3.13-slim`); non-root; no build tools in runtime layer; Trivy scan in CI |
| Admin access | Provider consoles protected with MFA; no shared accounts |
| DNS / TLS | Managed certificates; CAA record if a custom domain is used |

---

## 7. Secrets Management

| Secret | Location | Access |
|---|---|---|
| `BETTER_AUTH_SECRET`, Google OAuth secret | Vercel env (prod/preview separated) | Web |
| `MONGODB_URI` (per-service users) | Vercel env / host secrets | Web, Gateway |
| `REDIS_URL` | Vercel env / host secrets | Web, Gateway |
| `ML_SERVICE_JWT_KEY` | Host secrets | Gateway, ML |
| `STREAM_TOKEN_KEY`, `UPLOAD_TOKEN_KEY`, `INTERNAL_HMAC_KEY` | Vercel env + host secrets | Web, Gateway |
| GitHub App private key, webhook secret | Host secrets | Gateway |
| Analytics salt | Host secrets | Gateway |

Rules: `.env` is git-ignored; `.env.example` has placeholders only; Gitleaks runs on every push ([SECRET_DETECTION §3](../security/SECRET_DETECTION.md)); secrets are never printed in CI logs; rotation per [AUTHENTICATION §5.3](AUTHENTICATION.md) and the order in [ENVIRONMENT_CONFIGURATION §5](../operations/ENVIRONMENT_CONFIGURATION.md).

---

## 8. Secure Development Lifecycle

| Stage | Activity | Tool |
|---|---|---|
| Design | Threat model updated for every new external input or integration | This document |
| Code | Lint rules for unsafe patterns; ownership-filter checklist | ESLint, Ruff, Bandit (on our Python) |
| Review | PR template with a security checklist (auth, validation, logging, ownership) | GitHub |
| CI | Dependency audit, secret scan, image scan, SAST on own code | `pnpm audit`, pip-audit, Gitleaks, Trivy, Semgrep (own code) |
| Pre-release | OWASP ZAP baseline against staging; auth test checklist | ZAP, Playwright |
| Operate | Alerts on auth failures spike, 5xx spike, DLQ growth | LOGGING_MONITORING |
| Dogfooding | CodeSentinel scans its own Python code | Self |

### PR security checklist (template)

- [ ] New inputs validated by schema; size limits set
- [ ] Queries include `userId` (or are admin/maintenance and reviewed)
- [ ] No code, tokens or PII in logs, errors or traces
- [ ] New secrets added to secret stores and `.env.example` placeholders
- [ ] New outbound calls have timeouts and error handling
- [ ] Threat model updated if a new boundary was crossed

---

## 9. Vulnerability Management and Incident Response

| Item | Policy |
|---|---|
| Reporting | GitHub private vulnerability reporting, described in `SECURITY.md` in the repo root (no email); acknowledge within 72 h |
| Severity | CVSS-based: critical (fix ≤ 7 d), high (≤ 30 d), medium (next release), low (backlog) |
| Dependencies | Renovate PRs; security updates merged first ([DEPENDENCY_SECURITY](../security/DEPENDENCY_SECURITY.md)) |
| Runbooks | [FAILURE_HANDLING](../operations/FAILURE_HANDLING.md) (RB-06 leaked secret) |
| Incident steps | 1) Contain (disable feature flag / rotate secret / block IP) → 2) Assess scope from logs and audit → 3) Fix and deploy → 4) Notify affected users if personal data or code was exposed → 5) Write a post-incident note |
| Kill switches | Flags `guestMode`, `uploads`, `repoScan`, `prBot`, `semanticSearch` can be turned off without redeploying code |

---

## 10. Compliance Notes

- Non-commercial portfolio project; no certifications claimed (OOS-07).
- Personal data handling follows minimization and deletion principles consistent with India's DPDP Act, 2023 (C-BUS-06). This is not legal advice; obligations are to be checked before public launch (OQ-17).
- Third-party licences for models, datasets and rules are recorded in `THIRD_PARTY_NOTICES` ([DEPENDENCIES §6](DEPENDENCIES.md)).
