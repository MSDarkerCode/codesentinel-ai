// API process entry (BACKEND_ARCHITECTURE §5.2): validate config → listen → graceful shutdown.
// Mongo, Redis and ML connections join the start sequence in T-DB-001, T-DB-002 and T-GW-004.
import type { Server } from "node:http";
import type { AddressInfo } from "node:net";
import { createApp } from "./app.ts";
import { ConfigError, loadConfig, type Config } from "./config/env.ts";
import { createBootLogger, createLogger, errorFields, type Logger } from "./lib/logger.ts";
import { systemClock } from "./lib/time.ts";
import { readinessProbe } from "./modules/health/readiness.ts";

/** In-flight requests get this long to finish after SIGTERM. */
const SHUTDOWN_GRACE_MS = 25_000;

function crash(logger: Logger, msg: string, err: unknown): never {
  logger.fatal({ err: errorFields(err, true) }, msg);
  process.exit(1);
}

function shutdown(server: Server, logger: Logger, signal: string): void {
  logger.info({ signal }, "shutdown_started");
  const force = setTimeout(() => {
    logger.warn("shutdown_forced");
    server.closeAllConnections();
  }, SHUTDOWN_GRACE_MS).unref();
  server.close(() => {
    clearTimeout(force);
    logger.info("shutdown_completed");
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

function main(): void {
  const config = readConfig();
  if (!config) {
    // Refuse to boot (ENVIRONMENT_CONFIGURATION §4): exit non-zero before listening.
    process.exitCode = 1;
    return;
  }
  const logger = createLogger(config);
  process.on("unhandledRejection", (reason) => crash(logger, "unhandled_rejection", reason));
  process.on("uncaughtException", (err) => crash(logger, "uncaught_exception", err));

  const app = createApp({ config, logger, readiness: readinessProbe({}), modelSet: () => null });
  const server = app.listen(config.port, (err?: Error) => {
    if (err) crash(logger, "listen_failed", err);
    logger.info({ port: (server.address() as AddressInfo).port }, "server_started");
  });
  for (const signal of ["SIGTERM", "SIGINT"] as const) {
    process.once(signal, () => shutdown(server, logger, signal));
  }
}

main();
