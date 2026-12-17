// Integration helpers: one MongoDB 8 container per test file (Testcontainers, as in Compose),
// a fresh database per test, and a temporary migrations directory.
import { cpSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { MongoDBContainer, type StartedMongoDBContainer } from "@testcontainers/mongodb";
import net from "node:net";
import { GenericContainer, Wait, type StartedTestContainer } from "testcontainers";
import type { Connection } from "mongoose";
import { connectMongo, dbOf, type Db } from "../../src/data/mongo.ts";
import { createBootLogger } from "../../src/lib/logger.ts";
import { LogCapture } from "../helpers/app.ts";
import { createLogger } from "../../src/lib/logger.ts";
import { makeConfig } from "../helpers/app.ts";
import type { RunOptions } from "../../src/data/migrate.ts";

/** Same version as infra/docker-compose.yml. */
export const MONGO_IMAGE = "mongo:8.0.40";
export const REAL_MIGRATIONS = fileURLToPath(new URL("../../migrations", import.meta.url));

export async function startMongo(): Promise<StartedMongoDBContainer> {
  return new MongoDBContainer(MONGO_IMAGE).start();
}

/** A URI without a database name (the Gateway rule), directly to the single node. */
export function mongoUri(container: StartedMongoDBContainer): string {
  return `mongodb://${container.getHost()}:${container.getMappedPort(27017)}/?directConnection=true`;
}

let counter = 0;
export const freshDbName = (): string => `it_${process.pid}_${++counter}`;

export type TestDb = { connection: Connection; db: Db; dbName: string; close: () => Promise<void> };

export async function openFreshDb(uri: string, extra = ""): Promise<TestDb> {
  const dbName = freshDbName();
  const connection = await connectMongo({
    uri: uri + extra,
    dbName,
    serverSelectionTimeoutMs: 5_000,
  });
  return {
    connection,
    db: dbOf(connection),
    dbName,
    close: async () => {
      await dbOf(connection).dropDatabase();
      await connection.close();
    },
  };
}

export function runOptions(db: Db, dir: string, overrides: Partial<RunOptions> = {}): RunOptions {
  return { db, dir, log: createBootLogger(new LogCapture()), gitSha: "abcdef1", ...overrides };
}

/** A temporary migrations directory holding a copy of the real ones plus the given extra files. */
export function tempMigrations(extra: Record<string, string> = {}): string {
  const dir = mkdtempSync(join(tmpdir(), "cs-migrations-"));
  cpSync(REAL_MIGRATIONS, dir, { recursive: true });
  for (const [name, body] of Object.entries(extra)) writeFileSync(join(dir, name), body);
  return dir;
}

export const testLogger = () => {
  const logs = new LogCapture();
  return { logs, logger: createLogger(makeConfig(), logs) };
};

/** A TCP proxy to a container that can be switched off and on, on a fixed port. */
export class Proxy {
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

export async function freePort(): Promise<number> {
  const s = net.createServer();
  await new Promise<void>((r) => s.listen(0, "127.0.0.1", r));
  const { port } = s.address() as net.AddressInfo;
  await new Promise((r) => s.close(r));
  return port;
}

export async function until(check: () => Promise<boolean>, ms = 20_000): Promise<void> {
  const deadline = Date.now() + ms;
  while (!(await check())) {
    if (Date.now() > deadline) throw new Error("condition not reached in time");
    await new Promise((r) => setTimeout(r, 100));
  }
}

/** Same image and policy as infra/docker-compose.yml (`noeviction`, like production). */
export const REDIS_IMAGE = "redis:8.6.10";

export async function startRedis(): Promise<StartedTestContainer> {
  return new GenericContainer(REDIS_IMAGE)
    .withExposedPorts(6379)
    .withCommand(["redis-server", "--maxmemory", "256mb", "--maxmemory-policy", "noeviction"])
    .withWaitStrategy(Wait.forLogMessage(/Ready to accept connections/))
    .start();
}

export const redisUrl = (container: StartedTestContainer): string =>
  `redis://${container.getHost()}:${container.getMappedPort(6379)}`;
