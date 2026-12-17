// Acceptance: "harness validates a sample response" (T-CON-001).
import { describe, expect, it } from "vitest";
import { loadContract, validateResponse, validateSchema } from "../src/harness.js";

const analyzeOk = {
  language: "c",
  language_confidence: 0.98,
  model_set: "2027.01.0",
  units: [
    {
      id: "u_1-3",
      file: null,
      name: "copy",
      kind: "function",
      start_line: 1,
      end_line: 3,
      unit_hash: "9f2c1a7e",
      scored: true,
      partial: true,
      scores: {
        codebert: null,
        xgboost: { prob_raw: 0.83, prob_cal: 0.79, latency_ms: 2 },
        gboost: { prob_raw: 0.77, prob_cal: 0.74, latency_ms: 3 },
      },
      ensemble: {
        prob: 0.77,
        weights_used: { xgboost: 0.6, gboost: 0.4 },
        thresholds: { balanced: 0.47, precision: 0.66, recall: 0.31 },
        agreement: 2,
        agreement_ratio: 1,
      },
      risk: 80,
      features_digest: "5b1e04c2",
      experimental: false,
      metrics: { loc: 3, sloc: 3, cc: 1, nesting: 1, params: 2, mi: null },
    },
  ],
  findings: [
    {
      source: "rule",
      engine: "fast",
      kind: "security",
      rule_id: "c.unsafe-strcpy",
      category: "memory-safety",
      severity: "high",
      confidence: 0.95,
      message: "strcpy does not check the destination size.",
      remediation: "Use a bounded copy such as snprintf.",
      range: { start_line: 2, start_col: 3, end_line: 2, end_col: 15 },
      unit_id: "u_1-3",
      fingerprint: "fp1_ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    },
  ],
  skipped: [{ model: "codebert", reason: "session_error" }],
  units_truncated: false,
  timings_ms: { detect: 3, total: 40 },
};

const ensembleFinding = {
  source: "ensemble",
  engine: "ensemble",
  kind: "security",
  min_policy: "precision",
  experimental: false,
  top_features: [{ name: "n_unsafe_copy_calls", label: "unbounded copy", contribution: 0.41 }],
  category: "memory-safety",
  severity: "high",
  confidence: 0.77,
  message: "High defect risk; top signal: unbounded copy.",
  range: { start_line: 1, start_col: 1, end_line: 3, end_col: 1 },
  unit_id: "u_1-3",
  fingerprint: "fp1_ZYXWVUTSRQPONMLKJIHGFEDCBA",
};

const without = (obj: object | undefined, field: string): Record<string, unknown> =>
  Object.fromEntries(Object.entries(obj ?? {}).filter(([key]) => key !== field));

const analyze = (body: unknown) =>
  validateResponse({ contract: "ml", method: "post", path: "/v1/analyze", status: 200, body });

describe("validateResponse (acceptance: harness validates a sample response)", () => {
  it("accepts a valid Gateway /healthz response", () => {
    expect(
      validateResponse({
        contract: "gateway",
        method: "get",
        path: "/healthz",
        status: 200,
        body: { status: "ok" },
      }),
    ).toEqual({ valid: true, errors: [] });
  });

  it("accepts a valid ML /v1/analyze response with a partial unit", () => {
    const res = validateResponse({
      contract: "ml",
      method: "post",
      path: "/v1/analyze",
      status: 200,
      body: analyzeOk,
    });
    expect(res.errors).toEqual([]);
    expect(res.valid).toBe(true);
  });

  it("rejects a response missing a required field and reports where", () => {
    const body: Record<string, unknown> = { ...analyzeOk };
    delete body["model_set"];
    const res = validateResponse({
      contract: "ml",
      method: "post",
      path: "/v1/analyze",
      status: 200,
      body,
    });
    expect(res.valid).toBe(false);
    expect(res.errors.join("\n")).toContain("model_set");
  });

  it("rejects unknown fields, wrong enum values and a rule finding without rule_id", () => {
    const badFinding = { ...analyzeOk.findings[0], rule_id: undefined };
    delete badFinding.rule_id;
    const cases = [
      { ...analyzeOk, extra: 1 },
      { ...analyzeOk, language: "rust" },
      { ...analyzeOk, findings: [badFinding] },
    ];
    for (const body of cases) {
      expect(
        validateResponse({ contract: "ml", method: "post", path: "/v1/analyze", status: 200, body })
          .valid,
      ).toBe(false);
    }
  });

  it("follows $ref responses: Gateway 401 and ML 503 use the error envelope", () => {
    const gw = {
      error: {
        code: "UNAUTHENTICATED",
        message: "Please sign in again.",
        retryable: false,
        requestId: "req_1",
      },
    };
    const ml = {
      error: {
        code: "MODELS_NOT_READY",
        message: "Loading.",
        retryable: true,
        request_id: "req_1",
      },
    };
    expect(
      validateResponse({ contract: "gateway", method: "get", path: "/me", status: 401, body: gw })
        .valid,
    ).toBe(true);
    expect(
      validateResponse({
        contract: "ml",
        method: "post",
        path: "/v1/analyze",
        status: 503,
        body: ml,
      }).valid,
    ).toBe(true);
    // camelCase on the Gateway, snake_case on ML (API_CONTRACTS §2)
    expect(
      validateResponse({
        contract: "ml",
        method: "post",
        path: "/v1/analyze",
        status: 503,
        body: gw,
      }).valid,
    ).toBe(false);
  });

  it("names the unknown property in the error message", () => {
    const res = analyze({ ...analyzeOk, extra: 1 });
    expect(res.errors.join("\n")).toContain("extra");
  });

  it("accepts a Content-Type with parameters and throws for an undocumented media type", () => {
    const check = { contract: "gateway", method: "get", path: "/healthz", status: 200 } as const;
    expect(
      validateResponse({
        ...check,
        body: { status: "ok" },
        mediaType: "application/json; charset=utf-8",
      }).valid,
    ).toBe(true);
    expect(() => validateResponse({ ...check, body: "ok", mediaType: "text/plain" })).toThrow(
      /no text\/plain schema/,
    );
  });

  it("checks that a response documented without content (204) has an empty body", () => {
    // No foundation endpoint returns 204 yet; add a throwaway operation to the cached document.
    const paths = loadContract("gateway")["paths"] as Record<string, unknown>;
    paths["/__test-no-content"] = { delete: { responses: { "204": { description: "Deleted" } } } };
    try {
      const check = {
        contract: "gateway",
        method: "delete",
        path: "/__test-no-content",
        status: 204,
      } as const;
      expect(validateResponse({ ...check, body: undefined })).toEqual({ valid: true, errors: [] });
      expect(validateResponse({ ...check, body: "" }).valid).toBe(true);
      expect(validateResponse({ ...check, body: { ok: true } }).valid).toBe(false);
    } finally {
      delete paths["/__test-no-content"];
    }
  });

  it("throws for undocumented operations and statuses instead of passing silently", () => {
    expect(() =>
      validateResponse({
        contract: "gateway",
        method: "get",
        path: "/nope",
        status: 200,
        body: {},
      }),
    ).toThrow(/no operation/);
    expect(() =>
      validateResponse({
        contract: "gateway",
        method: "get",
        path: "/healthz",
        status: 418,
        body: {},
      }),
    ).toThrow(/no 418/);
  });

  it("validates requests against component schemas (ML AnalyzeRequest forbids extra fields, SV-1)", () => {
    expect(validateSchema("ml", "AnalyzeRequest", { code: "int x;" }).valid).toBe(true);
    expect(validateSchema("ml", "AnalyzeRequest", { code: "" }).valid).toBe(false);
    expect(validateSchema("ml", "AnalyzeRequest", { code: "int x;", user_id: "u1" }).valid).toBe(
      false,
    );
  });
});

describe("CA-08 (MODEL_OUTPUT_SCHEMA §2–4): unit and finding fields", () => {
  const [unit] = analyzeOk.units;
  const [rule] = analyzeOk.findings;

  it("accepts a rule finding and an ensemble finding with every CA-08 field", () => {
    expect(analyze({ ...analyzeOk, findings: [rule, ensembleFinding] }).errors).toEqual([]);
  });

  it("requires engine and kind on findings, remediation on rules and top_features on ensemble findings", () => {
    for (const field of ["engine", "kind", "remediation"]) {
      expect(analyze({ ...analyzeOk, findings: [without(rule, field)] }).valid, field).toBe(false);
    }
    const finding: Record<string, unknown> = { ...ensembleFinding };
    delete finding["top_features"];
    expect(analyze({ ...analyzeOk, findings: [finding] }).valid).toBe(false);
  });

  it("enforces the category enum, the engine per source and the message and remediation limits", () => {
    const bad = [
      { ...rule, category: "style" },
      { ...rule, engine: "ensemble" },
      { ...ensembleFinding, engine: "fast" },
      { ...rule, message: "x".repeat(301) },
      { ...rule, remediation: "x".repeat(501) },
      { ...ensembleFinding, top_features: Array(4).fill(ensembleFinding.top_features[0]) },
    ];
    for (const finding of bad) {
      expect(
        analyze({ ...analyzeOk, findings: [finding] }).valid,
        JSON.stringify(finding).slice(0, 60),
      ).toBe(false);
    }
  });

  it("INFERENCE_PIPELINE §6.2: ensemble findings are never critical", () => {
    expect(
      analyze({ ...analyzeOk, findings: [{ ...ensembleFinding, severity: "critical" }] }).valid,
    ).toBe(false);
    expect(analyze({ ...analyzeOk, findings: [{ ...rule, severity: "critical" }] }).valid).toBe(
      true,
    );
  });

  it("requires file and metrics on units, and unscored_reason when a unit is not scored", () => {
    for (const field of ["file", "metrics"]) {
      expect(analyze({ ...analyzeOk, units: [without(unit, field)] }).valid, field).toBe(false);
    }
    const unscored = {
      ...unit,
      scored: false,
      scores: { codebert: null, xgboost: null, gboost: null },
      ensemble: null,
    };
    expect(analyze({ ...analyzeOk, units: [unscored] }).valid).toBe(false);
    expect(
      analyze({ ...analyzeOk, units: [{ ...unscored, unscored_reason: "TOO_SMALL" }] }).errors,
    ).toEqual([]);
  });
});
