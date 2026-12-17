// API-G-10 response headers (API_RESPONSE_FORMAT §4, SECURITY §4.2); SEC-17 CORS (SECURITY §4.3).
import request from "supertest";
import { describe, expect, it } from "vitest";
import { WEB_ORIGIN, makeApp } from "../helpers/app.ts";

const FOREIGN_ORIGIN = "https://fake-evil.example";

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
    expect(response.headers["content-security-policy"]).toBe(
      "default-src 'none';frame-ancestors 'none'",
    );
    expect(response.headers["referrer-policy"]).toBe("strict-origin-when-cross-origin");
    expect(response.headers["strict-transport-security"]).toBe(
      "max-age=31536000; includeSubDomains",
    );
    expect(response.headers["permissions-policy"]).toBe("camera=(), microphone=(), geolocation=()");
    expect(response.headers["x-powered-by"]).toBeUndefined();
  });
});

describe("SEC-17 CORS", () => {
  it("allows the Web origin and exposes the request ID", async () => {
    const { app } = makeApp();
    const response = await request(app).get("/healthz").set("Origin", WEB_ORIGIN);
    expect(response.headers["access-control-allow-origin"]).toBe(WEB_ORIGIN);
    expect(response.headers["access-control-expose-headers"]).toContain("X-Request-Id");
  });

  it("sends no Access-Control-Allow-Origin to a foreign origin", async () => {
    const { app } = makeApp();
    const response = await request(app).get("/healthz").set("Origin", FOREIGN_ORIGIN);
    expect(response.headers["access-control-allow-origin"]).toBeUndefined();
  });

  it("answers a Web preflight with a fixed method and header list, uncached", async () => {
    const { app } = makeApp();
    const response = await request(app)
      .options("/api/v1/uploads")
      .set("Origin", WEB_ORIGIN)
      .set("Access-Control-Request-Method", "POST")
      .set("Access-Control-Request-Headers", "x-fake-header, authorization");
    expect(response.status).toBe(204);
    expect(response.headers["access-control-allow-origin"]).toBe(WEB_ORIGIN);
    expect(response.headers["access-control-allow-methods"]).toBe("GET,POST");
    expect(response.headers["access-control-allow-headers"]).toBe(
      "Authorization,Content-Type,Idempotency-Key,X-Request-Id",
    );
    expect(response.headers["cache-control"]).toBe("no-store");
  });

  it("gives a foreign preflight no CORS grant", async () => {
    const { app } = makeApp();
    const response = await request(app)
      .options("/api/v1/uploads")
      .set("Origin", FOREIGN_ORIGIN)
      .set("Access-Control-Request-Method", "POST");
    expect(response.headers["access-control-allow-origin"]).toBeUndefined();
  });
});
