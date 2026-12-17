// @vitest-environment node
import { describe, expect, it } from "vitest";
import { UNSAFE_TARGETS } from "./support/unsafe-targets";
import { DEFAULT_AFTER_SIGN_IN, isSafeRelativePath, safeNext } from "../lib/auth-redirect";

describe("isSafeRelativePath", () => {
  it.each([
    "/",
    "/dashboard",
    "/history?page=2&sort=asc",
    "/scans/scn_123#issues",
    "/a/b/c",
    "/search?q=%2Fpath",
  ])("accepts %s", (value) => {
    expect(isSafeRelativePath(value)).toBe(true);
  });

  it.each(UNSAFE_TARGETS.map((v) => [v.slice(0, 40), v] as const))(
    "rejects %j",
    (_label, value) => {
      expect(isSafeRelativePath(value)).toBe(false);
    },
  );

  it.each([undefined, null, 42, {}, ["/a"]])("rejects the non-string %j", (value) => {
    expect(isSafeRelativePath(value)).toBe(false);
  });
});

describe("safeNext", () => {
  it("keeps a safe path", () => {
    expect(safeNext("/history?page=2")).toBe("/history?page=2");
  });

  it.each(UNSAFE_TARGETS.map((v) => [v.slice(0, 40), v] as const))(
    "falls back to the dashboard for %j",
    (_label, value) => {
      expect(safeNext(value)).toBe(DEFAULT_AFTER_SIGN_IN);
    },
  );

  it("uses a given fallback", () => {
    expect(safeNext("//evil", "/login")).toBe("/login");
    expect(safeNext(undefined)).toBe("/dashboard");
  });
});
