// Integration helpers: one MongoDB 8 container per test file (Testcontainers, as in Compose),
// a fresh database per test, and a temporary migrations directory.
import { cpSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { MongoDBContainer, type StartedMongoDBContainer } from "@testcontainers/mongodb";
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
