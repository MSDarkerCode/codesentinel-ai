// @vitest-environment node
import { NextRequest } from "next/server";
import { describe, expect, it } from "vitest";
import { config, proxy } from "../proxy";

const call = (path: string, cookie?: string) =>
  proxy(new NextRequest(`http://localhost:3000${path}`, cookie ? { headers: { cookie } } : {}));
const passes = (response: Response) => response.headers.get("x-middleware-next") === "1";
const target = (response: Response) => new URL(response.headers.get("location") ?? "", "http://x");

const SESSION = "cs.session_token=abc.def";
const SECURE_SESSION = "__Secure-cs.session_token=abc.def";

describe("FR-AUTH-04 L1 route protection", () => {
  it.each([
    "/dashboard",
    "/analyze",
    "/scans/scn_1",
    "/scans/scn_1/models",
    "/history",
    "/insights",
    "/repos",
    "/repos/r1",
    "/search",
    "/settings",
    "/settings/preferences",
    "/admin",
    "/admin/users",
  ])("sends %s without a session cookie to /login?next=", (path) => {
    const response = call(path);
    expect(response.status).toBe(307);
    const login = target(response);
    expect(login.pathname).toBe("/login");
    expect(login.searchParams.get("next")).toBe(path);
    expect(response.headers.get("cache-control")).toBe("no-store");
  });

  it("returns to the same page, including its query string", () => {
    const login = target(call("/history?page=2&severity=high"));
    expect(login.searchParams.get("next")).toBe("/history?page=2&severity=high");
  });

  it.each([SESSION, SECURE_SESSION, `theme=dark; ${SESSION}; other=1`])(
    "lets a request with the session cookie through (%s)",
    (cookie) => {
      expect(passes(call("/dashboard", cookie))).toBe(true);
      expect(passes(call("/admin/users", cookie))).toBe(true);
    },
  );

  it.each([
    "theme=dark",
    "session_token=abc",
    "cs.session_data=abc",
    "other.session_token=abc",
    "cs.session_token=",
  ])("does not count %s as a session", (cookie) => {
    expect(call("/dashboard", cookie).status).toBe(307);
  });

  it.each([
    "/",
    "/login",
    "/demo",
    "/privacy",
    "/docs/errors",
    "/dashboardx",
    "/administrator",
    "/analyzer",
  ])("does not touch the public path %s", (path) => {
    expect(passes(call(path))).toBe(true);
  });

  it("builds the redirect on the request's own origin, never a supplied host", () => {
    const request = new NextRequest("http://localhost:3000/dashboard", {
      headers: { host: "evil.example", "x-forwarded-host": "evil.example" },
    });
    expect(new URL(proxy(request).headers.get("location") ?? "").origin).toBe(
      "http://localhost:3000",
    );
  });

  it("only runs for pages: not Next internals, files, Better Auth or the BFF", () => {
    const matcher = new RegExp(`^${(config.matcher[0] ?? "").replace(/^\//, "/")}$`);
    for (const path of ["/dashboard", "/history/x", "/login", "/"])
      expect(matcher.test(path)).toBe(true);
    for (const path of [
      "/_next/static/a.js",
      "/api/auth/get-session",
      "/api/bff/me",
      "/favicon.ico",
      "/logo.png",
    ])
      expect(matcher.test(path)).toBe(false);
  });
});
