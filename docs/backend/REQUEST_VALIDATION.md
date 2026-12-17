# Request Validation: CodeSentinel AI Gateway

| Field | Value |
|---|---|
| Document ID | BE-07 |
| Version | 1.0 (Draft) |
| Owner | DA-BE |
| Date | 2026-12-16 |
| Related | [API_SPECIFICATION](API_SPECIFICATION.md) · [API_RESPONSE_FORMAT §3](API_RESPONSE_FORMAT.md) · [ERROR_HANDLING](../architecture/ERROR_HANDLING.md) · [API_CONTRACTS](../architecture/API_CONTRACTS.md) · NFR-SEC-05 · NFR-MNT-04 |

---

## 1. Rules

| ID | Rule |
|---|---|
| RV-1 | Every route MUST declare Zod schemas for every input it reads: `params`, `query`, `body`, and the headers it uses |
| RV-2 | Objects MUST be `.strict()`: unknown fields ⇒ `VALIDATION_ERROR` (NFR-SEC-05) |
| RV-3 | Handlers MUST read only the parsed `input`, never `req.body` / `req.query` directly (lint rule) |
| RV-4 | Validation runs **after** authentication and rate limiting, **before** business logic ([BACKEND_ARCHITECTURE §5](BACKEND_ARCHITECTURE.md)) |
| RV-5 | Schemas MUST match `packages/contracts/gateway.yaml`; CI compares them (§6) |
| RV-6 | Business-rule checks that need data (ownership, quota, job caps, state transitions) belong in modules, not schemas, and use their own error codes |
| RV-7 | Responses from other services (ML, GitHub, AI providers) are validated too ([SERVICE_COMMUNICATION §2.2](SERVICE_COMMUNICATION.md)) |
| RV-8 | Configuration is validated at startup with the same tool (`config/env.ts`) |

---

## 2. Validation Layers

| Layer | Where | Checks | Error |
|---|---|---|---|
| 1 Transport | `bodyParser`, multipart limits | Content-Type, JSON syntax, size ≤ 256 KB (JSON) / 10 MB (upload) / 25 MB (webhook raw) | `MALFORMED_JSON` 400, `PAYLOAD_TOO_LARGE` / `UPLOAD_TOO_LARGE` 413 |
| 2 Auth | `authenticate` | Token presence and validity | 401 / 403 ([AUTHENTICATION_FLOW §3.2](AUTHENTICATION_FLOW.md)) |
| 3 Schema | `validate(schemas)` | Types, formats, enums, ranges, required fields, unknown fields | `VALIDATION_ERROR` 400 (path IDs: `NOT_FOUND` 404, §4.1) |
| 4 Semantic | Module | Ownership, state, quotas, limits that need data | Specific codes (`NOT_FOUND`, `CONFLICT`, `QUOTA_EXCEEDED`, …) |
| 5 Content | ML | Language support, parseability | `UNSUPPORTED_LANGUAGE`, `PARSE_ERROR`, … |

---

## 3. The `validate` Middleware

```ts
// http/middleware/validate.ts (sketch)
type Schemas = { params?: ZodType; query?: ZodType; body?: ZodType; headers?: ZodType };

export const validate = (s: Schemas) => (req, _res, next) => {
  const input: Record<string, unknown> = {};
  for (const part of ["params", "query", "body", "headers"] as const) {
    if (!s[part]) continue;
    const r = s[part]!.safeParse(part === "headers" ? pickHeaders(req.headers, s[part]!) : req[part]);
    if (!r.success) {
      if (part === "params") return next(new AppError("NOT_FOUND"));             // §4.1
      return next(new AppError("VALIDATION_ERROR", { fields: toFieldErrors(r.error, part) }));
    }
    input[part] = r.data;
  }
  req.input = input;
  next();
};

// lib/errors.ts: field entries follow ERROR_HANDLING §2 (same shape as the ML service)
function toFieldErrors(err: ZodError, part?: string) {
  return err.issues.slice(0, 20).map(i => ({
    path: [part, ...i.path.map(safeSegment)].filter(Boolean).join("."),  // "body.options.policy"
    issue: i.code,                            // "invalid_value", "too_big", "unrecognized_keys", …
    ...(i.code === "invalid_value" && { expected: i.values }),           // enum options from the schema
  }));
}
```

