// Disabled-user denylist (AUTHENTICATION_FLOW §3.2 check 5, REDIS_DESIGN §4.4). The source of
// truth is `user_limits.disabled` in MongoDB; `disabled-users.ts` rebuilds the set from it.
import type { Redis } from "ioredis";
import type { Keys } from "../../data/keys.ts";

export type Denylist = {
  isDenied: (userId: string) => Promise<boolean>;
  deny: (userId: string) => Promise<void>;
  undeny: (userId: string) => Promise<void>;
  /** Replaces the whole set in one transaction, so no request sees a half-built list. */
  replaceAll: (userIds: readonly string[]) => Promise<void>;
};

/** Members per SADD, to keep one command small however many users are disabled. */
const REPLACE_BATCH = 1000;

export function createDenylist(redis: Redis, keys: Keys): Denylist {
  const name = keys.denylist().name;
  return {
    isDenied: async (userId) => (await redis.sismember(name, userId)) === 1,
    deny: async (userId) => {
      await redis.sadd(name, userId);
    },
    undeny: async (userId) => {
      await redis.srem(name, userId);
    },
    replaceAll: async (userIds) => {
      const tx = redis.multi().del(name);
      for (let i = 0; i < userIds.length; i += REPLACE_BATCH) {
        tx.sadd(name, ...userIds.slice(i, i + REPLACE_BATCH));
      }
      const results = await tx.exec();
      const failed = results?.find(([err]) => err);
      if (!results || failed) throw failed?.[0] ?? new Error("denylist replace was not executed");
    },
  };
}
