// T-GW-001 acceptance "health endpoints respond" (FR-SYS-01, API_SPECIFICATION §2.8).
import request from "supertest";
import { describe, expect, it } from "vitest";
import {
  checkReadiness,
  readinessProbe,
  type ReadinessCheck,
} from "../../src/modules/health/readiness.ts";
import { BUILT_AT, allOk, downCheck, makeApp, okCheck } from "../helpers/app.ts";

/** A dependency that never answers; it must count as down once its timeout passes. */
function hangingCheck(onAbort: () => void): ReadinessCheck {
  return {
    timeoutMs: 20,
    ping: (signal) =>
      new Promise<void>(() => {
        signal.addEventListener("abort", onAbort);
      }),
  };
}

describe("FR-SYS-01 /healthz", () => {
  it("answers 200 {status: ok} while the process runs, whatever the dependencies", async () => {
    const { app } = makeApp({ readinessChecks: {} });
    const response = await request(app).get("/healthz");
    expect(response.status).toBe(200);
    expect(response.body).toEqual({ status: "ok" });
  });
});

describe("FR-SYS-01 /readyz", () => {
  it("is 200 when MongoDB, Redis and ML respond", async () => {
    const { app } = makeApp({ readinessChecks: allOk });
    const response = await request(app).get("/readyz");
    expect(response.status).toBe(200);
    expect(response.body).toEqual({ mongo: "ok", redis: "ok", ml: "ok" });
  });

  it("stays 200 with ML down (degraded mode, BACKEND_ARCHITECTURE §5.2)", async () => {
    const { app } = makeApp({ readinessChecks: { ...allOk, ml: downCheck } });
    const response = await request(app).get("/readyz");
    expect(response.status).toBe(200);
    expect(response.body).toEqual({ mongo: "ok", redis: "ok", ml: "down" });
  });

  it.each(["mongo", "redis"] as const)("is 503 when %s is down", async (name) => {
    const { app } = makeApp({ readinessChecks: { ...allOk, [name]: downCheck } });
    const response = await request(app).get("/readyz");
    expect(response.status).toBe(503);
    expect(response.body[name]).toBe("down");
  });

  it("reports every dependency down until its task registers a check", async () => {
    const { app } = makeApp({ readinessChecks: {} });
    const response = await request(app).get("/readyz");
    expect(response.status).toBe(503);
    expect(response.body).toEqual({ mongo: "down", redis: "down", ml: "down" });
  });

  it("counts a check that exceeds its timeout as down and aborts it", async () => {
    let aborted = false;
    const readiness = await checkReadiness({
      mongo: okCheck,
      redis: hangingCheck(() => {
        aborted = true;
      }),
      ml: okCheck,
    });
    expect(readiness).toEqual({ ready: false, status: { mongo: "ok", redis: "down", ml: "ok" } });
    expect(aborted).toBe(true);
  });
});

describe("FR-SYS-01 /readyz result sharing (public probe, no amplification)", () => {
  function countingCheck(): ReadinessCheck & { calls: number } {
    const check = {
      calls: 0,
      timeoutMs: 1000,
      ping: async () => {
        check.calls += 1;
      },
    };
    return check;
  }

  it("runs one check per dependency for concurrent calls", async () => {
    const mongo = countingCheck();
    const probe = readinessProbe({ mongo, redis: okCheck, ml: okCheck }, () => 0);
    await Promise.all(Array.from({ length: 10 }, () => probe()));
    expect(mongo.calls).toBe(1);
  });

  it("reuses a result until the cache window passes", async () => {
    const mongo = countingCheck();
    let now = 0;
    const probe = readinessProbe({ mongo }, () => now, 1000);
    await probe();
    now = 999;
    await probe();
    expect(mongo.calls).toBe(1);
    now = 1000;
    await probe();
    expect(mongo.calls).toBe(2);
  });
});

describe("FR-SYS-01 /version (DEPLOYMENT §5)", () => {
  it("returns the build SHA, build time and the model set", async () => {
    const { app } = makeApp({
      config: { build: { sha: "4acebdd9f1c2", builtAt: BUILT_AT } },
      modelSet: "2027.01.0",
    });
    const response = await request(app).get("/version");
    expect(response.status).toBe(200);
    expect(response.body).toEqual({
      sha: "4acebdd9f1c2",
      modelSet: "2027.01.0",
      builtAt: BUILT_AT,
    });
  });

  it("returns modelSet null before the ML service has reported one", async () => {
    const { app } = makeApp();
    expect((await request(app).get("/version")).body.modelSet).toBeNull();
  });
});
