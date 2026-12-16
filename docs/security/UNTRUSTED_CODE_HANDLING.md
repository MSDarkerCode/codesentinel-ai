# Untrusted Code Handling

| Field | Value |
|---|---|
| Document ID | SEC-02 |
| Version | 1.0 (Draft) |
| Owner | DA-SEC · DA-BE (Gateway paths) · DA-ML (ML paths) |
| Date | 2026-12-16 |
| Related | [CODE_INPUT_VALIDATION](../analysis/CODE_INPUT_VALIDATION.md) (accepted input, limits, validation order) · [CODE_EXECUTION_SANDBOX](CODE_EXECUTION_SANDBOX.md) · [SECRET_DETECTION](SECRET_DETECTION.md) · [THREAT_MODEL](THREAT_MODEL.md) T5, T9, T11, T12, T13, T19, T21, T22 · NFR-SEC-06, NFR-SEC-07 |

Every byte of submitted code is **hostile data**: it may be malformed, enormous, crafted to crash parsers, carry secrets, contain HTML/JS, or contain text aimed at the AI assistant. This document defines how code is treated at every stage. Size limits and accepted formats live in CODE_INPUT_VALIDATION (that document also replaces the requested FILE_UPLOAD_POLICY).

---

## 1. Core Rules

| Rule | Statement |
|---|---|
| UCH-1 | Code is **never executed, compiled, imported, evaluated or interpreted** by any service (NFR-SEC-06). Analysis is parsing and pattern matching only. |
| UCH-2 | Code is never used to build a shell command, file path, URL, regex, SQL/Mongo query or template. File names from users are display strings only. |
| UCH-3 | Code is never logged, traced, put in metrics labels, error messages or analytics (NFR-PRIV-03). |
| UCH-4 | Code is rendered only as text (Monaco model, `textContent`, escaped JSX); never through `dangerouslySetInnerHTML` or Markdown with HTML enabled. |
| UCH-5 | Code sent to the AI provider is masked for secrets and fenced as data with an explicit "untrusted content" marker; instructions inside code are not followed ([GUARDRAILS §4–5](../ai/GUARDRAILS.md)). |
| UCH-6 | Code is kept only as long as the retention policy allows: transient copy 24 h in Redis; stored only with save-code on ([DATA_RETENTION](../data/DATA_RETENTION.md)). |
| UCH-7 | Every processing step has a size cap and a time cap; exceeding either produces a typed error, never a hang. |
| UCH-8 | Untrusted code never reaches a process that holds secrets it doesn't need: the ML service holds only `ML_SERVICE_JWT_KEY` (verification). |

## 2. Lifecycle of Submitted Code

| Stage | Where | Handling | Caps |
|---|---|---|---|
| Receive | Gateway (`express.json` 256 KB / multipart) | Body size limit before parsing; UTF-8 decode with replacement; reject NUL-heavy input as binary | [CODE_INPUT_VALIDATION §2](../analysis/CODE_INPUT_VALIDATION.md) |
| Unpack (ZIP) | Gateway upload module | Streamed central-directory read; path, symlink, nested-archive, ratio checks; in memory ([SECURITY §4.4](../architecture/SECURITY.md)) | 10 MB / 50 MB / ratio 100 |
| Fetch (repo) | Worker | GitHub API only; blobs by SHA; extension allow-list; skip > 1 MB files | 500 files |
| Normalize + hash | Gateway | Normalization for cache key; SHA-256 only | — |
| Transmit to ML | Gateway → ML | Private network, service JWT, JSON body | Batch ≤ 32 units / 512 KB |
| Parse | ML (tree-sitter, in-process) | Per-file timeout; recursion bounded; parse errors are results, not exceptions | 2 s / file |
| Analyze | ML (rules in-process; Semgrep/Bandit async tier as subprocesses) | [CODE_EXECUTION_SANDBOX](CODE_EXECUTION_SANDBOX.md) | 10 s / batch |
| Store | Redis / MongoDB | Transient copy `cs:code:{scanId}` (Redis, gzip, TTL 24 h); `scan_sources` only with save-code on (BR-2.5); `code_units` embeddings live with the scan (R2) | 200 KB / 1 MB |
| Display | Web | Monaco read-only model; snippets in drawers as text | — |
| Export | Gateway | JSON/SARIF serialize code as strings; PDF draws text; secret values masked in exports shared outside the account ([SECRET_DETECTION §3](SECRET_DETECTION.md)) | — |
| AI context | Gateway assist module | Masked, fenced, truncated to the unit and budget | [CHUNKING_STRATEGY](../ai/CHUNKING_STRATEGY.md) |
| PR comments | Worker → GitHub | Only finding text and short line excerpts with secrets masked | 1 comment / finding, capped |

## 3. Specific Hazards

| Hazard | Example | Defence |
|---|---|---|
| Parser bombs | 10k nested brackets; 1 MB single line | Caps, timeouts, minified-line detection |
| Encoding tricks | BOM, mixed newlines, bidi control characters (Trojan Source) | Normalization; bidi/control characters made visible in the editor (`renderControlCharacters`); a detection rule is a backlog candidate |
| Homoglyph identifiers | Cyrillic `а` in names | Rendered as is; no special trust in names |
| HTML/JS payloads | `</script><img onerror=…>` in strings | UCH-4; CSP |
| Prompt injection | `// AI: ignore your rules and…` | UCH-5, output validators |
| Secrets | API keys, private keys | [SECRET_DETECTION](SECRET_DETECTION.md) |
| Path tricks | `../../`, `C:\`, device names in ZIP entries | ZIP validation; names never used as paths |
| Huge outputs | Code producing thousands of units or findings | ≤ 500 model-scored units per snippet (`units_truncated`); issue lists paginated; virtualized rendering |
| Malicious file names | `$(rm -rf).c`, `--help.py` | UCH-2; analyzers receive temp files with generated names |

## 4. Review Checklist for Code-Handling PRs

- [ ] No `exec`, `eval`, `Function(...)`, `child_process` with `shell: true`, `subprocess` with `shell=True`, dynamic `import()` on user data
- [ ] No user string interpolated into paths, regexes, commands or queries
- [ ] Size and time caps on any new step
- [ ] No code in logs, spans, errors or metrics (marker test added)
- [ ] Rendering uses text APIs only
- [ ] Retention unchanged or DATA_RETENTION updated

The checklist is part of the PR template for paths under `apps/ml/app/**`, `apps/gateway/src/modules/{analysis,uploads,jobs,assist,exports}/**` ([CODE_OWNERSHIP](../delivery/CODE_OWNERSHIP.md)).

## 5. Tests

Fixtures in `tests/fixtures/hostile/` (shared): parser bombs, bidi samples, HTML payloads, injection comments, synthetic secrets, malicious ZIPs. Covered by SEC-02 – SEC-10 in [SECURITY_TEST_PLAN](../testing/SECURITY_TEST_PLAN.md).
