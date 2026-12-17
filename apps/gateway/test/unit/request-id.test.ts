// FR-SYS-03: a request ID is attached at the edge and appears in the response, errors and logs.
import request from "supertest";
import { describe, expect, it } from "vitest";
import { makeApp } from "../helpers/app.ts";

const GENERATED = /^req_[0-9a-f]{24}$/;

describe("FR-SYS-03 request ID", () => {
  it("keeps a well-formed X-Request-Id and echoes it", async () => {
    const { app, logs } = makeApp();
    const response = await request(app).get("/healthz").set("X-Request-Id", "req_01JF5W3Q8M2Z");
    expect(response.headers["x-request-id"]).toBe("req_01JF5W3Q8M2Z");
    expect(logs.named("request_completed")[0]?.requestId).toBe("req_01JF5W3Q8M2Z");
  });

  it.each([
    ["too long", "a".repeat(65)],
    ["with spaces", "req 1"],
    ["with header-injection characters", "req_1;fake=1"],
  ])("replaces an ID that is %s", async (_name, value) => {
    const { app } = makeApp();
    const response = await request(app).get("/healthz").set("X-Request-Id", value);
    expect(response.headers["x-request-id"]).toMatch(GENERATED);
  });

  it("generates a different ID for each request without one", async () => {
    const { app } = makeApp();
    const first = await request(app).get("/healthz");
    const second = await request(app).get("/healthz");
    expect(first.headers["x-request-id"]).toMatch(GENERATED);
    expect(second.headers["x-request-id"]).not.toBe(first.headers["x-request-id"]);
  });

  it("puts the same ID in the header, the error body and the log line", async () => {
    const { app, logs } = makeApp();
    const response = await request(app).get("/api/v1/missing").set("X-Request-Id", "req_trace_1");
    expect(response.headers["x-request-id"]).toBe("req_trace_1");
    expect(response.body.error.requestId).toBe("req_trace_1");
    expect(logs.named("request_failed")[0]?.requestId).toBe("req_trace_1");
  });
});
