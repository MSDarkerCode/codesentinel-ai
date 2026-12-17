// LOGGING_MONITORING §3: JSON fields, levels and mandatory redaction.
import { Router } from "express";
import request from "supertest";
import { describe, expect, it } from "vitest";
import { createLogger, REDACTED } from "../../src/lib/logger.ts";
import { LogCapture, makeApp, makeConfig } from "../helpers/app.ts";

const ISO = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/;

function itemsRouter(): Router {
  const router = Router();
  router.get("/items/:itemId", (_req, res) => {
    res.status(204).end();
  });
  router.post("/items", (_req, res) => {
    res.status(204).end();
  });
  return router;
}

describe("FR-SYS-03 request log lines (LOGGING_MONITORING §3.1–3.2)", () => {
  it("carry the standard fields and the route template", async () => {
    const { app, logs } = makeApp({ v1Routers: [itemsRouter()] });
    await request(app).get("/api/v1/items/fake-item-id-123").set("X-Request-Id", "req_fields");
    const [line] = logs.named("request_completed");
    expect(line).toMatchObject({
      level: "info",
      service: "gateway-api",
      env: "test",
      version: "0.0.0+0000000",
      msg: "request_completed",
      requestId: "req_fields",
      http: { method: "GET", route: "/api/v1/items/:itemId", status: 204 },
    });
    expect(line?.ts).toMatch(ISO);
    expect(typeof (line?.http as { durationMs: unknown }).durationMs).toBe("number");
    expect(logs.text).not.toContain("fake-item-id-123");
  });

  it("log unmatched routes as 'unmatched', not the raw path", async () => {
    const { app, logs } = makeApp();
    await request(app).get("/api/v1/fake-path-segment");
    expect(logs.named("request_failed")[0]?.http).toMatchObject({
      route: "unmatched",
      status: 404,
    });
    expect(logs.text).not.toContain("fake-path-segment");
  });
});

describe("SEC-09 log redaction (LOGGING_MONITORING §3.4)", () => {
  it("a request carrying code and tokens produces log lines with none of them", async () => {
    const { app, logs } = makeApp({ v1Routers: [itemsRouter()] });
    const secrets = [
      "fake-stream-token-123",
      "fake-jwt-456",
      "fake-cookie-789",
      "fake_code_marker",
    ];
    await request(app)
      .post("/api/v1/items?st=fake-stream-token-123")
      .set("Authorization", "Bearer fake-jwt-456")
      .set("Cookie", "session=fake-cookie-789")
      .send({ code: "strcpy(fake_code_marker, input);" });
    await request(app)
      .post("/api/v1/unknown?st=fake-stream-token-123")
      .set("Authorization", "Bearer fake-jwt-456")
      .send({ code: "fake_code_marker" });
    expect(logs.lines.length).toBeGreaterThanOrEqual(2);
    for (const secret of secrets) expect(logs.text).not.toContain(secret);
  });

  it("redacts sensitive keys passed to the logger directly, but keeps the error code", () => {
    const logs = new LogCapture();
    const logger = createLogger(makeConfig(), logs);
    logger.info(
      {
        code: "NOT_FOUND",
        token: "fake-token",
        password: "fake-password",
        headers: { authorization: "Bearer fake-jwt" },
        analysis: { code: "fake_code", snippet: "fake_snippet", apiKey: "fake-key" },
        url: "/api/v1/stream?st=fake-stream",
        user: { email: "fake-person@example.com", accessToken: "fake-access" },
      },
      "probe",
    );
    const [line] = logs.named("probe");
    expect(line).toMatchObject({
      code: "NOT_FOUND",
      token: REDACTED,
      password: REDACTED,
      headers: REDACTED,
      analysis: { code: REDACTED, snippet: REDACTED, apiKey: REDACTED },
      url: REDACTED,
      user: { email: REDACTED, accessToken: REDACTED },
    });
    expect(logs.text).not.toMatch(
      /fake[-_](token|password|jwt|code|snippet|key|stream|person|access)/,
    );
  });

  it("uses level names, not numbers", () => {
    const logs = new LogCapture();
    createLogger(makeConfig(), logs).warn("probe");
    expect(logs.named("probe")[0]?.level).toBe("warn");
  });
});
