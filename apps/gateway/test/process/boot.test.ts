// T-GW-001 acceptance "invalid env refuses to boot" and FR-SYS-01 on the real process
// (ENVIRONMENT_CONFIGURATION §4, BACKEND_ARCHITECTURE §5.2). Spawns `node src/main.ts`. The running
// process with a live Mongo (FR-SYS-01) is tested in test/integration/boot.test.ts.
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const GATEWAY_ROOT = fileURLToPath(new URL("../..", import.meta.url));

/** A minimal environment, so nothing from the developer's shell leaks into the child. */
function childEnv(vars: Record<string, string>): NodeJS.ProcessEnv {
  return { PATH: process.env.PATH, ...vars };
}

describe("T-GW-001 acceptance: the process refuses to boot on invalid env", () => {
  it("exits 1 with a config_invalid line and never starts listening", () => {
    const result = spawnSync(process.execPath, ["src/main.ts"], {
      cwd: GATEWAY_ROOT,
      env: childEnv({ APP_ENV: "prod", PUBLIC_WEB_URL: "http://fake.example", PORT: "0" }),
      encoding: "utf8",
      timeout: 15_000,
    });
    expect(result.status).toBe(1);
    const lines = result.stdout
      .trim()
      .split("\n")
      .map((l) => JSON.parse(l) as Record<string, unknown>);
    expect(lines).toHaveLength(1);
    expect(lines[0]).toMatchObject({
      level: "fatal",
      msg: "config_invalid",
      service: "gateway-api",
    });
    expect(result.stdout).not.toContain("server_started");
  });

  it("env:check reports the problem without the value and exits 1", () => {
    const result = spawnSync(process.execPath, ["src/config/check.ts"], {
      cwd: GATEWAY_ROOT,
      env: childEnv({ PUBLIC_WEB_URL: "fake-not-a-url" }),
      encoding: "utf8",
      timeout: 15_000,
    });
    expect(result.status).toBe(1);
    expect(result.stderr).toContain("PUBLIC_WEB_URL");
    expect(result.stderr).not.toContain("fake-not-a-url");
  });
});

describe("T-DB-001 fail fast at boot", () => {
  it("exits 1 with mongo_unavailable, never listening, when no Mongo server answers", () => {
    const result = spawnSync(process.execPath, ["src/main.ts"], {
      cwd: GATEWAY_ROOT,
      env: childEnv({
        PUBLIC_WEB_URL: "http://localhost:3000",
        PORT: "0",
        APP_ENV: "test",
        // Nothing listens on port 1; the 300 ms timeout keeps the test fast.
        MONGODB_URI: "mongodb://127.0.0.1:1",
        REDIS_URL: "redis://127.0.0.1:1",
        MONGODB_SERVER_SELECTION_TIMEOUT_MS: "300",
      }),
      encoding: "utf8",
      timeout: 15_000,
    });
    expect(result.status).toBe(1);
    const lines = result.stdout
      .trim()
      .split("\n")
      .map((l) => JSON.parse(l) as Record<string, unknown>);
    expect(lines.at(-1)).toMatchObject({ level: "fatal", msg: "mongo_unavailable" });
    expect(result.stdout).not.toContain("server_started");
    expect(result.stdout).not.toContain("127.0.0.1:1");
  });
});
