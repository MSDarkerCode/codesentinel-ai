// T-DB-001 and T-DB-002 on real processes: `migrate` is idempotent, the API boots against Mongo and
// Redis, /readyz tracks both, boot fails fast without either, and a lost Mongo connection never
// exits the process (owner decision).
import { spawn, spawnSync } from "node:child_process";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import type { StartedMongoDBContainer } from "@testcontainers/mongodb";
import type { StartedTestContainer } from "testcontainers";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import {
  connectMongo,
  dbOf,
  isMongoUnreachable,
  mongoReadinessCheck,
} from "../../src/data/mongo.ts";
import { Types } from "mongoose";
import { userLimitsModel } from "../../src/data/models/userLimits.ts";
import { connectRedis } from "../../src/data/redis.ts";
import { normalize } from "../../src/http/middleware/error.ts";
import { checkReadiness } from "../../src/modules/health/readiness.ts";
import { ISSUER, TestIdp } from "../helpers/idp.ts";
import {
  freePort,
  freshDbName,
  mongoUri,
  Proxy,
  redisUrl,
  startMongo,
  startRedis,
  until,
} from "./helpers.ts";

const ROOT = fileURLToPath(new URL("../..", import.meta.url));
let container: StartedMongoDBContainer;
let redisContainer: StartedTestContainer;

beforeAll(async () => {
  [container, redisContainer] = await Promise.all([startMongo(), startRedis()]);
});
afterAll(async () => {
  await Promise.all([container.stop(), redisContainer.stop()]);
});

const env = (vars: Record<string, string>): NodeJS.ProcessEnv => ({
  PATH: process.env.PATH,
  ...vars,
});

function cli(command: string, vars: Record<string, string>) {
  const result = spawnSync(process.execPath, ["src/data/migrate-cli.ts", command], {
    cwd: ROOT,
    env: env(vars),
    encoding: "utf8",
    timeout: 30_000,
  });
  const lines = result.stdout
    .split("\n")
    .filter((l) => l.startsWith("{"))
    .map((l) => JSON.parse(l) as Record<string, unknown>);
  return { status: result.status, stdout: result.stdout, stderr: result.stderr, lines };
}

describe("T-DB-001 acceptance: `pnpm migrate` is idempotent and creates the indexes", () => {
  it("applies on the first run, reports up to date on the second, status shows applied", () => {
    const vars = { APP_ENV: "test", MONGODB_URI: mongoUri(container), MONGODB_DB: freshDbName() };
    const first = cli("up", vars);
    expect(first.status).toBe(0);
    expect(first.lines.map((l) => l.msg)).toEqual(
      expect.arrayContaining(["migration_applied", "migrations_applied"]),
    );
    const second = cli("up", vars);
    expect(second.status).toBe(0);
    expect(second.lines.map((l) => l.msg)).toContain("migrations_up_to_date");
    expect(second.lines.map((l) => l.msg)).not.toContain("migration_applied");
    expect(cli("status", vars).stdout).toContain("applied  0001_base_collections");
  });

  it("uses MONGODB_MIGRATE_URI when set, and never prints a connection string", () => {
    const uri = mongoUri(container);
    const r = cli("up", {
      APP_ENV: "test",
      MONGODB_URI: "mongodb://127.0.0.1:1",
      MONGODB_MIGRATE_URI: uri,
      MONGODB_DB: freshDbName(),
    });
    expect(r.status).toBe(0);
    expect(r.stdout + r.stderr).not.toContain(uri);
  });

  it("a deployed environment never migrates with the runtime user's MONGODB_URI", () => {
    for (const appEnv of ["preview", "staging", "prod"]) {
      const r = cli("up", { APP_ENV: appEnv, MONGODB_URI: mongoUri(container) });
      expect(r.status).toBe(1);
      expect(r.stderr).toContain("MONGODB_MIGRATE_URI (required)");
    }
  });

  it("down is refused in staging and prod", () => {
    for (const appEnv of ["staging", "prod"]) {
      const r = cli("down", { APP_ENV: appEnv, MONGODB_MIGRATE_URI: mongoUri(container) });
      expect(r.status).toBe(1);
      expect(r.stderr).toContain("local and test only");
    }
  });

  it("rejects a database name inside the URI", () => {
    const r = cli("up", {
      APP_ENV: "test",
      MONGODB_URI: `${mongoUri(container).replace("/?", "/appdb?")}`,
    });
    expect(r.status).toBe(1);
    expect(r.stderr).toContain("MONGODB_URI");
  });
});

