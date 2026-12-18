// Disabled-user denylist (AUTHENTICATION_FLOW §3.2 check 5, REDIS_DESIGN §4.4). The source of
// truth is `user_limits.disabled` in MongoDB; rebuilding the set from it comes with T-AUTH-003.
import type { Redis } from "ioredis";
import type { Keys } from "../../data/keys.ts";

export type Denylist = {
  isDenied: (userId: string) => Promise<boolean>;
  deny: (userId: string) => Promise<void>;
  undeny: (userId: string) => Promise<void>;
};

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
  };
}
