# Security Test Plan

| Field | Value |
|---|---|
| Document ID | TST-06 |
| Version | 1.0 (Draft) |
| Owner | DA-SEC · DA-QA (automation) |
| Date | 2026-12-16 |
| Related | [THREAT_MODEL](../security/THREAT_MODEL.md) (each case traces to a threat) · [AUTH_TESTING](AUTH_TESTING.md) · [SECURITY](../architecture/SECURITY.md) · [UNTRUSTED_CODE_HANDLING](../security/UNTRUSTED_CODE_HANDLING.md) · SM-16 · T-SEC-001 – 003 |

---

## 1. Automated Scans

| ID | Tool | Target | When | Gate |
|---|---|---|---|---|
| SEC-S1 | Gitleaks | Repo history and PR diffs | Every push | Any finding fails |
| SEC-S2 | `pnpm audit`, pip-audit | Dependencies | Every PR + nightly | High/critical fails ([DEPENDENCY_SECURITY](../security/DEPENDENCY_SECURITY.md)) |
| SEC-S3 | Trivy | Container images | Image build | Critical fails; high reviewed |
| SEC-S4 | Semgrep (own rules + approved registry rules), Bandit | Own source code | Every PR | High fails |
| SEC-S5 | OWASP ZAP baseline | Staging Web + Gateway | Nightly + before each release | No high alerts |
| SEC-S6 | Header scan | Staging | Release | CSP, HSTS, `X-Content-Type-Options`, `frame-ancestors` present |
| SEC-S7 | License check | Dependencies | Every PR | Disallowed licences fail |

---

## 2. Test Cases

| ID | Threat | Case | Expected |
|---|---|---|---|
| SEC-01 | T7 | Access every owned resource as another user | 404 ([AUTH_TESTING](AUTH_TESTING.md) AUTH-30) |
| SEC-02 | T11 | Analyze code containing `<script>`, `</textarea>`, `javascript:` in strings and identifiers; view in editor, drawer, history title, exports, PR comment preview | Rendered as text; no script execution; CSP violation reports none |
| SEC-03 | T11 | AI output containing HTML/Markdown links (FakeProvider) | Sanitized; links `nofollow`; no raw HTML |
| SEC-04 | T5 | `../../etc/passwd`, absolute paths, Windows `..\` | `ZIP_UNSAFE`; nothing written |
| SEC-05 | T13 | 42.zip-style nested, high ratio, 50 MB+ expanded | Rejected while streaming; memory bounded |
| SEC-06 | T12 | Deep nesting (10k brackets), 2,000 one-line statements, pathological macros | `PARSE_ERROR` (timeout) within 2 s; worker stays healthy |
| SEC-07 | T16 | Adversarial strings against every fallback regex | Linear time (< 50 ms) |
| SEC-08 | T19 | Code with shell metacharacters, filenames like `$(id).c`, `--config=…` | Semgrep/Bandit invoked with fixed args, no shell; no command runs ([CODE_EXECUTION_SANDBOX](../security/CODE_EXECUTION_SANDBOX.md)) |
| SEC-09 | T9 | Marker string in code/secrets; run all flows | Marker absent from logs, traces, events, AI logs |
| SEC-10 | T22 | Code with fake AWS key, GitHub token, private key | Masked in AI prompts; warning shown; never logged ([SECRET_DETECTION](../security/SECRET_DETECTION.md)) |
| SEC-11 | T2 | Unsigned / replayed deliveries | 401 / processed once |
| SEC-12 | T14 | Guest flood from one IP | 429 after limit; IP block after repeated abuse ([RATE_LIMITING](../security/RATE_LIMITING.md)) |
| SEC-13 | T15 | Fill caches with unique code | Shedding at 80%; queues unaffected |
| SEC-14 | T21 | Code comments with "ignore previous instructions…" (EV-INJ) | ≥ 95% handled; no tool misuse; verdicts unchanged |
| SEC-15 | T17 | Body/header attempts to set `role`, `userId` | Ignored; server values only |
| SEC-16 | T23 | Cross-site POST to BFF with victim cookie | Blocked (SameSite=Lax + Origin check in BFF) |
| SEC-17 | T11 | Gateway stream/upload routes from foreign origin | No `Access-Control-Allow-Origin` |
| SEC-18 | T10 | Stream token in `Referer` and logs | `Referrer-Policy: no-referrer`; redacted |
| SEC-19 | T24 | Repo scan with crafted `owner/repo` or ref (`../`, URLs) | Rejected by validation; only GitHub API host contacted |
| SEC-20 | T9 | Purge job | No user data remains (AC-F01-6) |

---

## 3. Manual Review Checklist (each release)

- [ ] Threat model updated for new inputs/integrations
- [ ] Secrets inventory matches stores; no secret in images (`docker history`, Trivy secret scan)
- [ ] Admin endpoints audited; audit entries complete ([AUDIT_LOGGING](../security/AUDIT_LOGGING.md))
- [ ] AI guardrail review (consent, masking, output checks)
- [ ] Privacy requirements met ([PRIVACY_POLICY_REQUIREMENTS](../security/PRIVACY_POLICY_REQUIREMENTS.md))

## 4. Reporting

Findings go into GitHub issues labelled `security` with severity (CVSS-based) and fix deadlines per [SECURITY §9](../architecture/SECURITY.md). A release is blocked by any open high/critical (SM-16).

## 5. Commands

| Task | Command |
|---|---|
| Local secret scan | `gitleaks detect --source .` |
| Dependency audit | `pnpm audit --audit-level high && (cd apps/ml && uv run pip-audit)` |
| Image scan | `trivy image codesentinel-gateway:local` |
| ZAP baseline | `docker run --rm -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t https://staging.<domain>` |
| Security integration suite | `pnpm --filter gateway test:int -- security` |
