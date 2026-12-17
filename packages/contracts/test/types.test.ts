// Acceptance: "types generate". These assignments are checked by `tsc --noEmit` (pnpm typecheck);
// the runtime assertions keep Vitest's report meaningful.
import { describe, expect, it } from "vitest";
import type { GatewayPaths, MlComponents } from "../src/index.js";

type Json<T> = T extends { content: { "application/json": infer B } } ? B : never;
type Healthz = Json<GatewayPaths["/healthz"]["get"]["responses"][200]>;
type Finding = MlComponents["schemas"]["Finding"];

describe("generated types", () => {
  it("expose Gateway operations and ML component schemas", () => {
    const health: Healthz = { status: "ok" };
    const finding: Finding = {
      source: "ensemble",
      engine: "ensemble",
      kind: "bug",
      min_policy: "precision",
      experimental: false,
      top_features: [{ name: "max_nesting", label: "deep nesting", contribution: 0.3 }],
      category: "defect-risk",
      severity: "high",
      confidence: 0.8,
      message: "High defect risk.",
      range: { start_line: 1, start_col: 1, end_line: 3, end_col: 1 },
      unit_id: "u_1-3",
      fingerprint: "fp1_ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    };
    // The discriminated union narrows on `source`.
    const policy = finding.source === "ensemble" ? finding.min_policy : undefined;
    expect(health.status).toBe("ok");
    expect(policy).toBe("precision");
  });
});
