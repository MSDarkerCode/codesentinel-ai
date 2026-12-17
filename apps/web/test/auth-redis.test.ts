// @vitest-environment node
import type { Redis } from "ioredis";
import { describe, expect, it, vi } from "vitest";
import { FALLBACK_TTL_SECONDS, authKeyPrefix, redisSecondaryStorage } from "../lib/auth-redis";

function fake() {
  const calls: unknown[][] = [];
  const redis = {
    get: vi.fn(async (...a: unknown[]) => (calls.push(["get", ...a]), "v")),
    getdel: vi.fn(async (...a: unknown[]) => (calls.push(["getdel", ...a]), "v")),
    set: vi.fn(async (...a: unknown[]) => (calls.push(["set", ...a]), "OK")),
    del: vi.fn(async (...a: unknown[]) => (calls.push(["del", ...a]), 1)),
    eval: vi.fn(async (...a: unknown[]) => (calls.push(["eval", ...a]), 3)),
  };
  return { redis: redis as unknown as Redis, calls };
}

describe("authKeyPrefix", () => {
  it("is ba: alone and adds the environment segment when given (ENV-3)", () => {
    expect(authKeyPrefix()).toBe("ba:");
    expect(authKeyPrefix("staging")).toBe("ba:staging:");
  });
});

describe("redisSecondaryStorage", () => {
  it("prefixes every key", async () => {
    const { redis, calls } = fake();
    const s = redisSecondaryStorage(redis, "ba:");
    await s.get("k");
    await s.getAndDelete("k");
    await s.delete("k");
    expect(calls).toEqual([
      ["get", "ba:k"],
      ["getdel", "ba:k"],
      ["del", "ba:k"],
    ]);
  });

  it("always sets an expiry (every key has a TTL)", async () => {
    const { redis, calls } = fake();
    const s = redisSecondaryStorage(redis, "ba:");
    await s.set("a", "1", 120);
    await s.set("b", "1", 59.2);
    await s.set("c", "1");
    await s.set("d", "1", 0);
    await s.set("e", "1", -5);
    await s.set("f", "1", Number.NaN);
    expect(calls).toEqual([
      ["set", "ba:a", "1", "EX", 120],
      ["set", "ba:b", "1", "EX", 60],
      ["set", "ba:c", "1", "EX", FALLBACK_TTL_SECONDS],
      ["set", "ba:d", "1", "EX", FALLBACK_TTL_SECONDS],
      ["set", "ba:e", "1", "EX", FALLBACK_TTL_SECONDS],
      ["set", "ba:f", "1", "EX", FALLBACK_TTL_SECONDS],
    ]);
  });

  it("increments with an expiry set at creation", async () => {
    const { redis, calls } = fake();
    expect(await redisSecondaryStorage(redis, "ba:").increment("rl", 10)).toBe(3);
    const call = calls[0] as unknown[];
    expect(call.slice(2)).toEqual([1, "ba:rl", 10]);
    expect(String(call[1])).toContain("INCR");
    expect(String(call[1])).toContain("EXPIRE");
  });
});
