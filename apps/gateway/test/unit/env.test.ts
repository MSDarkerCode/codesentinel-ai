// T-GW-001 acceptance "invalid env refuses to boot" (RV-8, ENVIRONMENT_CONFIGURATION §4).
import { spawn, spawnSync } from "node:child_process";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { ConfigError, LOCAL_SHA, loadConfig } from "../../src/config/env.ts";

const GATEWAY_ROOT = fileURLToPath(new URL("../..", import.meta.url));
const STARTED_AT = new Date("2027-01-20T09:00:00.000Z");
const VALID = { PUBLIC_WEB_URL: "http://localhost:3000" };
const DEPLOYED = {
  APP_ENV: "prod",
  PUBLIC_WEB_URL: "https://codesentinel.example",
  GIT_SHA: "4acebdd9f1c2",
  BUILT_AT: "2027-01-20T09:00:00Z",
};

function issuesOf(env: Record<string, string>): { variable: string; issue: string }[] {
  try {
    loadConfig(env, STARTED_AT);
  } catch (err) {
    if (err instanceof ConfigError) return err.issues;
    throw err;
  }
  throw new Error("configuration was accepted");
}

describe("RV-8 config/env.ts", () => {
  it("applies the documented defaults", () => {
    expect(loadConfig(VALID, STARTED_AT)).toEqual({
      appEnv: "local",
      port: 8080,
      logLevel: "info",
      trustProxyHops: 1,
      publicWebOrigin: "http://localhost:3000",
      build: { sha: LOCAL_SHA, builtAt: STARTED_AT.toISOString() },
    });
  });

  it("keeps only the origin of PUBLIC_WEB_URL and treats empty variables as unset", () => {
    const config = loadConfig(
      { PUBLIC_WEB_URL: "http://localhost:3000/some/path", LOG_LEVEL: "", PORT: "" },
      STARTED_AT,
    );
    expect(config.publicWebOrigin).toBe("http://localhost:3000");
    expect(config.logLevel).toBe("info");
    expect(config.port).toBe(8080);
  });

  it("accepts a complete prod configuration", () => {
    const config = loadConfig(DEPLOYED, STARTED_AT);
    expect(config.appEnv).toBe("prod");
    expect(config.build).toEqual({ sha: "4acebdd9f1c2", builtAt: "2027-01-20T09:00:00Z" });
  });

  it.each([
    ["PUBLIC_WEB_URL missing", {}, "PUBLIC_WEB_URL"],
    ["PUBLIC_WEB_URL not a URL", { PUBLIC_WEB_URL: "fake-not-a-url" }, "PUBLIC_WEB_URL"],
    ["PUBLIC_WEB_URL not http(s)", { PUBLIC_WEB_URL: "ftp://files.example" }, "PUBLIC_WEB_URL"],
    ["PORT not a number", { ...VALID, PORT: "eighty" }, "PORT"],
    ["PORT out of range", { ...VALID, PORT: "70000" }, "PORT"],
    ["APP_ENV unknown", { ...VALID, APP_ENV: "production" }, "APP_ENV"],
    ["LOG_LEVEL unknown", { ...VALID, LOG_LEVEL: "verbose" }, "LOG_LEVEL"],
    ["TRUST_PROXY_HOPS negative", { ...VALID, TRUST_PROXY_HOPS: "-1" }, "TRUST_PROXY_HOPS"],
    ["GIT_SHA not hex", { ...VALID, GIT_SHA: "main" }, "GIT_SHA"],
    ["BUILT_AT not a timestamp", { ...VALID, BUILT_AT: "yesterday" }, "BUILT_AT"],
  ])("rejects %s", (_name, env, variable) => {
    expect(issuesOf(env).map((i) => i.variable)).toContain(variable);
  });

  it.each(["staging", "prod"])("%s requires HTTPS and build metadata", (appEnv) => {
    expect(issuesOf({ APP_ENV: appEnv, PUBLIC_WEB_URL: "http://codesentinel.example" })).toEqual([
      { variable: "PUBLIC_WEB_URL", issue: "https_required" },
      { variable: "GIT_SHA", issue: "required_when_deployed" },
      { variable: "BUILT_AT", issue: "required_when_deployed" },
    ]);
  });

  it("names variables and problems but never their values", () => {
    const value = "fake-secret-value-123";
    try {
      loadConfig({ PUBLIC_WEB_URL: value, PORT: value, LOG_LEVEL: value }, STARTED_AT);
      expect.unreachable("configuration was accepted");
    } catch (err) {
      expect(err).toBeInstanceOf(ConfigError);
      const error = err as ConfigError;
      expect(error.message).toContain("PUBLIC_WEB_URL");
      expect(`${error.message} ${JSON.stringify(error.issues)}`).not.toContain(value);
    }
  });
});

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

  it("boots with a valid env, answers /healthz, and exits 0 on SIGTERM", async () => {
    const child = spawn(process.execPath, ["src/main.ts"], {
      cwd: GATEWAY_ROOT,
      env: childEnv({ ...VALID, PORT: "0", APP_ENV: "test" }),
      stdio: ["ignore", "pipe", "inherit"],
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
  }, 20_000);
});
