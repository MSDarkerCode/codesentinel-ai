## Handoff: T-CON-001 OpenAPI contracts package: gateway.yaml, ml.yaml, error envelope, TS codegen, contract-test harness
- **From:** DA-BE (session 2026-12-17) → **To:** DA-BE (T-GW-001, T-GW-002, T-GW-004+), DA-ML (T-MLS-001, T-MLS-005), DA-FE (T-WEB-004), DA-INFRA (T-INF-004), DA-QA (T-QA-002), DA-LEAD (doc proposals)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-CON-001-openapi-contracts-package-gateway-yaml-m

### What was done
Scope is the **foundation** the owner approved (2026-12-17), not the full API_CONTRACTS §10 inventory. Everything else is added contract-first by later tasks (list under Next steps).
- `packages/contracts/gateway.yaml` (OpenAPI 3.1, camelCase):
  - Server `{origin}/api/v1`, `bearerJwt` security and `streamToken` (query `st`).
  - Shared parameters: `X-Request-Id`, `Idempotency-Key`, `limit`, `cursor`.
  - Rate-limit and `Retry-After` headers.
  - Error responses 400/401/403/404/429/500/503, each with an example.
  - Error envelope: `ErrorCode` holds the 32 codes of ERROR_HANDLING §3.1–3.2.
  - Shared schemas: `Language`, `Severity`, `Policy`, `ScanId`, `ScanSummary`, `IssueCounts`, `Preferences`.
  - Endpoints: `GET /me`, `GET /config`, and `/healthz`, `/readyz`, `/version` (these three at the server root, no auth).
- `packages/contracts/ml.yaml` (OpenAPI 3.1, snake_case):
  - `serviceJwt` security; `/healthz`, `/readyz`, `GET /v1/models`, `POST /v1/analyze`.
  - Analyze response follows INFERENCE_PIPELINE §7, MODEL_SERVING §3.1 and MODEL_OUTPUT_SCHEMA (CA-08) §2–4.
  - Findings are a `oneOf` of `RuleFinding` and `EnsembleFinding`, discriminated on `source`.
  - `ErrorCode` is a 10-code subset of the Gateway catalogue.
- `packages/contracts/src/harness.ts` (exported as `contracts/harness`):
  - `validateResponse` (operation + status + body; ignores media-type parameters; a response documented without content must have an empty body)
  - `validateSchema`, `validateExample`, `responseExamples`, `requestExamples`, `loadContract`
  - Built on Ajv 2020 + ajv-formats.
