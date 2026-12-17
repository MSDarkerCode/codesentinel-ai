// FR-SYS-02 and API-G-12: one error envelope, no internals; ERROR_HANDLING §7 log levels.
import { Router } from "express";
import request from "supertest";
import { describe, expect, it, vi } from "vitest";
import { AppError } from "../../src/lib/errors.ts";
import { makeApp } from "../helpers/app.ts";

const INTERNAL_DETAIL = "fake-internal-detail /srv/app/secret.ts";

/** Test-only routes mounted under /api/v1. */
function probeRouter(): Router {
  const router = Router();
  router.get("/probe/crash", () => {
    throw new Error(INTERNAL_DETAIL);
  });
  router.get("/probe/reject", async () => {
    await Promise.resolve();
    throw new Error(INTERNAL_DETAIL);
  });
  router.get("/probe/rate-limited", () => {
    throw new AppError("RATE_LIMITED", { retryAfter: 12 });
  });
  router.get("/probe/unauthenticated", () => {
    throw new AppError("UNAUTHENTICATED");
  });
  router.get("/probe/conflict", () => {
    throw new AppError("CONFLICT");
  });
  router.get("/probe/internal-with-details", () => {
    throw new AppError("INTERNAL", { query: "fake-internal-query" });
  });
  router.post("/probe/body", (_req, res) => {
    res.status(204).end();
  });
  router.get("/probe/crash-after-start", (_req, res) => {
    res.status(200).write("partial");
    throw new Error(INTERNAL_DETAIL);
  });
  return router;
}

function setup() {
  return makeApp({ v1Routers: [probeRouter()] });
}

describe("FR-SYS-02 error envelope", () => {
  it("answers a thrown error with 500 INTERNAL and no internals", async () => {
    const { app } = setup();
    for (const path of ["/api/v1/probe/crash", "/api/v1/probe/reject"]) {
      const response = await request(app).get(path);
      expect(response.status).toBe(500);
      expect(response.body).toEqual({
        error: {
          code: "INTERNAL",
          message: "Something went wrong on our side. Please try again.",
          retryable: true,
          requestId: response.headers["x-request-id"],
        },
      });
      expect(response.text).not.toContain("fake-internal-detail");
      expect(response.text).not.toMatch(/\bat\s/);
    }
  });

  it("never returns details on 5xx", async () => {
    const { app } = setup();
    const response = await request(app).get("/api/v1/probe/internal-with-details");
    expect(response.body.error.details).toBeUndefined();
    expect(response.text).not.toContain("fake-internal-query");
  });

  it("sets Retry-After and keeps safe details on 429", async () => {
    const { app } = setup();
    const response = await request(app).get("/api/v1/probe/rate-limited");
    expect(response.status).toBe(429);
    expect(response.headers["retry-after"]).toBe("12");
    expect(response.body.error).toMatchObject({
      code: "RATE_LIMITED",
      details: { retryAfter: 12 },
      retryable: true,
    });
  });

  it.each([
    ["an unknown path", "get", "/api/v1/nothing-here"],
    ["an unknown method on a probe", "post", "/healthz"],
    ["a path outside every router", "get", "/wp-admin"],
  ] as const)("answers %s with 404 NOT_FOUND", async (_name, method, path) => {
    const { app } = setup();
    const response = await request(app)[method](path);
    expect(response.status).toBe(404);
    expect(response.body.error).toMatchObject({ code: "NOT_FOUND", retryable: false });
  });

  it("answers unparseable JSON with 400 MALFORMED_JSON without quoting the body", async () => {
    const { app } = setup();
    const response = await request(app)
      .post("/api/v1/probe/body")
      .set("Content-Type", "application/json")
      .send('{"code": "fake_code_marker(');
    expect(response.status).toBe(400);
    expect(response.body.error.code).toBe("MALFORMED_JSON");
    expect(response.text).not.toContain("fake_code_marker");
  });

  it("answers a JSON body over 256 KB with 413 PAYLOAD_TOO_LARGE", async () => {
    const { app } = setup();
    const atLimit = JSON.stringify({ code: "x".repeat(256 * 1024 - 20) });
    const overLimit = JSON.stringify({ code: "x".repeat(256 * 1024) });
    const ok = await request(app)
      .post("/api/v1/probe/body")
      .set("Content-Type", "application/json")
      .send(atLimit);
    expect(ok.status).toBe(204);
    const tooBig = await request(app)
      .post("/api/v1/probe/body")
      .set("Content-Type", "application/json")
      .send(overLimit);
    expect(tooBig.status).toBe(413);
    expect(tooBig.body.error.code).toBe("PAYLOAD_TOO_LARGE");
  });
});

describe("ERROR_HANDLING §7 log levels", () => {
  it.each([
    ["/api/v1/probe/crash", "error", "INTERNAL"],
    ["/api/v1/probe/unauthenticated", "warn", "UNAUTHENTICATED"],
    ["/api/v1/probe/rate-limited", "warn", "RATE_LIMITED"],
    ["/api/v1/probe/conflict", "info", "CONFLICT"],
    ["/api/v1/nothing-here", "info", "NOT_FOUND"],
  ])("logs %s at %s with its code", async (path, level, code) => {
    const { app, logs } = setup();
    await request(app).get(path);
    const [line] = logs.named("request_failed");
    expect(line).toMatchObject({ level, code });
  });

  it("logs the error type and stack frames for 5xx, but not the exception message", async () => {
    const { app, logs } = setup();
    await request(app).get("/api/v1/probe/crash");
    const [line] = logs.named("request_failed");
    const err = line?.err as { type: string; stack: string };
    expect(err.type).toBe("Error");
    expect(err.stack).toMatch(/^\s*at /);
    expect(logs.text).not.toContain("fake-internal-detail");
  });

  it("logs no err fields for 4xx", async () => {
    const { app, logs } = setup();
    await request(app).get("/api/v1/probe/conflict");
    expect(logs.named("request_failed")[0]?.err).toBeUndefined();
  });

  it("logs a crash after the response started as a failed, aborted request at error", async () => {
    const { app, logs } = setup();
    await request(app)
      .get("/api/v1/probe/crash-after-start")
      .catch(() => undefined);
    await vi.waitFor(() => expect(logs.named("request_failed")).toHaveLength(1));
    expect(logs.named("request_failed")[0]).toMatchObject({
      level: "error",
      code: "INTERNAL",
      aborted: true,
    });
    expect(logs.named("request_completed")).toHaveLength(0);
  });
});
