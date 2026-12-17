// Redis secondary storage for Better Auth (REDIS_DESIGN §4.6, R-7). Every key gets a TTL.
import { Redis } from "ioredis";
import type { SecondaryStorage } from "better-auth";

/** Used only if Better Auth stores a value without a lifetime; sessions are 7 days (FR-AUTH-02). */
export const FALLBACK_TTL_SECONDS = 7 * 24 * 60 * 60;

/** `ba:` or, when environments share one instance, `ba:{env}:` (ENVIRONMENT_CONFIGURATION ENV-3). */
export const authKeyPrefix = (keyEnv?: string): string => (keyEnv ? `ba:${keyEnv}:` : "ba:");

export function connectAuthRedis(url: string): Redis {
  return new Redis(url, {
    lazyConnect: false,
    commandTimeout: 2_000,
    maxRetriesPerRequest: 1,
    retryStrategy: (attempt) => Math.min(attempt * 200, 2_000),
  });
}

// Increment and set the expiry only when the counter is created (fixed window).
const INCREMENT_SCRIPT = `
local n = redis.call('INCR', KEYS[1])
if n == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return n`;

export function redisSecondaryStorage(redis: Redis, prefix: string): SecondaryStorage {
  const k = (key: string) => `${prefix}${key}`;
  const lifetime = (ttl: number | undefined) =>
    ttl !== undefined && Number.isFinite(ttl) && ttl >= 1 ? Math.ceil(ttl) : FALLBACK_TTL_SECONDS;
  return {
    get: (key) => redis.get(k(key)),
    getAndDelete: (key) => redis.getdel(k(key)),
    set: async (key, value, ttl) => {
      await redis.set(k(key), value, "EX", lifetime(ttl));
    },
    delete: async (key) => {
      await redis.del(k(key));
    },
    increment: async (key, ttl) =>
      Number(await redis.eval(INCREMENT_SCRIPT, 1, k(key), lifetime(ttl))),
  };
}
