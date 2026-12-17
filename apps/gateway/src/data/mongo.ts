// MongoDB connection (BACKEND_ARCHITECTURE §5.2, DATABASE_SCHEMA §1, DATA_MIGRATION §2).
// One Mongoose connection per process, never the global one, so tests and the migration CLI can
// open their own. Startup fails fast; once connected, the driver reconnects by itself and a lost
// connection only turns /readyz to `down` (the process keeps running).
import mongoose, { type Connection } from "mongoose";
import type { Logger } from "../lib/logger.ts";
import type { ReadinessCheck } from "../modules/health/readiness.ts";

/** The driver's own types, through Mongoose, so there is a single MongoDB driver in the tree. */
export type Db = mongoose.mongo.Db;

/** FR-SYS-01: readiness waits at most 1 s for Mongo. */
export const MONGO_READINESS_TIMEOUT_MS = 1_000;
/** Default time to find a server at boot and for each operation. */
export const DEFAULT_SERVER_SELECTION_TIMEOUT_MS = 10_000;

export type MongoSettings = {
  uri: string;
  dbName: string;
  serverSelectionTimeoutMs?: number;
};

/** Error names that mean "the database cannot be reached" (ERROR_HANDLING §4.1). */
const UNREACHABLE = new Set([
  "MongoNetworkError",
  "MongoNetworkTimeoutError",
  "MongoServerSelectionError",
  "MongooseServerSelectionError",
  "MongoNotConnectedError",
  "MongoTopologyClosedError",
]);

export function isMongoUnreachable(err: unknown): boolean {
  return err instanceof Error && UNREACHABLE.has(err.name);
}

/** Connections being closed on purpose: their `disconnected` event is not an outage. */
const closing = new WeakSet<Connection>();

/** Closes a connection opened by `connectMongo` without logging it as a lost connection. */
export async function closeMongo(connection: Connection): Promise<void> {
  closing.add(connection);
  await connection.close();
}

/**
 * Opens a connection. Rejects when no server answers within `serverSelectionTimeoutMs`.
 * `autoIndex` and `autoCreate` are off: indexes and collections come from migrations only (IX-6).
 */
export async function connectMongo(settings: MongoSettings, logger?: Logger): Promise<Connection> {
  const connection = mongoose.createConnection(settings.uri, {
    dbName: settings.dbName,
    autoIndex: false,
    autoCreate: false,
    serverSelectionTimeoutMS:
      settings.serverSelectionTimeoutMs ?? DEFAULT_SERVER_SELECTION_TIMEOUT_MS,
  });
  if (logger) {
    connection.on("disconnected", () => {
      if (!closing.has(connection)) logger.warn("mongo_disconnected");
    });
    connection.on("reconnected", () => logger.info("mongo_reconnected"));
  }
  try {
    await connection.asPromise();
  } catch (err) {
    await closeMongo(connection).catch(() => undefined);
    throw err;
  }
  return connection;
}

/** The database handle of an open connection. */
export function dbOf(connection: Connection): Db {
  if (!connection.db) throw new Error("Mongo connection is not open");
  return connection.db;
}

/** Readiness check (≤ 1 s): fails at once while the driver reports no connection. */
export function mongoReadinessCheck(connection: Connection): ReadinessCheck {
  return {
    timeoutMs: MONGO_READINESS_TIMEOUT_MS,
    ping: async () => {
      if (connection.readyState !== mongoose.ConnectionStates.connected) {
        throw new Error("mongo not connected");
      }
      await dbOf(connection).command({ ping: 1 });
    },
  };
}
