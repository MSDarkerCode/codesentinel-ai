// UT-GW-07 error catalogue; ERROR_HANDLING §3–§4.1; FR-SYS-02.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { loadContract } from "contracts/harness";
import { describe, expect, it } from "vitest";
import { z } from "zod";
import { normalize } from "../../src/http/middleware/error.ts";
import {
  AppError,
  CATALOG,
  ERROR_CODES,
  MAX_FIELD_ERRORS,
  toFieldErrors,
  type ErrorCode,
} from "../../src/lib/errors.ts";

/** Rows of ERROR_HANDLING §3.1–3.2: | `CODE` | status | retryable | … */
function documentedCatalogue(): Map<string, { status: number; retryable: boolean }> {
  const md = readFileSync(
    fileURLToPath(new URL("../../../../docs/architecture/ERROR_HANDLING.md", import.meta.url)),
    "utf8",
  );
  const section = md.slice(md.indexOf("### 3.1"), md.indexOf("### 3.3"));
  const rows = section.matchAll(/^\| `([A-Z_]+)` \| (\d{3}) \| (yes|no)[^|]*\|/gm);
  return new Map(
    [...rows].map((m) => [String(m[1]), { status: Number(m[2]), retryable: m[3] === "yes" }]),
  );
}

function zodError(schema: z.ZodType, value: unknown): z.ZodError {
  const result = schema.safeParse(value);
  if (result.success) throw new Error("expected a validation failure");
  return result.error;
}

describe("UT-GW-07 error catalogue", () => {
  it("has exactly the ErrorCode enum of gateway.yaml", () => {
    const contract = loadContract("gateway") as {
      components: { schemas: { ErrorCode: { enum: string[] } } };
    };
    expect([...ERROR_CODES].sort()).toEqual([...contract.components.schemas.ErrorCode.enum].sort());
  });

  it("maps every code to the status and retryable flag of ERROR_HANDLING §3", () => {
    const documented = documentedCatalogue();
    expect(documented.size).toBe(ERROR_CODES.length);
    for (const code of ERROR_CODES) {
      const { status, retryable } = CATALOG[code];
      expect({ code, status, retryable }).toEqual({ code, ...documented.get(code) });
    }
  });

  it.each(ERROR_CODES)("%s has a plain-language message", (code: ErrorCode) => {
    expect(CATALOG[code].message().length).toBeGreaterThan(5);
  });

  it("fills message templates only from server-set positive integers", () => {
    expect(CATALOG.RATE_LIMITED.message({ retryAfter: 12 })).toContain("12 s");
    expect(CATALOG.RATE_LIMITED.message({ retryAfter: "12; fake" })).not.toContain("fake");
    expect(CATALOG.PARSE_ERROR.message({ line: 14 })).toContain("line 14");
    expect(CATALOG.PARSE_ERROR.message({ line: -1 })).not.toContain("-1");
    expect(CATALOG.PAYLOAD_TOO_LARGE.message({ limitLines: 2000 })).toContain("max 2,000 lines");
    expect(CATALOG.PAYLOAD_TOO_LARGE.message()).toBe("The request is too large.");
  });
});

describe("UT-GW-07 toFieldErrors (ERROR_HANDLING §2 shape)", () => {
  const Body = z
    .object({ options: z.object({ policy: z.enum(["balanced", "precision", "recall"]) }) })
    .strict();

  it("returns path, issue and the expected enum values", () => {
    const fields = toFieldErrors(zodError(Body, { options: { policy: "fast" } }), "body");
    expect(fields).toEqual([
      {
        path: "body.options.policy",
        issue: "invalid_value",
        expected: ["balanced", "precision", "recall"],
      },
    ]);
  });

  it("never echoes submitted values or unknown key names", () => {
    const value = "fake-secret-value-123";
    const fields = toFieldErrors(
      zodError(Body, { options: { policy: value }, fake_unknown_key_456: value }),
      "body",
    );
    const text = JSON.stringify(fields);
    expect(text).not.toContain(value);
    expect(text).not.toContain("fake_unknown_key_456");
    expect(fields.map((f) => f.issue)).toContain("unrecognized_keys");
  });

  it("masks caller-chosen key names in paths", () => {
    const fields = toFieldErrors(zodError(z.record(z.string(), z.number()), { "fake key!": "x" }));
    expect(fields).toEqual([{ path: "*", issue: "invalid_type" }]);
  });

  it(`returns at most ${MAX_FIELD_ERRORS} problems`, () => {
    const many = z.array(z.number());
    const fields = toFieldErrors(
      zodError(
        many,
        Array.from({ length: 50 }, () => "x"),
      ),
      "body",
    );
    expect(fields).toHaveLength(MAX_FIELD_ERRORS);
  });
});

describe("UT-GW-07 normalize (ERROR_HANDLING §4.1)", () => {
  it.each([
    ["an AppError", new AppError("CONFLICT"), "CONFLICT"],
    ["a bare ZodError (internal data)", zodError(z.string(), 1), "INTERNAL"],
    [
      "unparseable JSON",
      Object.assign(new SyntaxError("x"), { status: 400, type: "entity.parse.failed" }),
      "MALFORMED_JSON",
    ],
    [
      "a body over the limit",
      Object.assign(new Error("x"), { status: 413, type: "entity.too.large" }),
      "PAYLOAD_TOO_LARGE",
    ],
    [
      "an unsupported charset",
      Object.assign(new Error("x"), { status: 415, type: "charset.unsupported" }),
      "MALFORMED_JSON",
    ],
    [
      "an aborted body",
      Object.assign(new Error("x"), { status: 400, type: "request.aborted" }),
      "MALFORMED_JSON",
    ],
    [
      "an HTTP-client error with a 4xx status",
      Object.assign(new Error("x"), { status: 401 }),
      "INTERNAL",
    ],
    [
      "a server-side stream error",
      Object.assign(new Error("x"), { status: 500, type: "stream.not.readable" }),
      "INTERNAL",
    ],
    ["any other error", new Error("x"), "INTERNAL"],
    ["a thrown string", "x", "INTERNAL"],
  ])("maps %s to its code", (_name, err, code) => {
    expect(normalize(err).code).toBe(code);
  });
});
