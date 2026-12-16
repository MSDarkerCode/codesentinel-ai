# Secret Detection

| Field | Value |
|---|---|
| Document ID | SEC-05 |
| Version | 1.0 (Draft) |
| Owner | DA-SEC · DA-AI (masking) · DA-ML (findings) |
| Date | 2026-12-16 |
| Related | [GUARDRAILS §4.2, O-7](../ai/GUARDRAILS.md) (AI masking behaviour) · [VULNERABILITY_DETECTION](../analysis/VULNERABILITY_DETECTION.md) (`*.hardcoded-secret` rules) · [LOGGING_MONITORING §3.4](../architecture/LOGGING_MONITORING.md) (redaction) · [SECURITY §7](../architecture/SECURITY.md) · T9, T22 · NFR-SEC-08 |

Secrets show up in two very different places: **in user code** (a finding and a privacy hazard) and **in our own repository, images and telemetry** (a security incident). One detector catalogue serves both.

---

## 1. Detector Catalogue

Defined once in `packages/rules/secrets.yaml` (patterns + entropy settings), loaded by the Gateway (TS) and the ML service (Python). Changes need DA-SEC review.

| ID | Family | Pattern (summary) | Confidence |
|---|---|---|---|
| SD-01 | AWS access key ID | `AKIA` / `ASIA` + 16 uppercase alphanumerics | High |
| SD-02 | AWS secret key | 40-char base64-ish near `aws_secret` | Medium |
| SD-03 | Google API key | `AIza` + 35 chars | High |
| SD-04 | GitHub token | `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_`, `github_pat_` prefixes | High |
| SD-05 | Slack token | `xox[abprs]-` | High |
| SD-06 | Private key block | `-----BEGIN (RSA\|EC\|OPENSSH\|DSA\|PGP)? ?PRIVATE KEY-----` | High |
| SD-07 | JWT | Three base64url segments, header decodes to JSON with `alg` | Medium |
| SD-08 | Connection strings | `mongodb(+srv)?://user:pass@`, `postgres://…:…@`, Azure `AccountKey=` | High |
| SD-09 | Bearer / basic auth | `Authorization: Bearer <token>` literals | Medium |
| SD-10 | Generic assignment | Name matches `(pass(word)?\|secret\|token\|api[_-]?key\|private[_-]?key)` and literal ≥ 16 chars with Shannon entropy ≥ 3.5 bits/char | Low–Medium |

Exclusions: obvious placeholders (`xxx`, `changeme`, `<…>`, `${…}`, `os.environ[...]`), test fixtures marked `# cs:allow-secret-fixture` in our own repo only.

## 2. In User Code

| Use | Behaviour |
|---|---|
| Findings | SD-10 and high-confidence families produce `information-exposure` findings (CWE-798) via `*.hardcoded-secret` rules; severity medium. Out of scope: full repository secret scanning, history scanning, live validity checks ([CODE_ANALYSIS_SPECIFICATION](../analysis/CODE_ANALYSIS_SPECIFICATION.md)). |
| AI calls | All detectors run on code and chat text before any provider call; values replaced with `<SECRET_MASKED_n>` (consistent per request); UI notice. Output re-scanned (O-7). Behaviour in GUARDRAILS §4.2. |
| Display to the owner | The user's own editor shows their code unchanged (it is theirs). |
| Shared outputs | PR comments, SARIF uploaded to GitHub, PDF exports: secret literals replaced with `****` + last 4 chars. JSON export (private download) keeps code unchanged. |
| Logs, traces, analytics | Code never enters telemetry (UCH-3); detectors also run in the log redaction hook as a second line of defence. |
| Storage | No special treatment beyond code retention rules; findings store line/column, not the secret value. |

Users are never told a secret is "valid" or "invalid"; we do not call third-party APIs to test keys.

## 3. In Our Own Repo, Images and Pipelines

| Control | Tool | When | Action on hit |
|---|---|---|---|
| Pre-commit (optional, recommended) | `gitleaks protect --staged` | Commit | Block commit |
| CI | Gitleaks on PR diff + full history nightly | Every push | Fail `security-fast`; treat as leaked |
| GitHub secret scanning + push protection | GitHub | Push | Block / alert owner |
| Images | Trivy `--scanners secret` | Build | Fail `build` |
| Logs | Redaction hook + weekly sampled log scan for detector hits | Weekly | Incident if hit |

Any real secret found in git history, an image or logs is **compromised**: rotate per [ENVIRONMENT_CONFIGURATION §5](../operations/ENVIRONMENT_CONFIGURATION.md) and follow [FAILURE_HANDLING RB-06](../operations/FAILURE_HANDLING.md).

## 4. Configuration

`.gitleaks.toml` extends the default rules with SD-01 – SD-10 and allow-lists `tests/fixtures/hostile/secrets/**` (synthetic values only, generated with obviously fake prefixes like `AKIAFAKE…`).

## 5. Tests

| ID | Test | Pass |
|---|---|---|
| SDT-1 | Detector catalogue fixtures (positive/negative per family) in TS and Python | Same results in both runtimes |
| SDT-2 | AI masking: synthetic secrets in code and chat | 100% masked, 0 echoed (GUARDRAILS §9) |
| SDT-3 | PR comment and SARIF renderers mask values | No full secret in output |
| SDT-4 | Log marker test with secrets | Absent from logs |
| SDT-5 | Gitleaks catches a planted fake key in a test branch | CI fails |

Commands: `pnpm --filter @cs/rules test -- secrets` · `cd apps/ml && uv run pytest tests/unit -k secrets` · `gitleaks detect --source . --config .gitleaks.toml`.
