# Threat Model: Security Risks and Mitigations

| Field | Value |
|---|---|
| Document ID | SEC-01 |
| Version | 1.0 (Draft) |
| Owner | DA-SEC · Manav Sharma (risk acceptance) |
| Date | 2026-12-16 |
| Method | STRIDE per data-flow element + abuse cases; reviewed each milestone and whenever a new input, integration or trust boundary is added |
| Related | [SECURITY](../architecture/SECURITY.md) (controls) · [SECURITY_TEST_PLAN](../testing/SECURITY_TEST_PLAN.md) (verification) · [DATA_FLOW](../architecture/DATA_FLOW.md) · [GUARDRAILS](../ai/GUARDRAILS.md) |

This is the authoritative threat register. [SECURITY §3](../architecture/SECURITY.md) keeps a one-line summary and points here. Threat IDs T1–T20 are unchanged from the original STRIDE table; T21+ are additions.

---

## 1. Assets

| ID | Asset | Sensitivity | Where |
|---|---|---|---|
| D1 | Secrets and tokens (JWT keys, service keys, GitHub App key, OAuth secrets) | Critical | Secret stores, process memory |
| D2 | Identity (email, name, Google ID, sessions) | High | MongoDB, Redis |
| D3 | User code (snippets, uploads, repo files, stored code) | High | Transit, transient `code_units` (24 h), opt-in storage |
| D4 | Results (findings, risk, feedback, history) | Medium | MongoDB |
| D5 | Compute and spend (ML CPU, AI budget) | Medium | Hosts, AI provider |
| D6 | Model sets and rule packs | Medium (integrity) | Model store, images |
| D7 | Audit logs | Medium (integrity) | MongoDB |

## 2. Trust Boundaries

| ID | Boundary | Crosses it |
|---|---|---|
| B1 | Browser ↔ Web (Vercel) | Cookies, BFF requests |
| B2 | Web/Browser ↔ Gateway | JWT, scoped tokens (stream/upload) |
| B3 | Gateway ↔ ML (private network) | Service JWT, user code |
| B4 | Gateway ↔ MongoDB / Redis | DB credentials, data |
| B5 | GitHub ↔ Gateway | Webhooks (HMAC), API calls with installation tokens |
| B6 | Gateway ↔ AI provider | Masked code excerpts, prompts |
| B7 | ML ↔ analyzer subprocesses | Untrusted code as data |
| B8 | CI ↔ registries/hosts | Build credentials, images |

**Untrusted inputs:** all submitted code and file names, ZIP structures, repo contents and refs, webhook payloads, query/body parameters, AI model output, retrieved KB text, third-party packages. See [UNTRUSTED_CODE_HANDLING](UNTRUSTED_CODE_HANDLING.md).

## 3. Threat Register

Likelihood (L) and impact (I): 1 low – 3 high. Risk = L × I before controls; Residual after controls.

