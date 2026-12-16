// Acceptance: "harness validates a sample response" (T-CON-001).
import { describe, expect, it } from "vitest";
import { validateResponse, validateSchema } from "../src/harness.js";

const analyzeOk = {
  language: "c",
  language_confidence: 0.98,
  model_set: "2027.01.0",
  units: [
    {
      id: "u_1-3",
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
    },
  ],
  findings: [
    {
      source: "rule",
      rule_id: "c.unsafe-strcpy",
      category: "memory-safety",
      severity: "high",
      confidence: 0.95,
      message: "strcpy does not check the destination size.",
      range: { start_line: 2, start_col: 3, end_line: 2, end_col: 15 },
      unit_id: "u_1-3",
      fingerprint: "fp1_ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    },
  ],
  skipped: [{ model: "codebert", reason: "session_error" }],
  units_truncated: false,
  timings_ms: { detect: 3, total: 40 },
};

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
