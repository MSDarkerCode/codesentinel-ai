// T-DB-001 acceptance on real processes: `migrate` is idempotent, the API boots against Mongo,
// /readyz tracks the connection, and a lost connection never exits the process (owner decision).
import { spawn, spawnSync } from "node:child_process";
import net from "node:net";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import type { StartedMongoDBContainer } from "@testcontainers/mongodb";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import {
  connectMongo,
  dbOf,
  isMongoUnreachable,
  mongoReadinessCheck,
} from "../../src/data/mongo.ts";
import { normalize } from "../../src/http/middleware/error.ts";
import { checkReadiness } from "../../src/modules/health/readiness.ts";
import { freshDbName, mongoUri, startMongo } from "./helpers.ts";

const ROOT = fileURLToPath(new URL("../..", import.meta.url));
let container: StartedMongoDBContainer;

beforeAll(async () => {
  container = await startMongo();
});
afterAll(async () => {
  await container.stop();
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

async function startApi(uri: string) {
  const child = spawn(process.execPath, ["src/main.ts"], {
    cwd: ROOT,
    env: env({
      APP_ENV: "test",
      PUBLIC_WEB_URL: "http://localhost:3000",
      PORT: "0",
      MONGODB_URI: uri,
      MONGODB_DB: freshDbName(),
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

describe("FR-SYS-01 the running API process with Mongo", () => {
  it("boots, answers /healthz, reports mongo ok on /readyz, and exits 0 on SIGTERM", async () => {
    const api = await startApi(mongoUri(container));
    expect((await fetch(`http://127.0.0.1:${api.port}/healthz`)).status).toBe(200);
    const ready = await fetch(`http://127.0.0.1:${api.port}/readyz`);
    // Redis and ML have no checks yet (T-DB-002, T-GW-004), so the Gateway is not ready as a whole.
    expect(ready.status).toBe(503);
    expect(await ready.json()).toMatchObject({ mongo: "ok", redis: "down", ml: "down" });
    api.child.kill("SIGTERM");
    expect(await api.exited).toBe(0);
    expect(api.lines.map((l) => l.msg)).toEqual(
      expect.arrayContaining(["server_started", "shutdown_started", "shutdown_completed"]),
    );
    expect(api.stderr()).toBe("");
    expect(JSON.stringify(api.lines)).not.toContain(mongoUri(container));
  }, 40_000);
});

/** A TCP proxy to Mongo that can be switched off and on, on a fixed port. */
class Proxy {
  private server: net.Server | undefined;
  private sockets = new Set<net.Socket>();
  readonly port: number;
  private readonly target: { host: string; port: number };
  constructor(port: number, target: { host: string; port: number }) {
    this.port = port;
    this.target = target;
  }
  start(): Promise<void> {
    const server = net.createServer((client) => {
      const upstream = net.connect(this.target);
      for (const s of [client, upstream]) {
        this.sockets.add(s);
        s.on("error", () => s.destroy());
        s.on("close", () => this.sockets.delete(s));
      }
      client.pipe(upstream).pipe(client);
    });
    this.server = server;
    return new Promise((resolve) => server.listen(this.port, "127.0.0.1", resolve));
  }
  stop(): Promise<void> {
    for (const s of this.sockets) s.destroy();
    return new Promise((resolve) => (this.server ? this.server.close(() => resolve()) : resolve()));
  }
}

async function freePort(): Promise<number> {
  const s = net.createServer();
  await new Promise<void>((r) => s.listen(0, "127.0.0.1", r));
  const { port } = s.address() as net.AddressInfo;
  await new Promise((r) => s.close(r));
  return port;
}

async function until(check: () => Promise<boolean>, ms = 20_000): Promise<void> {
  const deadline = Date.now() + ms;
  while (!(await check())) {
    if (Date.now() > deadline) throw new Error("condition not reached in time");
    await new Promise((r) => setTimeout(r, 100));
  }
}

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
