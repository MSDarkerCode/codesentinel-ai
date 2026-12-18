// API process entry (BACKEND_ARCHITECTURE §5.2): validate config → connect Mongo → connect → graceful
// Redis → listen → graceful shutdown. The ML connection joins the start sequence in T-GW-004.
import type { Server } from "node:http";
import type { AddressInfo } from "node:net";
import type { Connection } from "mongoose";
import { createApp } from "./app.ts";
import { ConfigError, loadConfig, type Config } from "./config/env.ts";
import { closeMongo, connectMongo, dbOf, mongoReadinessCheck } from "./data/mongo.ts";
import { connectRedis, redisReadinessCheck, type RedisClients } from "./data/redis.ts";
import { createBootLogger, createLogger, errorFields, type Logger } from "./lib/logger.ts";
import { systemClock } from "./lib/time.ts";
import { preferencesModel } from "./data/models/preferences.ts";
import { userLimitsModel } from "./data/models/userLimits.ts";
import { createUsersReader } from "./data/users.ts";
import { v1Router } from "./http/routes/v1/index.ts";
import { createAccount } from "./modules/account/me.ts";
import { createPreferences } from "./modules/preferences/preferences.ts";
import { createKeys } from "./data/keys.ts";
import { createDenylist } from "./modules/auth/denylist.ts";
import { createDisabledUsers } from "./modules/auth/disabled-users.ts";
import { createUserJwtVerifier } from "./modules/auth/jwt.ts";
import { readinessProbe } from "./modules/health/readiness.ts";

/** In-flight requests get this long to finish after SIGTERM. */
const SHUTDOWN_GRACE_MS = 25_000;
/** At most one `jwks_fetch_failed` line per this long (the JWKS cooldown is 30 s). */
const JWKS_LOG_INTERVAL_MS = 30_000;

function throttle(fn: () => void, intervalMs: number): () => void {
  let last = 0;
  return () => {
    const now = Date.now();
    if (now - last < intervalMs) return;
    last = now;
    fn();
  };
}

function crash(logger: Logger, msg: string, err: unknown): never {
  logger.fatal({ err: errorFields(err, true) }, msg);
  process.exit(1);
}

type Stores = { mongo: Connection; redis: RedisClients };

function shutdown(server: Server, stores: Stores, logger: Logger, signal: string): void {
  logger.info({ signal }, "shutdown_started");
  const force = setTimeout(() => {
    logger.warn("shutdown_forced");
    server.closeAllConnections();
  }, SHUTDOWN_GRACE_MS).unref();
  server.close(() => {
    clearTimeout(force);
    Promise.all([
      closeMongo(stores.mongo).catch((err: unknown) => {
        logger.warn({ err: errorFields(err, false) }, "mongo_close_failed");
      }),
      stores.redis.close().catch((err: unknown) => {
        logger.warn({ err: errorFields(err, false) }, "redis_close_failed");
      }),
    ]).finally(() => logger.info("shutdown_completed"));
  });
  server.closeIdleConnections();
}

function readConfig(): Config | undefined {
  try {
    return loadConfig(process.env, systemClock());
  } catch (err) {
    if (!(err instanceof ConfigError)) throw err;
    createBootLogger().fatal({ issues: err.issues }, "config_invalid");
    return undefined;
  }
}

async function main(): Promise<void> {
  const config = readConfig();
  if (!config) {
    // Refuse to boot (ENVIRONMENT_CONFIGURATION §4): exit non-zero before listening.
    process.exitCode = 1;
    return;
  }
  const logger = createLogger(config);
  process.on("unhandledRejection", (reason) => crash(logger, "unhandled_rejection", reason));
  process.on("uncaughtException", (err) => crash(logger, "uncaught_exception", err));

  // Fail fast at boot only: once running, a lost connection turns /readyz to `down` and the driver
  // reconnects; the process does not exit. The same holds for Redis below.
  let connection: Connection;
  try {
    connection = await connectMongo(config.mongo, logger);
  } catch (err) {
    logger.fatal({ err: errorFields(err, false) }, "mongo_unavailable");
    process.exitCode = 1;
    return;
  }

  let redis: RedisClients;
  try {
    redis = await connectRedis(config.redis, logger);
  } catch (err) {
    logger.fatal({ err: errorFields(err, false) }, "redis_unavailable");
    await closeMongo(connection).catch(() => undefined);
    process.exitCode = 1;
    return;
  }

  // Rebuild the disabled-user denylist from MongoDB before listening, so no request is served
  // against a Redis that lost its copy (REDIS_DESIGN §4.4). Like the two stores, this fails fast.
  const keys = createKeys(config.redis.keyEnv);
  const denylist = createDenylist(redis.cmd, keys);
  const limits = userLimitsModel(connection);
  try {
    await createDisabledUsers({ limits, denylist, log: logger }).rebuild();
  } catch (err) {
    logger.fatal({ err: errorFields(err, false) }, "denylist_rebuild_failed");
    await Promise.all([closeMongo(connection), redis.close()]).catch(() => undefined);
    process.exitCode = 1;
    return;
  }

  const readiness = readinessProbe({
    mongo: mongoReadinessCheck(connection),
    redis: redisReadinessCheck(redis.cmd),
  });
  // Warm the Web's key set without blocking boot: the Web may start after us, and an unreachable
  // JWKS only makes user requests fail closed until it answers (AUTHENTICATION_FLOW §3.2).
  const verifier = createUserJwtVerifier(config.auth, {
    onJwksFailure: throttle(() => logger.warn("jwks_fetch_failed"), JWKS_LOG_INTERVAL_MS),
  });
  void verifier.warm();
  const account = createAccount({
    users: createUsersReader(dbOf(connection)),
    preferences: createPreferences(preferencesModel(connection)),
    limits,
    redis: redis.cmd,
    keys,
  });
  const v1 = v1Router(
    { account, config },
    { auth: { verifier, denylist }, flags: config.flags, clock: systemClock },
  );
  const app = createApp({ config, logger, readiness, modelSet: () => null }, [v1]);
  const server = app.listen(config.port, (err?: Error) => {
    if (err) crash(logger, "listen_failed", err);
    logger.info({ port: (server.address() as AddressInfo).port }, "server_started");
  });
  for (const signal of ["SIGTERM", "SIGINT"] as const) {
    process.once(signal, () => shutdown(server, { mongo: connection, redis }, logger, signal));
  }
}

void main();
