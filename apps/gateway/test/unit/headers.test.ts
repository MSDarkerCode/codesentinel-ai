// API-G-10: X-Request-Id echoed, Cache-Control: no-store, security headers; CORS for the Web only.
import request from "supertest";
import { describe, expect, it } from "vitest";
import { WEB_ORIGIN, makeApp } from "../helpers/app.ts";

describe("API-G-10 response headers", () => {
  it.each([
    ["a success", "/healthz"],
    ["an error", "/api/v1/nothing-here"],
  ])("are set on %s", async (_name, path) => {
    const { app } = makeApp();
    const response = await request(app).get(path);
    expect(response.headers["x-request-id"]).toBeDefined();
    expect(response.headers["cache-control"]).toBe("no-store");
    expect(response.headers["content-type"]).toBe("application/json; charset=utf-8");
    expect(response.headers["x-content-type-options"]).toBe("nosniff");
    expect(response.headers["referrer-policy"]).toBe("no-referrer");
    expect(response.headers["x-powered-by"]).toBeUndefined();
  });
});

describe("BACKEND_ARCHITECTURE §5 #4 CORS", () => {
  it("allows the Web origin and exposes the request ID", async () => {
    const { app } = makeApp();
    const response = await request(app).get("/healthz").set("Origin", WEB_ORIGIN);
    expect(response.headers["access-control-allow-origin"]).toBe(WEB_ORIGIN);
    expect(response.headers["access-control-expose-headers"]).toContain("X-Request-Id");
  });

  it("never allows another origin", async () => {
    const { app } = makeApp();
    const response = await request(app).get("/healthz").set("Origin", "https://fake-evil.example");
    expect(response.headers["access-control-allow-origin"]).not.toBe("https://fake-evil.example");
  });

  it("answers a preflight from the Web origin", async () => {
    const { app } = makeApp();
    const response = await request(app)
      .options("/api/v1/analyze")
      .set("Origin", WEB_ORIGIN)
      .set("Access-Control-Request-Method", "POST");
    expect(response.status).toBe(204);
    expect(response.headers["access-control-allow-origin"]).toBe(WEB_ORIGIN);
  });
});
