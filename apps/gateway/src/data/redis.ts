// Redis connections (REDIS_DESIGN §2, §9, BACKEND_ARCHITECTURE §5.2): three clients, `cmd`, `pub`
// and `sub` (a subscriber connection can run nothing else). BullMQ creates its own later.
// Startup fails fast; once connected, ioredis reconnects by itself and a lost connection only
// turns /readyz to `down` (the process keeps running). Commands time out after 2 s (§9).
import { Redis } from "ioredis";
import { errorFields, type Logger } from "../lib/logger.ts";
import type { ReadinessCheck } from "../modules/health/readiness.ts";

/** FR-SYS-01: readiness waits at most 500 ms for Redis. */
export const REDIS_READINESS_TIMEOUT_MS = 500;
/** §9 "Slow Redis": 2 s command timeout; the cache treats it as a miss. */
export const REDIS_COMMAND_TIMEOUT_MS = 2_000;
export const DEFAULT_REDIS_CONNECT_TIMEOUT_MS = 5_000;
const MAX_RECONNECT_DELAY_MS = 2_000;

export type RedisSettings = { url: string; connectTimeoutMs?: number };

export type RedisClients = {
  cmd: Redis;
  pub: Redis;
  sub: Redis;
  /** Sends QUIT on all three connections. */
  close: () => Promise<void>;
};

const NETWORK_CODES = new Set([
  ...["ECONNREFUSED", "ECONNRESET", "ETIMEDOUT", "EPIPE", "ENOTFOUND", "EAI_AGAIN", "EHOSTUNREACH"],
]);
const UNREACHABLE_MESSAGE = /^(Connection is closed|Stream isn't writeable|Command timed out)/;

/**
 * Errors that mean "Redis cannot be used right now" (ERROR_HANDLING §4.1, REDIS_DESIGN §9): no
 * connection, a timeout, or `OOM` (a full instance is treated as unreachable for writes).
 */
export function isRedisUnreachable(err: unknown): boolean {
  if (!(err instanceof Error)) return false;
  if (err.name === "MaxRetriesPerRequestError") return true;
  const code = (err as { code?: unknown }).code;
  if (typeof code === "string" && NETWORK_CODES.has(code)) return true;
  if (err.name === "ReplyError") return err.message.startsWith("OOM ");
  return UNREACHABLE_MESSAGE.test(err.message);
}

/** Clients being closed on purpose: their `close` events are not outages. */
const closing = new WeakSet<Redis>();

function createClient(url: string, role: "cmd" | "pub" | "sub", logger?: Logger): Redis {
  const client = new Redis(url, {
    lazyConnect: true,
    connectionName: `cs-gateway-${role}`,
    commandTimeout: REDIS_COMMAND_TIMEOUT_MS,
    // Fail a command at once while disconnected instead of queueing it for a reconnect.
    // The subscriber keeps its queue: it re-subscribes by itself after a reconnect.
    maxRetriesPerRequest: role === "sub" ? null : 1,
    enableOfflineQueue: role === "sub",
    retryStrategy: (attempt) => Math.min(attempt * 200, MAX_RECONNECT_DELAY_MS),
  });
  // ioredis emits `error` on every failed reconnect attempt; log only the state changes.
  let down = false;
  const markDown = (err?: unknown) => {
    if (down || closing.has(client)) return;
    down = true;
    logger?.warn(
      { client: role, ...(err ? { err: errorFields(err, false) } : {}) },
      "redis_disconnected",
    );
  };
  client.on("error", markDown);
  client.on("close", () => markDown());
  client.on("ready", () => {
    if (!down) return;
    down = false;
    logger?.info({ client: role }, "redis_reconnected");
  });
  return client;
}

/** Opens the three connections. Rejects when one does not become ready within the timeout. */
export async function connectRedis(
  settings: RedisSettings,
  logger?: Logger,
): Promise<RedisClients> {
  const clients = {
    cmd: createClient(settings.url, "cmd", logger),
    pub: createClient(settings.url, "pub", logger),
    sub: createClient(settings.url, "sub", logger),
  };
  const all = [clients.cmd, clients.pub, clients.sub];
  const close = async () => {
    for (const c of all) closing.add(c);
    await Promise.all(all.map((c) => c.quit().catch(() => c.disconnect())));
  };
  const timeoutMs = settings.connectTimeoutMs ?? DEFAULT_REDIS_CONNECT_TIMEOUT_MS;
  let timer: NodeJS.Timeout | undefined;
  try {
    await Promise.race([
      Promise.all(all.map((c) => c.connect())),
      new Promise<never>((_resolve, reject) => {
        timer = setTimeout(() => reject(new Error("Redis connection timed out")), timeoutMs);
      }),
    ]);
  } catch (err) {
    for (const c of all) {
      closing.add(c);
      c.disconnect(); // also stops the reconnect loop
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
  return { ...clients, close };
}

/** Readiness check (≤ 500 ms): fails at once while the connection is not ready. */
export function redisReadinessCheck(cmd: Redis): ReadinessCheck {
  return {
    timeoutMs: REDIS_READINESS_TIMEOUT_MS,
    ping: async () => {
      if (cmd.status !== "ready") throw new Error("redis not ready");
      await cmd.ping();
    },
  };
}
