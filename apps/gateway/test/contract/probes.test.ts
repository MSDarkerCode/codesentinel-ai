// API-G-01: responses validate against packages/contracts/gateway.yaml (contract harness).
import { validateResponse, validateSchema } from "contracts/harness";
import request from "supertest";
import { describe, expect, it } from "vitest";
import { allOk, downCheck, makeApp } from "../helpers/app.ts";

describe("API-G-01 operational routes match gateway.yaml", () => {
  it.each([
    ["/healthz", allOk, 200],
    ["/readyz", allOk, 200],
    ["/readyz", { ...allOk, ml: downCheck }, 200],
    ["/readyz", { ...allOk, redis: downCheck }, 503],
    ["/readyz", {}, 503],
    ["/version", allOk, 200],
  ] as const)("GET %s (%#) validates", async (path, readinessChecks, status) => {
    const { app } = makeApp({ readinessChecks });
    const response = await request(app).get(path);
    expect(response.status).toBe(status);
    const result = validateResponse({
      contract: "gateway",
      method: "get",
      path,
      status,
      body: response.body,
      mediaType: response.headers["content-type"],
    });
    expect(result.errors).toEqual([]);
    // Documented response headers (X-Request-Id, Cache-Control: no-store).
    expect(response.headers["x-request-id"]).toMatch(/^[A-Za-z0-9_-]{1,64}$/);
    expect(response.headers["cache-control"]).toBe("no-store");
  });
});

describe("FR-SYS-02 error responses match the ErrorEnvelope schema", () => {
  it.each([
    ["404", "get", "/api/v1/nothing-here", undefined],
    ["400", "post", "/api/v1/anything", '{"broken": '],
  ] as const)("%s envelope validates", async (_status, method, path, body) => {
    const { app } = makeApp();
    const call = request(app)[method](path).set("Content-Type", "application/json");
    const response = body === undefined ? await call : await call.send(body);
    expect(validateSchema("gateway", "ErrorEnvelope", response.body).errors).toEqual([]);
  });
});