async function startApi(
  uri: string,
  redis: string,
  dbName = freshDbName(),
  extraEnv: Record<string, string> = {},
) {
  const child = spawn(process.execPath, ["src/main.ts"], {
    cwd: ROOT,
    env: env({
      APP_ENV: "test",
      PUBLIC_WEB_URL: "http://localhost:3000",
      PORT: "0",
      MONGODB_URI: uri,
      MONGODB_DB: dbName,
      REDIS_URL: redis,
      REDIS_CONNECT_TIMEOUT_MS: "500",
      ...extraEnv,
    }),
    stdio: ["ignore", "pipe", "pipe"],
  });
  let stderr = "";
  child.stderr.on("data", (c: Buffer) => (stderr += c.toString()));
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
  return { child, port, exited, lines, stderr: () => stderr };
}

describe("FR-SYS-01 the running API process with Mongo and Redis", () => {
  it("boots, reports mongo and redis ok on /readyz, and exits 0 on SIGTERM", async () => {
    const api = await startApi(mongoUri(container), redisUrl(redisContainer));
    expect((await fetch(`http://127.0.0.1:${api.port}/healthz`)).status).toBe(200);
    const ready = await fetch(`http://127.0.0.1:${api.port}/readyz`);
    // ML has no check yet (T-GW-004); ML down keeps the Gateway ready in degraded mode.
    expect(ready.status).toBe(200);
    expect(await ready.json()).toMatchObject({ mongo: "ok", redis: "ok", ml: "down" });
    api.child.kill("SIGTERM");
    expect(await api.exited).toBe(0);
    expect(api.lines.map((l) => l.msg)).toEqual(
      expect.arrayContaining(["server_started", "shutdown_started", "shutdown_completed"]),
    );
    expect(api.stderr()).toBe("");
    // A deliberate shutdown is not logged as a lost connection.
    expect(api.lines.map((l) => l.msg)).not.toContain("mongo_disconnected");
    expect(api.lines.map((l) => l.msg)).not.toContain("redis_disconnected");
    const logged = JSON.stringify(api.lines);
    expect(logged).not.toContain(mongoUri(container));
    expect(logged).not.toContain(redisUrl(redisContainer));
  }, 40_000);

  it("FR-AUTH-07 rebuilds cs:auth:deny from user_limits.disabled before listening", async () => {
    const dbName = freshDbName();
    const seed = await connectMongo({
      uri: mongoUri(container),
      dbName,
      serverSelectionTimeoutMs: 5_000,
    });
    await userLimitsModel(seed).create([
      { userId: "usr_off", disabled: true },
      { userId: "usr_on", disabled: false },
    ]);
    await seed.close();
    const redis = await connectRedis({ url: redisUrl(redisContainer) });
    await redis.cmd.sadd("cs:auth:deny", "usr_stale");

    const api = await startApi(mongoUri(container), redisUrl(redisContainer), dbName);
    const rebuilt = api.lines.findIndex((l) => l.msg === "denylist_rebuilt");
    expect(rebuilt).toBeGreaterThanOrEqual(0);
    expect(rebuilt).toBeLessThan(api.lines.findIndex((l) => l.msg === "server_started"));
    expect(api.lines[rebuilt]).toMatchObject({ count: 1 });
    expect(await redis.cmd.smembers("cs:auth:deny")).toEqual(["usr_off"]);
    // Only a count is logged, never a user ID.
    expect(JSON.stringify(api.lines)).not.toContain("usr_off");

    api.child.kill("SIGTERM");
    expect(await api.exited).toBe(0);
    await redis.cmd.del("cs:auth:deny");
    await redis.close();
  }, 40_000);

  it("T-GW-002 serves /me and /config through the real wiring, with a user JWT from a JWKS", async () => {
    const idp = new TestIdp();
    await idp.start();
    const dbName = freshDbName();
    const seed = await connectMongo({
      uri: mongoUri(container),
      dbName,
      serverSelectionTimeoutMs: 5_000,
    });
    const _id = new Types.ObjectId();
    await dbOf(seed)
      .collection("user")
      .insertOne({ _id, name: "Wired User", email: "wired@example.com", role: "user" });
    await seed.close();

    const api = await startApi(mongoUri(container), redisUrl(redisContainer), dbName, {
      PUBLIC_WEB_URL: ISSUER,
      JWKS_URL: idp.url,
    });
    const base = `http://127.0.0.1:${api.port}/api/v1`;
    const token = await idp.mint({ sub: _id.toHexString() });

    expect((await fetch(`${base}/me`)).status).toBe(401);
    const me = await fetch(`${base}/me`, { headers: { authorization: `Bearer ${token}` } });
    expect(me.status).toBe(200);
    expect(await me.json()).toMatchObject({
      user: { id: _id.toHexString(), name: "Wired User", role: "user" },
      preferences: { theme: "system" },
      recent: [],
    });
    const config = await fetch(`${base}/config`);
    expect(config.status).toBe(200);
    expect(await config.json()).toMatchObject({ flags: { guestMode: true, prBot: false } });

    api.child.kill("SIGTERM");
    expect(await api.exited).toBe(0);
    // Neither the token nor the email reaches the logs.
    const logged = JSON.stringify(api.lines);
    expect(logged).not.toContain(token);
    expect(logged).not.toContain("wired@example.com");
    await idp.stop();
  }, 40_000);

  it("T-DB-002 fails fast with redis_unavailable, closing Mongo, when no Redis answers", () => {
    const result = spawnSync(process.execPath, ["src/main.ts"], {
      cwd: ROOT,
      env: env({
        APP_ENV: "test",
        PUBLIC_WEB_URL: "http://localhost:3000",
        PORT: "0",
        MONGODB_URI: mongoUri(container),
        MONGODB_DB: freshDbName(),
        REDIS_URL: "redis://:fake-pw-123@127.0.0.1:1",
        REDIS_CONNECT_TIMEOUT_MS: "300",
      }),
      encoding: "utf8",
      timeout: 20_000,
    });
    // status 1 (not a kill by the timeout) shows no open handle kept the process alive.
    expect(result.status).toBe(1);
    const last = result.stdout.trim().split("\n").at(-1) ?? "";
    expect(JSON.parse(last)).toMatchObject({ level: "fatal", msg: "redis_unavailable" });
    expect(result.stdout).not.toContain("server_started");
    expect(result.stdout + result.stderr).not.toContain("fake-pw-123");
  });
});

