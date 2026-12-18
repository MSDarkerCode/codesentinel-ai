// @vitest-environment node
import { describe, expect, it } from "vitest";
import { matchRoute } from "../lib/bff/allowlist";

const allowed = (method: string, path: string) => matchRoute(method, path).kind === "match";

describe("UT-WEB-10 BFF allow-list matcher", () => {
  it.each([
    ["GET", "/me"],
    ["GET", "/config"],
    ["POST", "/analyze"],
    ["GET", "/scans"],
    ["GET", "/scans/scan_01JF5W3Q8M2Z"],
    ["GET", "/scans/abc/issues"],
    ["GET", "/scans/abc/export"],
    ["POST", "/scans/abc/rescan"],
    ["DELETE", "/scans/abc"],
    ["PUT", "/issues/abc/feedback"],
    ["DELETE", "/issues/abc/feedback"],
    ["PATCH", "/preferences"],
    ["POST", "/jobs/abc/stream-token"],
    ["POST", "/uploads/token"],
    ["GET", "/integrations/github/repos/r1/branches"],
    ["DELETE", "/account/stored-code"],
    ["POST", "/client-errors"],
    ["GET", "/admin/users"],
    ["PATCH", "/admin/users/u1/disable"],
  ])("allows %s %s", (method, path) => {
    expect(allowed(method, path)).toBe(true);
  });

  it.each([
    ["GET", "/jobs/abc/events"],
    ["GET", "/uploads"],
    ["POST", "/uploads"],
    ["POST", "/webhooks/github"],
    ["GET", "/healthz"],
    ["GET", "/readyz"],
    ["GET", "/metrics"],
    ["POST", "/assist/stream"],
    ["GET", "/nope"],
    ["GET", "/"],
    ["GET", ""],
    ["POST", "/me"],
    ["DELETE", "/preferences"],
    ["PUT", "/scans/abc"],
    ["GET", "/admin"],
    ["GET", "/scans/abc/unknown"],
    ["TRACE", "/me"],
  ])("refuses %s %s", (method, path) => {
    expect(allowed(method, path)).toBe(false);
  });

  it.each([
    "/me/",
    "/scans/",
    "//me",
    "/scans//abc",
    "/scans/../me",
    "/scans/./abc",
    "/scans/%2e%2e/abc",
    "/scans/abc%2fissues",
    "/scans/abc%00",
    "/scans/abc\0",
    "/scans/abc\\issues",
    "/scans/ab c",
    "/scans/a.b",
    "/scans/abc?x=1",
    "/scans/abc#x",
    "http://evil.example/me",
    "//evil.example/me",
    "/@evil.example/me",
    `/scans/${"a".repeat(65)}`,
    "/admin/a/b/c/d/e/f/g/h/i",
    "/ME",
    "me",
    "xme",
  ])("refuses the tricky path %j", (path) => {
    expect(allowed("GET", path)).toBe(false);
  });

  it("returns a logging-safe route pattern, never the caller's IDs", () => {
    const m = matchRoute("GET", "/scans/secret_scan_id/issues");
    expect(m).toMatchObject({ kind: "match", route: "/scans/:id/issues", access: "user" });
  });

  it("marks /admin/** as admin, /config and /client-errors as guest, /analyze as flag-gated", () => {
    expect(matchRoute("GET", "/admin/users")).toMatchObject({ access: "admin" });
    expect(matchRoute("GET", "/config")).toMatchObject({ access: "guest" });
    expect(matchRoute("POST", "/client-errors")).toMatchObject({ access: "guest" });
    expect(matchRoute("POST", "/analyze")).toMatchObject({ access: "guestFlag" });
  });
});