| ID | STRIDE | Element | Threat | L | I | Controls | Residual | Verified by |
|---|---|---|---|---|---|---|---|---|
| T1 | S | Gateway | Forged or replayed JWT | 2 | 3 | EdDSA via JWKS, `iss`/`aud`/`exp`, alg allow-list, 30 s skew | Low | AUTH-11–16 |
| T2 | S | Webhooks | Fake GitHub events | 2 | 2 | HMAC-SHA256, constant-time compare, delivery dedupe | Low | SEC-11, AUTH-25 |
| T3 | S | ML | Caller bypasses Gateway | 1 | 3 | Private network, service JWT | Low | AUTH-24 |
| T4 | T | Results | Client alters thresholds/scores | 2 | 2 | Server recomputes; client values ignored | Low | API-05 |
| T5 | T | Uploads | ZIP slip | 2 | 3 | Entry path validation, in-memory extraction | Low | SEC-04 |
| T6 | R | Admin | Admin denies an action | 1 | 2 | Append-only `audit_logs` with request ID ([AUDIT_LOGGING](AUDIT_LOGGING.md)) | Low | API-16 |
| T7 | I | Scans | IDOR on resource IDs | 3 | 3 | Ownership filter in every query, 404 semantics, lint rule | Low | AUTH-30, SEC-01 |
| T8 | I | Search | Similar-code search leaks other users' code | 2 | 3 | Vector filter on `userId`, tests | Low | AUTH-35 |
| T9 | I | Logs/traces | Code or tokens in telemetry | 2 | 3 | Redaction, no bodies in spans, marker tests | Low–Med | SEC-09 |
| T10 | I | Stream token | Token leaks via URL | 2 | 1 | 60 s single-use, job-bound, `no-referrer`, redaction | Low | AUTH-19–23, SEC-18 |
| T11 | I/E | Web | XSS from code or AI text | 2 | 3 | Text rendering only, React escaping, sanitizer for AI Markdown, strict CSP | Low | SEC-02, SEC-03 |
| T12 | D | ML | Pathological inputs exhaust CPU/memory | 3 | 2 | Size limits, parse timeouts, batch caps, breaker, concurrency limits | Med | SEC-06 |
| T13 | D | Uploads | Zip bomb | 2 | 2 | Streaming size/ratio checks | Low | SEC-05 |
| T14 | D | Guest | Bots burn compute | 3 | 2 | Per-IP limits, IP blocks, optional bot check (OQ-15) | Med | SEC-12 |
| T15 | D | Redis | Memory exhaustion (`noeviction`) | 2 | 3 | TTL on all non-queue keys, shedding at 80/90%, alert | Med | SEC-13 |
| T16 | D | Rules | ReDoS | 2 | 2 | Linear-time patterns, per-line bounds | Low | SEC-07 |
| T17 | E | Admin | Role forgery | 1 | 3 | Role from signed claims only; server checks | Low | AUTH-16, SEC-15 |
| T18 | E | Supply chain | Malicious dependency or model | 2 | 3 | Lockfiles, audits, pinned revisions, review of `trust_remote_code`, SBOMs ([DEPENDENCY_SECURITY](DEPENDENCY_SECURITY.md)) | Med | SEC-S2, SEC-S3 |
| T19 | E | Analyzers | Crafted code exploits parser or analyzer | 1 | 3 | No execution; subprocess sandbox ([CODE_EXECUTION_SANDBOX](CODE_EXECUTION_SANDBOX.md)) | Med | SEC-08 |
| T20 | I | Corpus | Corpus shows non-permitted code | 1 | 2 | Licence-permitted data only ([DATASET_LICENSES](../ml/DATASET_LICENSES.md)) | Low | Licence review |
| T21 | T/E | AI | Prompt injection in code comments or retrieved text steers the assistant | 3 | 2 | Code wrapped as data, tool allow-list, output validators O-1 – O-12, no autonomous writes ([GUARDRAILS](../ai/GUARDRAILS.md)) | Med | SEC-14, EV-INJ |
| T22 | I | AI / logs / exports | Secrets inside submitted code sent to the AI provider or stored | 3 | 3 | Secret masking before AI calls, warning to user, never logged ([SECRET_DETECTION](SECRET_DETECTION.md)) | Low–Med | SEC-10 |
| T23 | S/T | BFF | CSRF on cookie-authenticated BFF routes | 2 | 2 | `SameSite=Lax`, Origin check on unsafe methods, JSON-only bodies | Low | SEC-16 |
| T24 | I | Repo scan | SSRF or path tricks through repo/ref parameters | 1 | 2 | Strict ID validation; Octokit to the GitHub API host only; no user URLs fetched | Low | SEC-19 |
| T25 | I | Analysis cache | `cached` flag reveals that identical code was analyzed by someone in the last 7 days | 2 | 1 | Reveals no identity or content; documented in privacy notice | Low (accepted) | — |
| T26 | E | CI | Workflow injection or stolen CI token pushes a malicious image | 1 | 3 | Pinned actions, least-privilege `permissions`, no `pull_request_target`, prod deploy needs owner approval ([CI_CD_PIPELINE §3](../operations/CI_CD_PIPELINE.md)) | Low | Review |
| T27 | T | Models | Tampered model bundle | 1 | 3 | Hash manifest verified at build and boot; images immutable | Low | MLT-10 |
| T28 | I | Backups | Backup archive leaks | 1 | 3 | `age` encryption, owner-only key, 28-day rotation ([BACKUP_AND_RECOVERY](../operations/BACKUP_AND_RECOVERY.md)) | Low | Review |
| T29 | I | Auth | Account enumeration via sign-in or errors | 1 | 1 | Google OAuth only; uniform errors | Low | AUTH-05 |
| T30 | D/I | Account | Session theft (stolen cookie) | 1 | 3 | `HttpOnly`, `Secure`, 7-day idle expiry, sign-out deletes server session | Low | AUTH-01, AUTH-08 |
| T31 | E | Admin | Admin abuses access to read user code | 1 | 3 | No admin route returns user code; every admin write audited | Low | AUTH-33 |
| T32 | D | AI | Spend exhaustion | 2 | 2 | Per-user and global budget caps, deterministic fallback | Low | UT-AI-04 |

## 4. Abuse Cases

| ID | As an attacker I want to… | Threats | Primary controls |
|---|---|---|---|
| AB-1 | read another user's findings | T7, T8, T31 | Ownership filters, authz matrix |
| AB-2 | run my own code on the server | T19 | No code execution anywhere ([CODE_EXECUTION_SANDBOX](CODE_EXECUTION_SANDBOX.md)) |
| AB-3 | make the service slow or expensive | T12–T15, T32 | Limits, quotas, budgets, breaker |
| AB-4 | trick the AI into leaking data or suggesting malicious fixes | T21, T22 | Guardrails, masking, human applies fixes |
| AB-5 | get admin | T1, T17, T26 | Signed claims, CI controls |
| AB-6 | trigger scans of repos I don't own | T2, T24 | HMAC, installation-scoped tokens |

## 5. Accepted Risks

| Risk | Reason | Revisit |
|---|---|---|
| Single region, no on-call | Portfolio scope (C-OPS-01) | Before any paid tier |
| No bot check for guests at launch | OQ-15 open; limits first | If `RateLimitSpike` recurs |
| T25 cache membership signal | Low value to attacker | If cache becomes cross-tenant for private repos |

## 6. Review Procedure

1. On each PR touching a trust boundary (auth, uploads, webhooks, AI, CI), DA-SEC checks whether a threat row changes.
2. Each milestone: walk the register, update L/I/Residual, add rows for new features; record in CHANGELOG.
3. Any new threat with residual Med or higher needs a test ID in [SECURITY_TEST_PLAN](../testing/SECURITY_TEST_PLAN.md) and an owner decision.
