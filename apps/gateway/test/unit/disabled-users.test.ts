// FR-AUTH-07 / REDIS_DESIGN §4.4: the order of the two writes decides which way a half-failure errs.
import { describe, expect, it, vi } from "vitest";
import { createDisabledUsers } from "../../src/modules/auth/disabled-users.ts";
import type { Denylist } from "../../src/modules/auth/denylist.ts";

function setup(fail: { redis?: boolean; mongo?: boolean } = {}) {
  const calls: string[] = [];
  const denylist: Denylist = {
    isDenied: vi.fn(async () => false),
    deny: vi.fn(async (id: string) => {
      calls.push(`redis:deny:${id}`);
      if (fail.redis) throw new Error("redis down");
    }),
    undeny: vi.fn(async (id: string) => {
      calls.push(`redis:undeny:${id}`);
      if (fail.redis) throw new Error("redis down");
    }),
    replaceAll: vi.fn(async () => undefined),
  };
  const updateOne = vi.fn(async (filter: unknown, update: unknown) => {
    calls.push(`mongo:update:${JSON.stringify(update)}`);
    if (fail.mongo) throw new Error("mongo down");
    void filter;
  });
  const limits = { updateOne, find: vi.fn() } as never;
  return { calls, denylist, updateOne, users: createDisabledUsers({ limits, denylist }) };
}

describe("FR-AUTH-07 disable and enable order", () => {
  it("disable blocks in Redis first, then records it in MongoDB", async () => {
    const { calls, users, updateOne } = setup();
    await users.disable("usr_1", { adminId: "adm_1", reason: "abuse" });
    expect(calls[0]).toBe("redis:deny:usr_1");
    expect(calls[1]).toContain("mongo:update");
    expect(updateOne).toHaveBeenCalledWith(
      { userId: "usr_1" },
      { $set: { disabled: true, disabledReason: "abuse", updatedBy: "adm_1" } },
      { upsert: true },
    );
  });

  it("a disable whose MongoDB write fails still leaves the user blocked, and the admin sees the error", async () => {
    const { users, denylist } = setup({ mongo: true });
    await expect(users.disable("usr_1", { adminId: "adm_1", reason: "x" })).rejects.toThrow(
      "mongo down",
    );
    expect(denylist.deny).toHaveBeenCalledWith("usr_1");
    expect(denylist.undeny).not.toHaveBeenCalled();
  });

  it("enable records it in MongoDB first, then unblocks in Redis", async () => {
    const { calls, users, updateOne } = setup();
    await users.enable("usr_1", { adminId: "adm_1" });
    expect(calls[0]).toContain("mongo:update");
    expect(calls[1]).toBe("redis:undeny:usr_1");
    expect(updateOne).toHaveBeenCalledWith(
      { userId: "usr_1" },
      { $set: { disabled: false, updatedBy: "adm_1" }, $unset: { disabledReason: "" } },
      { upsert: true },
    );
  });

  it("an enable whose Redis write fails leaves the user blocked (the safe side)", async () => {
    const { users, denylist } = setup({ redis: true });
    await expect(users.enable("usr_1", { adminId: "adm_1" })).rejects.toThrow("redis down");
    expect(denylist.deny).not.toHaveBeenCalled();
  });

  it("an enable whose MongoDB write fails never unblocks", async () => {
    const { users, denylist } = setup({ mongo: true });
    await expect(users.enable("usr_1", { adminId: "adm_1" })).rejects.toThrow("mongo down");
    expect(denylist.undeny).not.toHaveBeenCalled();
  });
});