- `packages/contracts/src/generated/{gateway,ml}.ts`: openapi-typescript output, then Prettier; re-exported from `contracts` as `Gateway*` / `Ml*` types.
- `packages/contracts/package.json` scripts:
  - `build` (codegen)
  - `check:generated` (codegen + `git diff --exit-code`)
  - `lint` (ESLint + Redocly `recommended-strict` via `redocly.lint.yaml`; probe endpoints' missing 4xx ignored in `.redocly.lint-ignore.yaml`)
  - `typecheck`, `test`
- Tests in `packages/contracts/test/`:
  - `harness.test.ts`: acceptance "harness validates a sample response", CA-08 fields, media types, empty bodies.
  - `contracts.test.ts`:
    - FR-SYS-07: OpenAPI 3.1.
    - FR-SYS-06: `/api/v1` and `/v1/` paths.
    - FR-SYS-02: every 4xx/5xx uses the envelope; the Gateway `ErrorCode` equals the codes parsed from ERROR_HANDLING §3.1–3.2; the ML codes are a subset.
    - Every JSON response and request body has an example, and every example validates.
  - `types.test.ts`: acceptance "types generate"; typed use of generated types, with union narrowing.
  - `generated.test.ts`: regenerates both type files and compares them with the committed ones.
- Catalog (`pnpm-workspace.yaml`): `@redocly/cli ~2.93.0`, `ajv ^8.20.0`, `ajv-formats ^3.0.1`, `openapi-typescript ^7.13.0`, `vitest ^5.1.2`, `yaml ^2.9.1`.
- Docs (owner-approved exceptions):
  - `docs/architecture/API_CONTRACTS.md` §10 only: checklist split into delivered and later items.
  - `docs/architecture/DEPENDENCIES.md` §6: new tools and the BlueOak note.
  - `docs/frontend/FRONTEND_ARCHITECTURE.md`: flag list now matches SYSTEM_DESIGN §10.

### Evidence
- `pnpm --filter contracts test`: 4 files, 54 tests passed. `lint` (ESLint + Redocly strict): clean, 5 problems explicitly ignored (probe 4xx). `typecheck`: clean.
- `generated.test.ts` was checked to fail when a committed generated file is stale (appended a line, test failed, file restored).
- `tools/dev/verify.sh full`:
  - passed: `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit node:test:int node:test:contract secrets`
  - skipped: `ml:api`, `ml:contract`, `ml:golden` (folders not created yet)
  - `e2e` not needed: no `apps/**` change.
- Release-age rule: every new package is older than one day (`@redocly/cli` held at 2.93.x because 2.94.0 was ~13 h old); install reported "Lockfile passes supply-chain policies"; no `minimumReleaseAgeExclude`.
- Licences:
  - Runtime tree (ajv, ajv-formats, yaml and their dependencies): MIT, BSD-3-Clause, ISC.
  - Dev tree also has Apache-2.0, MPL-2.0, Python-2.0, (MIT OR CC0-1.0) and BlueOak-1.0.0 (`minimatch`, `@isaacs/nonrecursive-glob-match`). BlueOak-1.0.0 is approved for dev-only dependencies (see Decisions).
- `check_ownership.py --task T-CON-001 --base main`: flags only owner-approved paths, plus generated delivery docs:
  - `ml.yaml` (DA-ML)
  - API_CONTRACTS.md and DEPENDENCIES.md (DA-LEAD)
  - FRONTEND_ARCHITECTURE.md (DA-FE)
  - `pnpm-workspace.yaml` (DA-INFRA) and `pnpm-lock.yaml` (DA-LEAD), for the approved packages
  - Generated delivery docs from the status change: tasks.json, TASKS.md, PROGRESS.md, SPRINT_PLAN.md, AGENT_ASSIGNMENTS.md.
- Code review (code-reviewer subagent): 1 blocker and 4 should-fix items, all fixed. Nits are under Known issues.

### Interfaces produced or changed
- **Gateway contract v1** (`packages/contracts/gateway.yaml`):
  - `GET /api/v1/me` → `MeResponse`
  - `GET /api/v1/config` → `ConfigResponse` (works signed in or out)
  - `GET /healthz` → `{status:"ok"}`
  - `GET /readyz` → 200/503 `{mongo,redis,ml: ok|down}`
  - `GET /version` → `{sha, modelSet, builtAt}`
  - Error envelope `{error:{code,message,details?,retryable,requestId,docs?}}`.
- **ML contract v1** (`packages/contracts/ml.yaml`):
  - `/healthz`
  - `/readyz` → 200 `{status:"ready",model_set,explain}` / 503 `{status:"loading"|"failed",reason}`
  - `GET /v1/models`
  - `POST /v1/analyze` (`AnalyzeRequest` → `AnalyzeResponse`)
  - Envelope uses `request_id`.
- **TS imports:**
  - `import type { GatewayPaths, GatewayComponents, MlComponents, … } from "contracts"`
  - Runtime harness: `import { validateResponse } from "contracts/harness"`
  - Raw YAML: `contracts/gateway.yaml`, `contracts/ml.yaml`
- **Mocks/fixtures for consumers:** the examples inside both YAML files (all validated in tests); MSW handlers are not built yet (T-WEB-004).

### Decisions made (and why)
- **Owner decisions (2026-12-17):**
  - Foundation scope only.
  - API_CONTRACTS §10 updated directly (one-time exception, that section only).
  - `ml.yaml` written here without a separate DA-ML review.
  - ajv, ajv-formats, yaml and @redocly/cli approved, subject to the licence and release-age checks.
  - Feature flags follow SYSTEM_DESIGN §10 without `assist` while D-010 keeps AI off; FRONTEND_ARCHITECTURE fixed to match.
  - API_SPECIFICATION §8.1 left unedited (corrected wording drafted below).
- **Owner decision (2026-12-17): BlueOak-1.0.0 is approved for dev-only dependencies (not shipped in runtime code). Runtime dependencies still need the original allow-list.**
  - Recorded in DEPENDENCIES.md §6.
  - The CI licence scan (T-INF-004 / T-SEC-001) must apply the exception to the dev tree only.
- Assumptions in the contracts. The owner accepted the shapes; each is listed so later tasks can confirm or change it contract-first:
  1. **`MeResponse`:**
     - `user{id,name,email,image|null,role}`
     - `limits{dailyQuota,usedToday,resetsAt}`
     - `preferences` (DATABASE_SCHEMA §6.1)
     - `recent: ScanSummary[]`
  2. **`ConfigResponse`:**
     - `flags`: the 9 SYSTEM_DESIGN §10 flags, all booleans.
     - `limits{snippetMaxLines,snippetMaxBytes,uploadMaxFiles,uploadMaxZipBytes}`
     - `languages[{id,label,experimental}]`
     - Optional bearer auth (`security: [bearerJwt, {}]`).
  3. **Probes:**
     - Gateway `/healthz` returns `{status:"ok"}`; `/readyz` reports each dependency as `ok|down`.
     - ML `/readyz` reports `explain: ready|off|down`.
     - Probes have no 4xx responses (Redocly rule ignored for them).
  4. `VersionResponse.modelSet` is nullable (unknown before the ML service answers); `sha` is 7–40 hex characters.
  5. **ML `Unit.code`** (optional) carries the unit source only when the request set `return_unit_code` (SV-3).
  6. **ML `ErrorCode`** is the 10 codes the ML service can return: `VALIDATION_ERROR`, `MALFORMED_JSON`, `UNAUTHENTICATED`, `PAYLOAD_TOO_LARGE`, `UNSUPPORTED_LANGUAGE`, `LANGUAGE_AMBIGUOUS`, `PARSE_ERROR`, `INTERNAL`, `MODELS_NOT_READY`, `ML_OVERLOADED`.
  7. **Left out of `ErrorCode`:**
     - The 6 job codes of ERROR_HANDLING §3.3; they arrive with the event schemas.
     - The AI codes, excluded under D-010.
  8. **Required fields** follow CA-08 §2.4's "Required" column literally:
     - Rule findings require `engine` (fast|semgrep|bandit), `rule_id` and `remediation` (≤ 500 characters).
     - Ensemble findings require `engine: ensemble`, `min_policy`, `experimental` and `top_features` (≤ 3).
     - Every finding requires `kind`, `category` (the §4 enum) and `message` (≤ 300 characters).
     - Units require `file` (null for snippets) and `metrics`, and require `unscored_reason` exactly when `scored` is false.
     - `metrics.mi` is nullable (CODE_QUALITY_METRICS §2); the other metrics are integers ≥ 0.
  9. Ensemble findings cannot be `critical` (INFERENCE_PIPELINE §6.2 gives them high/medium/low).
  10. `AnalyzeRequest.code` has no schema `maxLength`: the 2,000-line / 200 KB limits are byte and line checks answered with 413 `PAYLOAD_TOO_LARGE` (MODEL_SERVING §3).
  11. CA-08's result schemas live in `ml.yaml` components for now, not in a separate `ml/analysis-result.schema.json`. They move when a second consumer needs them (open item in API_CONTRACTS §10).
- **Implementation choices:**
  - The Redocly config is named `redocly.lint.yaml` and passed with `--config`, because openapi-typescript reads `redocly.yaml` but not the ignore file, and failed on the strict rules.
  - Findings use `oneOf` + discriminator instead of `if/then`, so openapi-typescript emits a proper union and examples validate under the strict preset.

### Known issues / limitations
- openapi-typescript 7.13 declares a peer range of `typescript ^5.x`; the repo pins 6.0.3 (ADR-0026). Codegen and the generated types work (tests and typecheck pass); revisit when openapi-typescript 8 ships.
- `test:contract` runs no tasks yet: the contract tests run under `pnpm test`. T-INF-004 / T-QA-002 decide whether to split them into `test:contract`.
- **Review nits not fixed:**
  - `/healthz`, `/readyz` and `/version` declare no `X-Request-Id` header, and no response declares `Cache-Control: no-store` (API_RESPONSE_FORMAT §4).
  - `Idempotency-Key` uses `format: uuid` without pinning v4 (API_SPECIFICATION §2).
  - Fix these contract-first in T-GW-001 / T-GW-003.
- Doc conflicts found (not edited, outside this task's exceptions):
  - API_CONTRACTS §3.1 (line 65) says consumers import `@codesentinel/contracts`; the package is the unscoped `contracts` (T-INF-001 decision).
  - `VALIDATION_ERROR` field entries are `{path, issue, expected}` in ERROR_HANDLING §2 but `{field, code, message}` in API_RESPONSE_FORMAT §3. The contract keeps `details` free-form; decide before T-GW-001 types `details.fields`.

### Next steps
Contract-first list (API_CONTRACTS §8). Each task adds its contract as the first commit of its PR:
1. **T-GW-001** (Gateway skeleton): implement `/healthz`, `/readyz` and `/version` to these shapes; wire `validateResponse` as the test-mode response validator; settle the `VALIDATION_ERROR` details shape.
2. **T-MLS-001** (ML skeleton): implement `/healthz` and `/readyz` and the snake_case envelope to `ml.yaml`; add the Python check that FastAPI's generated OpenAPI matches `ml.yaml` (API_TEST_PLAN §4).
3. **T-GW-002** (`/me`, `/config`): implement the contracted shapes (confirm or amend assumptions 1–2 contract-first).
4. **T-WEB-004** (BFF + typed client): use the generated `GatewayPaths`; add MSW handlers from the contract examples.
5. **T-GW-003** (rate limits, idempotency): confirm the rate-limit headers and `Idempotency-Key`; pin UUID v4.
6. **T-GW-004 / T-MLS-005** (ML client, `/v1/analyze`): consume and implement `AnalyzeRequest` / `AnalyzeResponse`; the MO-1 to MO-8 invariants are not expressible in schema and need code tests.
7. **T-MLS-004** (manifest loader): add `packages/contracts/ml/manifest.schema.json`.
8. **T-GW-005, T-GW-006, T-GW-007, T-GW-008, T-GW-009, T-GW-010, T-GW-012, T-GW-013, T-GW-014, T-GW-015, T-GW-016, T-GW-017, T-INT-001, T-INT-002**: add their endpoints of API_SPECIFICATION §5 to `gateway.yaml`.
9. **T-WRK-001 / T-WRK-002 / T-WRK-003**: add `packages/contracts/jobs/*.v1.json` (8 job schemas + envelope).
10. **T-GW-011** (SSE): add `packages/contracts/events/*.v1.json` (envelope + 6 events) and the 6 job error codes of ERROR_HANDLING §3.3.
11. **T-MLS-007**: add `/v1/analyze/batch` and `/v1/segment` to `ml.yaml`; consider moving the CA-08 schemas to `ml/analysis-result.schema.json` then.
12. **T-MLS-008** (explainability): add `/v1/explain`.
13. **T-INF-004** (CI): run `pnpm --filter contracts lint`; add an oasdiff breaking-change check and `check:generated`; apply the BlueOak dev-only exception in the licence scan.
14. **Deferred with the AI track (D-010):** `/v1/verify-patch`, `/v1/embed/text` and the AI error codes.

### Watch out for
- After any YAML edit run `pnpm --filter contracts build` and commit `src/generated/*`; `generated.test.ts` fails otherwise.
- Run Prettier on the YAML (`pnpm format`); `format:check` covers `packages/contracts/*.yaml`.
- Quote YAML strings that contain `: ` (summaries broke parsing once).
- `loadContract` returns the cached document that Ajv also uses; treat it as read-only.
- `@redocly/cli` is pinned to `~2.93.0` for the release-age rule; bump it normally later.

### Drafted correction for API_SPECIFICATION §8.1 (owner to apply; not edited here)
The §8.1 response example predates INFERENCE_PIPELINE §7 and CA-08. Proposed replacement for the response block:
```json
{
  "language": "c", "language_confidence": 0.98,
  "model_set": "2027.01.0",
  "units": [ { "id": "u_1-5", "file": null, "name": "copy", "kind": "function", "start_line": 1, "end_line": 5, "unit_hash": "…",
               "scored": true, "partial": false, "experimental": false,
               "scores": { "codebert": { "prob_raw": 0.91, "prob_cal": 0.88, "latency_ms": 41, "windows": 1, "top_window": 0 },
                           "xgboost":  { "prob_raw": 0.83, "prob_cal": 0.79, "latency_ms": 2 },
                           "gboost":   { "prob_raw": 0.77, "prob_cal": 0.74, "latency_ms": 3 } },
               "ensemble": { "prob": 0.83, "weights_used": { "codebert": 0.5, "xgboost": 0.3, "gboost": 0.2 },
                             "thresholds": { "balanced": 0.47, "precision": 0.66, "recall": 0.31 },
                             "agreement": 3, "agreement_ratio": 1.0 },
               "risk": 82, "metrics": { "loc": 5, "sloc": 5, "cc": 1, "nesting": 1, "params": 2, "mi": 74.0 },
               "features_digest": "…" } ],
  "findings": [ { "source": "rule", "engine": "fast", "kind": "security", "rule_id": "c.unsafe-strcpy", "cwe": "CWE-120",
                  "category": "memory-safety", "severity": "high", "confidence": 0.95, "message": "…", "remediation": "…",
                  "range": { "start_line": 3, "start_col": 3, "end_line": 3, "end_col": 19 },
                  "unit_id": "u_1-5", "fingerprint": "fp1_…" } ],
  "skipped": [],
  "units_truncated": false,
  "timings_ms": { "detect": 3, "parse": 6, "rules": 12, "features": 4, "trees": 2, "codebert": 41, "post": 2, "total": 70 }
}
```
Changes:
- `weights` → `weights_used`.
- Added `scored`, `partial`, `experimental`, `file`, `metrics`, `agreement`, `agreement_ratio`, `skipped`, `units_truncated`, and the finding fields `engine` and `kind`.
- `timings_ms` keys follow INFERENCE_PIPELINE §7 (`infer` split into `trees`/`codebert`/`post`).
- The ML error line below the example is unchanged.

### Proposed new tasks (out of scope here)
- Fix API_CONTRACTS §3.1 package name (`contracts`, not `@codesentinel/contracts`) and reconcile the `VALIDATION_ERROR` details shape between ERROR_HANDLING §2 and API_RESPONSE_FORMAT §3 · docs consistency · DA-LEAD
- Apply the §8.1 correction above to `docs/architecture/API_SPECIFICATION.md` · owner-approved doc edit · DA-LEAD