describe("T-DB-001 a lost connection does not exit the process", () => {
  it("/readyz mongo goes down, operations map to DEPENDENCY_UNAVAILABLE, and the driver reconnects", async () => {
    const proxy = new Proxy(await freePort(), {
      host: container.getHost(),
      port: container.getMappedPort(27017),
    });
    await proxy.start();
    // A short heartbeat makes the driver notice the outage and the recovery quickly.
    const uri = `mongodb://127.0.0.1:${proxy.port}/?directConnection=true&heartbeatFrequencyMS=500`;
    const connection = await connectMongo({
      uri,
      dbName: freshDbName(),
      serverSelectionTimeoutMs: 1_000,
    });
    const check = { mongo: mongoReadinessCheck(connection) };
    const mongoStatus = async () => (await checkReadiness(check)).status.mongo;
    try {
      expect(await mongoStatus()).toBe("ok");

      await proxy.stop();
      await until(async () => (await mongoStatus()) === "down");
      const failure = await dbOf(connection)
        .collection("probe")
        .findOne({})
        .catch((e: unknown) => e);
      expect(isMongoUnreachable(failure)).toBe(true);
      expect(normalize(failure).code).toBe("DEPENDENCY_UNAVAILABLE");

      await proxy.start();
      await until(async () => (await mongoStatus()) === "ok");
      expect(await dbOf(connection).collection("probe").findOne({})).toBeNull();
    } finally {
      await connection.close();
      await proxy.stop();
    }
  }, 60_000);
});
