// TTL policy (REDIS_DESIGN §6). Redis runs `noeviction` (BullMQ), so a key without a TTL never
// goes away: TTL-1 every `cs:*` key has one (the denylist is the single bounded exception) and
// TTL-2 it is set in the same command as the write. Writes go through these helpers.
import type { ChainableCommander, Redis } from "ioredis";
import type { RedisKey } from "./keys.ts";

export const SECOND = 1;
export const MINUTE = 60 * SECOND;
export const HOUR = 60 * MINUTE;
export const DAY = 24 * HOUR;

/** REDIS_DESIGN §4. Values marked † there are configurable later; today they are these defaults. */
export const TTL = {
  analysis: 7 * DAY,
  explanation: 7 * DAY,
  modelSet: 60 * SECOND,
  dashboard: 5 * MINUTE,
  aiResponse: 7 * DAY,
  embedding: 1 * DAY,
  retrieval: 1 * DAY,
  userMemory: 1 * DAY,
  recentScans: 30 * DAY,
  aiThread: 24 * HOUR,
  transientCode: 24 * HOUR,
  upload: 1 * HOUR,
  quota: 36 * HOUR,
  idempotency: 24 * HOUR,
  streamToken: 60 * SECOND,
  uploadToken: 5 * MINUTE,
  aiBudget: 40 * DAY,
  jobState: 1 * DAY,
  jobCancel: 1 * HOUR,
} as const;

/** A sliding-window limiter key lives one second longer than its window (§4.4). */
export function rateLimitTtl(windowMs: number): number {
  if (!Number.isFinite(windowMs) || windowMs <= 0)
    throw new RangeError("windowMs must be positive");
  return Math.ceil(windowMs / 1000) + 1;
}

/** The TTL of a key that must expire; throws for the bounded exceptions (denylist, channels). */
export function requireTtl(key: RedisKey): number {
  const ttl = key.ttlSeconds;
  if (ttl === null || !Number.isInteger(ttl) || ttl <= 0) {
    throw new TypeError(`Key of kind ${key.kind} has no TTL; it cannot be written through ttl.ts`);
  }
  return ttl;
}

type SetOptions = { onlyIfAbsent?: boolean; keepTtl?: boolean };

/**
 * `SET key value EX ttl` in one command. `onlyIfAbsent` adds NX (idempotency claim, §5.2).
 * `keepTtl` overwrites without changing the expiry (`SET … KEEPTTL`, §5.2 step 3).
 * Resolves to true when the value was written.
 */
export async function setWithTtl(
  redis: Redis,
  key: RedisKey,
  value: string | Buffer,
  options: SetOptions = {},
): Promise<boolean> {
  const ttl = requireTtl(key);
  const reply = options.keepTtl
    ? await redis.set(key.name, value, "KEEPTTL")
    : options.onlyIfAbsent
      ? await redis.set(key.name, value, "EX", ttl, "NX")
      : await redis.set(key.name, value, "EX", ttl);
  return reply === "OK";
}

/**
 * Runs the writes of one structure (hash, set, list, sorted set, counter) in MULTI and sets the
 * expiry in the same transaction, so a crash never leaves the key without a TTL. Calling it again
 * on activity refreshes the TTL (TTL-3 sliding TTLs).
 */
export async function writeWithTtl(
  redis: Redis,
  key: RedisKey,
  write: (tx: ChainableCommander) => void,
): Promise<void> {
  const ttl = requireTtl(key);
  const tx = redis.multi();
  write(tx);
  tx.expire(key.name, ttl);
  const results = await tx.exec();
  const failed = results?.find(([err]) => err);
  if (!results || failed) throw failed?.[0] ?? new Error("Redis transaction was discarded");
}
