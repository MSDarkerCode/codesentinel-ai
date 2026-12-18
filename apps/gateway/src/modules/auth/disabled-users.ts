// Disabled users: `user_limits.disabled` is the source of truth, `cs:auth:deny` is its fast copy
// (DATABASE_SCHEMA §6.2, REDIS_DESIGN §4.4, FR-AUTH-07). The set is rebuilt at startup, before the
// server listens, and updated by `disable` and `enable` on every admin change.
import type { Model } from "mongoose";
import type { Logger } from "../../lib/logger.ts";
import type { UserLimitsDoc } from "../../data/models/userLimits.ts";
import type { Denylist } from "./denylist.ts";

export type DisabledUsers = {
  /** Replaces the Redis set with the users flagged in MongoDB; returns how many. */
  rebuild: () => Promise<number>;
  disable: (userId: string, by: { adminId: string; reason: string }) => Promise<void>;
  enable: (userId: string, by: { adminId: string }) => Promise<void>;
};

export type DisabledUsersDeps = {
  limits: Model<UserLimitsDoc>;
  denylist: Denylist;
  log?: Logger;
};

export function createDisabledUsers({ limits, denylist, log }: DisabledUsersDeps): DisabledUsers {
  return {
    rebuild: async () => {
      // authz-reviewed: system-wide read of the disable flag, not a user-scoped query.
      const rows = await limits.find({ disabled: true }, { userId: 1 }).lean();
      const ids = rows.map((row) => row.userId);
      await denylist.replaceAll(ids);
      log?.info({ count: ids.length }, "denylist_rebuilt");
      return ids.length;
    },

    // Disable writes Redis first: if MongoDB then fails the user is blocked and the admin retries,
    // never the reverse (an unblocked user the admin believes is disabled).
    disable: async (userId, { adminId, reason }) => {
      await denylist.deny(userId);
      // authz-reviewed: admin action on the target user's own row.
      await limits.updateOne(
        { userId },
        { $set: { disabled: true, disabledReason: reason, updatedBy: adminId } },
        { upsert: true },
      );
    },

    // Enable writes MongoDB first: if Redis then fails the user stays blocked, which is the safe side.
    enable: async (userId, { adminId }) => {
      // authz-reviewed: admin action on the target user's own row.
      await limits.updateOne(
        { userId },
        { $set: { disabled: false, updatedBy: adminId }, $unset: { disabledReason: "" } },
        { upsert: true },
      );
      await denylist.undeny(userId);
    },
  };
}
