// T-GW-001 acceptance "invalid env refuses to boot" and FR-SYS-01 on the real process
// (ENVIRONMENT_CONFIGURATION §4, BACKEND_ARCHITECTURE §5.2). Spawns `node src/main.ts`.
import { spawn, spawnSync } from "node:child_process";
import { createInterface } from "node:readline";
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

describe("FR-SYS-01 the running process", () => {
  it("boots with a valid env, answers /healthz, and exits 0 on SIGTERM", async () => {
    const child = spawn(process.execPath, ["src/main.ts"], {
      cwd: GATEWAY_ROOT,
      env: childEnv({ PUBLIC_WEB_URL: "http://localhost:3000", PORT: "0", APP_ENV: "test" }),
      stdio: ["ignore", "pipe", "pipe"],
    });
    let stderr = "";
    child.stderr.on("data", (chunk: Buffer) => {
      stderr += chunk.toString();
    });
    // "close" fires after stdout is drained, so every log line has been read by then.
    const exited = new Promise<number | null>((resolve) => child.once("close", resolve));
    const lines: Record<string, unknown>[] = [];
    const port = await new Promise<number>((resolve, reject) => {
      createInterface({ input: child.stdout }).on("line", (line) => {
        const parsed = JSON.parse(line) as Record<string, unknown>;
        lines.push(parsed);
        if (parsed.msg === "server_started") resolve(parsed.port as number);
      });
      child.once("exit", () => reject(new Error("exited before listening")));
    });

    const response = await fetch(`http://127.0.0.1:${port}/healthz`);
    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({ status: "ok" });

    child.kill("SIGTERM");
    expect(await exited).toBe(0);
    expect(lines.map((l) => l.msg)).toEqual(
      expect.arrayContaining(["server_started", "shutdown_started", "shutdown_completed"]),
    );
    expect(stderr).toBe("");
  }, 20_000);
});