The error envelope is defined in [API_RESPONSE_FORMAT §3](API_RESPONSE_FORMAT.md). Field entries never echo submitted values or unknown key names (they could contain code or secrets); path segments outside `[A-Za-z0-9_]` (caller-chosen keys) are masked as `*`.

---

## 4. Shared Schema Building Blocks (`http/schemas/common.ts`)

```ts
export const id = (prefix: "scn" | "iss" | "job" | "rpo" | "usr" | "fbk" | "ait") =>
  z.string().regex(new RegExp(`^${prefix}_[A-Za-z0-9]{10,32}$`));
export const Language = z.enum(["c", "cpp", "python", "javascript"]);
export const LanguageOrAuto = z.union([Language, z.literal("auto")]);
export const Severity = z.enum(["low", "medium", "high", "critical"]);
export const Policy = z.enum(["balanced", "precision", "recall"]);
export const ModelName = z.enum(["codebert", "xgboost", "gboost"]);
export const Limit = z.coerce.number().int().min(1).max(100).default(20);
export const Cursor = z.string().max(200).optional();                      // opaque, decoded in module
export const Range = z.enum(["7d", "30d", "90d"]).default("30d");
export const IsoDate = z.iso.datetime();                                   // Zod 4 format helper
export const multi = <T extends z.ZodTypeAny>(t: T) =>                     // ?severity=high&severity=critical or "high,critical"
  z.preprocess(v => (typeof v === "string" ? v.split(",") : v), z.array(t).max(10)).optional();
export const IdempotencyKey = z.uuid({ version: "v4" });
export const RequestId = z.string().regex(/^[A-Za-z0-9_-]{1,64}$/);
```

### 4.1 Path IDs

Path parameters that fail format validation return **`404 NOT_FOUND`**, the same as a missing or foreign resource, so callers can't distinguish "bad ID" from "not yours" (AZ-3).

### 4.2 Query strings

| Rule | Detail |
|---|---|
| Coercion | Numbers and booleans use `z.coerce` / `z.stringbool()`; everything else stays string |
| Multi-values | `multi()` accepts repeated params or comma lists; max 10 values |
| Sort | Allow-listed per endpoint: `z.enum(["-createdAt", "createdAt", "-riskScore"])` |
| Unknown params | Rejected (strict object), so typos surface early |

---

## 5. Endpoint Schemas (key routes)

### 5.1 `POST /analyze` (#3, #17)

```ts
export const AnalyzeBody = z.object({
  code: z.string().min(1, "Code is empty")
    .refine(s => byteLength(s) <= env.SNIPPET_MAX_BYTES, { message: "Snippet too large", params: { limit: "bytes" } })
    .refine(s => lineCount(s) <= env.SNIPPET_MAX_LINES, { message: "Snippet too large", params: { limit: "lines" } }),
  language: LanguageOrAuto.default("auto"),
  title: z.string().trim().min(1).max(120).optional(),
  options: z.object({ policy: Policy.optional() }).strict().optional(),
}).strict();
export const AnalyzeQuery = z.object({ guest: z.stringbool().optional() }).strict();
export const AnalyzeHeaders = z.object({ "idempotency-key": IdempotencyKey }).strict();
```

The two size refinements are mapped to `PAYLOAD_TOO_LARGE` (413) with `details.limitLines/actualLines` or `limitBytes/actualBytes`, not `VALIDATION_ERROR`, so the UI can offer the upload path (BR-1.1).

### 5.2 Other bodies

