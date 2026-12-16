# Code Input Validation: Accepted Input and Size Limits

| Field | Value |
|---|---|
| Document ID | CA-03 |
| Version | 1.0 (Draft) |
| Owner | DA-BE (Gateway) · DA-ML (ML) · DA-FE (client checks) |
| Date | 2026-12-16 |
| Related | [REQUEST_VALIDATION](../backend/REQUEST_VALIDATION.md) · [DATA_PREPROCESSING §2](../ml/DATA_PREPROCESSING.md) · [BUSINESS_LOGIC §1, §9](../backend/BUSINESS_LOGIC.md) · [ERROR_HANDLING §3](../architecture/ERROR_HANDLING.md) · FR-ANL-04, FR-ANL-06, FR-ANL-07, FR-ANL-10 · NFR-SEC-07 · OQ-08 |

One table of every accepted input and limit, and which layer enforces it. Limits marked † are configuration (`.env`), shared by Web (via `/config`), Gateway and ML.

---

This document is also the upload policy (FILE_UPLOAD_POLICY). How code is treated after it is accepted: [UNTRUSTED_CODE_HANDLING](../security/UNTRUSTED_CODE_HANDLING.md).

## 1. Input Channels

| Channel | Release | Entry point | Max size † | Content |
|---|---|---|---|---|
| Snippet | R1 | `POST /analyze` | 2,000 lines **and** 200 KB | One text in one language |
| Files upload | R2 | `POST /uploads` | ≤ 50 files, ≤ 10 MB total | Allow-listed source files |
| ZIP upload | R2 | `POST /uploads` | 1 archive ≤ 10 MB compressed, ≤ 50 MB uncompressed, ratio ≤ 100:1 | Allow-listed source files inside |
| Repository | R2 | `POST /jobs` | ≤ 500 files analyzed, each ≤ 1 MB | Files at a branch/commit |
| Pull request | R2 | Webhook → `pr-scan` | Changed files only, ≤ 100 files, ≤ 25 inline comments | Changed hunks + enclosing units |
| Guest snippet | R1 | `POST /analyze?guest=true` | Same as snippet; 5/day/IP | Not persisted |

---

## 2. Limits and Where They Are Enforced

| Limit | Value † | Web (client) | Gateway | ML | Error |
|---|---|---|---|---|---|
| Snippet lines | 2,000 | Counter turns red; Analyze disabled | Zod refinement → 413 | Re-checked | `PAYLOAD_TOO_LARGE` |
| Snippet bytes | 200 KB | Same | Same | Same | `PAYLOAD_TOO_LARGE` |
| JSON body | 256 KB | — | Body parser | 1 MB | `PAYLOAD_TOO_LARGE` |
| Empty input | ≥ 1 non-whitespace char | Analyze disabled | Zod | — | `VALIDATION_ERROR` |
| Upload files | ≤ 50 | Dropzone | Multipart limits | — | `TOO_MANY_FILES` |
| Upload total | ≤ 10 MB | Dropzone | Multipart limits | — | `UPLOAD_TOO_LARGE` |
| ZIP safety | No `..`/absolute paths, symlinks, nested archives; ratio ≤ 100; ≤ 50 MB expanded | — | Streaming checks | — | `ZIP_UNSAFE` (with `reason`) |
| Allowed extensions | `.c .h .cc .cpp .cxx .hpp .hh .py .js .mjs .cjs` (+ `.ts .tsx` in R2) | Dropzone hint | Filter → `skippedFiles` | — | `NO_SUPPORTED_FILES` if none |
| Per-file size | ≤ 1 MB | — | Skip with reason `FILE_TOO_LARGE` | — | (skipped) |
| Repo files | ≤ 500 after filters | — | File planner | — | Extra files skipped (`FILE_CAP`) |
| Ignored paths | `vendor/`, `node_modules/`, `dist/`, `build/`, `.git/`, `*.min.js` + user globs (≤ 20) | — | Planner | — | (skipped) |
| Encoding | UTF-8; > 1% replacement chars ⇒ skip | — | Decode | Re-checked | `BINARY_OR_ENCODING` (skipped) / `PARSE_ERROR` (snippet) |
| NUL bytes | Not allowed | — | — | Sanitizer | `PARSE_ERROR` (`NUL_BYTE`) |
| Minified lines | Lines > 2,000 chars | — | — | Sanitizer | Skipped (`MINIFIED`) / `PARSE_ERROR` (snippet) |
| Parse time | ≤ 2 s per file | — | — | tree-sitter timeout | `PARSE_ERROR` (`TIMEOUT`) |
| Parse quality | ≤ 30% error nodes | — | — | Parser | `PARSE_ERROR` with `line` |
| Units per snippet | ≤ 500 model-scored | — | — | Segmenter | `units_truncated: true` |
| CodeBERT windows | ≤ 8 per unit, ≤ 128 per request | — | — | Tokenizer | Units beyond budget unscored (`WINDOW_BUDGET`) |
| Batch to ML | ≤ 64 units / 512 KB | — | Planner | Re-checked | — |
| Language | Supported list | Picker | Enum | Detection | `UNSUPPORTED_LANGUAGE`, `LANGUAGE_AMBIGUOUS` |
| Title | ≤ 120 chars | Input maxlength | Zod | — | `VALIDATION_ERROR` |

---

## 3. Validation Order (snippet)

```
Web: non-empty, ≤ limits (instant feedback)
 → BFF: JSON ≤ 256 KB
 → Gateway: auth → rate/quota → Zod (size refinements → 413) → normalize
 → ML: limits → sanitize (BOM, CRLF, NUL, minified) → detect → parse (timeout, error ratio) → segment (unit caps)
```

Each layer re-checks the limits it relies on; the client checks are for user experience only.

---

## 4. Rules for Validators

| Rule | Detail |
|---|---|
| CI-1 | Code is opaque text: never trimmed, HTML-escaped or modified before hashing except by the documented normalizer |
| CI-2 | Error details report limits and counts, never the code itself |
| CI-3 | Skipped files are reported to the user with a reason code: `EXTENSION_NOT_ALLOWED`, `FILE_TOO_LARGE`, `BINARY_OR_ENCODING`, `MINIFIED`, `IGNORED_PATH`, `FILE_CAP`, `PARSE_ERROR` |
| CI-4 | All limits come from one config source; `/config` publishes them to the Web |
| CI-5 | Changing a limit is a config change, recorded under OQ-08, with a load test if it increases work per request |

---

## 5. Tests

| Test | Command |
|---|---|
| Boundary values for every limit in §2 (at limit passes, +1 fails with the right code) | `pnpm --filter gateway test:int -- input-limits` · `cd apps/ml && uv run pytest tests/api -k limits` |
| Malicious ZIP fixtures | `pnpm --filter gateway test:int -- zip-safety` |
| Skipped-file reasons | `pnpm --filter gateway test:int -- upload-skips` |
