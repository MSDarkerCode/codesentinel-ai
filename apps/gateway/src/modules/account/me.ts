// GET /me (API_SPECIFICATION #1): who the caller is, their limits and preferences.
import type { Redis } from "ioredis";
import type { Model } from "mongoose";
import type { Keys } from "../../data/keys.ts";
import { DEFAULT_DAILY_QUOTA, type UserLimitsDoc } from "../../data/models/userLimits.ts";
import type { UsersReader } from "../../data/users.ts";
import type { Ctx } from "../../lib/ctx.ts";
import { AppError } from "../../lib/errors.ts";
import { nextUtcMidnight, utcDay } from "../../lib/time.ts";
import type { Preferences, PreferencesView } from "../preferences/preferences.ts";

export type MeView = {
  user: { id: string; name: string; email: string; image: string | null; role: "user" | "admin" };
  limits: { dailyQuota: number; usedToday: number; resetsAt: string };
  preferences: PreferencesView;
  /** Recent scans. Scans arrive with T-DB-003; until then the list is empty. */
  recent: never[];
};

export type AccountDeps = {
  users: UsersReader;
  preferences: Preferences;
  limits: Model<UserLimitsDoc>;
  redis: Redis;
  keys: Keys;
};

export type Account = { getMe: (ctx: Ctx) => Promise<MeView> };

export function createAccount({ users, preferences, limits, redis, keys }: AccountDeps): Account {
  return {
    getMe: async (ctx) => {
      if (!ctx.user) throw new AppError("UNAUTHENTICATED");
      const { id, role } = ctx.user;
      const [profile, prefs, limitsRow, used] = await Promise.all([
        users.findProfile(id),
        preferences.getOrCreate(ctx),
        // authz-reviewed: the caller's own row, filtered by userId.
        limits.findOne({ userId: id }, { dailyQuota: 1 }).lean(),
        // Read only: the counter is incremented where scans are created (T-GW-003).
        redis.get(keys.quota(id, utcDay(ctx.now)).name),
      ]);
      // A valid token for an account that no longer exists is not a signed-in user.
      if (!profile) throw new AppError("UNAUTHENTICATED");
      return {
        user: { id, ...profile, role },
        limits: {
          dailyQuota: limitsRow?.dailyQuota ?? DEFAULT_DAILY_QUOTA,
          usedToday: Math.max(0, Number.parseInt(used ?? "0", 10) || 0),
          resetsAt: nextUtcMidnight(ctx.now).toISOString(),
        },
        preferences: prefs,
        recent: [],
      };
    },
  };
}