| Route | Schema |
|---|---|
| #5 `POST /jobs` | `{ repoId: id("rpo"), ref: string 1–255 (git ref chars), filters?: { include?: glob[] ≤ 20, exclude?: glob[] ≤ 20 }, options?: { policy?: Policy } }` |
| #4 `POST /uploads` | Multipart: `files[]` (≤ 50) **xor** `archive` (1 × `.zip`); `meta` JSON `{ title?: ≤ 120, policy?: Policy }`; per-file name ≤ 255, no NUL/control chars. ZIP content rules are checked in `modules/uploads` (BR-9.1) |
| #15 `POST /scans/:id/reevaluate` | `{ policy: Policy }` |
| #19 export query | `{ format: "json" \| "sarif" \| "pdf", includeSuppressed?: stringbool }` |
| #13 issues query | `{ limit, cursor, severity: multi(Severity), category: multi(string ≤ 50), source: multi(enum rule/model/ensemble), file?: ≤ 500, unitId?: ≤ 100, model?: ModelName, includeSuppressed?: stringbool, sort?: enum }` |
| #11 scans query | `{ limit, cursor, from?: IsoDate, to?: IsoDate (from ≤ to, span ≤ 366 d), language?: Language, source?: enum, minRisk?: 0–100, q?: string ≤ 100 }` |
| #20 explain | `{ models: ModelName[] 1–3 unique }` |
| #21 feedback | `{ verdict: "confirmed" \| "false_positive" \| "wont_fix", note?: string ≤ 500 }` |
| #27 preferences patch | All fields optional, at least one present: `policy`, `minSeverity`, `defaultLanguage`, `rulePacks` (non-empty, known packs), `theme`, `saveCode`, `prBot: { minSeverity, maxInlineComments 0–50 }` |
| #28 search | `{ unitRef: { scanId: id("scn"), unitId: ≤ 100 }, k: 1–20 (default 10), scope: ("corpus" \| "mine")[] 1–2 }` |
| #33 repo patch | `{ prBotEnabled?: boolean }` (at least one field) |
| #34 account delete | `{ confirm: z.literal("delete my account") }` |
| #41 admin user patch | `{ disabled?: boolean, reason?: string 5–500 (required when disabled is true), dailyQuota?: 0–10,000 }` |
| A1 consent | `{ providers: ("anthropic" \| "voyage")[] 1–2, granted: boolean }` |
| A3 explain | `{ issueId: id("iss") }` |
| #35 client error | `{ message ≤ 500, stack? ≤ 4,000, route ≤ 200, requestId?, release? ≤ 40 }`; URLs stripped of query strings in the module |

Cross-field rules use `.superRefine` and report the field path that the user must fix.

---

## 6. Keeping Schemas and the Contract in Sync

| Mechanism | Detail |
|---|---|
| Parity test | `test/contract/schema-parity.spec.ts`: for every registry route, convert its Zod schemas with Zod 4's `z.toJSONSchema()` and compare (normalized) with the OpenAPI request schema of the same operation; differences fail CI |
| Examples | Every request example in `gateway.yaml` MUST parse; every documented invalid example MUST fail |
| Types | Handler input types are inferred from Zod (`z.infer`), response types come from generated OpenAPI types |

Command: `pnpm --filter gateway test:contract -- schema-parity`.

---

## 7. Special Inputs

| Input | Handling |
|---|---|
| Source code strings | Treated as opaque text: not trimmed, not HTML-escaped, not logged; only size-checked here; normalization happens in the module (BR-1.2) |
| Webhooks | Raw body kept for signature verification; the parsed payload is validated with a **lenient** schema (`.passthrough()` for GitHub's fields) but required fields (`action`, `installation.id`, `repository.id`, `pull_request.number`, `pull_request.head.sha`) are strict |
| Job payloads (Worker) | Validated on dequeue against `contracts/jobs/*.json` ([API_CONTRACTS §4](../architecture/API_CONTRACTS.md)) |
| Headers | Only the headers a route declares are read; `X-Request-Id` invalid ⇒ replaced (not rejected) |
| Strings in general | Max lengths everywhere; reject NUL (`\u0000`) in identifiers and titles |
| Numbers | Integers where integral; finite only; ranges explicit |

---

## 8. Tests

| Test | Command |
|---|---|
| Each schema: valid example passes; boundary values (max lines, max length) pass; just-over fails with the right code | `pnpm --filter gateway test:unit -- schemas` |
| Unknown field ⇒ 400 with the field `path` | `pnpm --filter gateway test:int -- validation` |
| Malformed path ID ⇒ 404 | same |
| Schema parity with OpenAPI | `pnpm --filter gateway test:contract -- schema-parity` |
| Error details never echo the submitted value | unit test on `toFieldErrors` |
