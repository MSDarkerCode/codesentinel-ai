// T-DB-002 on a real Redis 8 (INTEGRATION_TEST_PLAN §2, REDIS_DESIGN §6, §9): the TTL helpers set
// real expiries, three connections work, and a lost connection turns readiness down without
// exiting, then recovers (including the subscriber).
import type { StartedTestContainer } from "testcontainers";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createKeys } from "../../src/data/keys.ts";
import { connectRedis, isRedisUnreachable, redisReadinessCheck } from "../../src/data/redis.ts";
import { setWithTtl, writeWithTtl } from "../../src/data/ttl.ts";
import { normalize } from "../../src/http/middleware/error.ts";
import { checkReadiness } from "../../src/modules/health/readiness.ts";
import { freePort, Proxy, redisUrl, startRedis, until } from "./helpers.ts";

let container: StartedTestContainer;
beforeAll(async () => {
  container = await startRedis();
});
afterAll(async () => {
  await container.stop();
});

const keys = createKeys("it");
const UID = "usr_fake_1";

describe("REDIS_DESIGN §6 TTL-1, TTL-2 on a real instance", () => {
  it("every structure written through the helpers has a real expiry within its policy", async () => {
    const clients = await connectRedis({ url: redisUrl(container) });
    const { cmd } = clients;
    try {
      const scanId = "scn_ab12";
      await setWithTtl(cmd, keys.transientCode(scanId), "gz");
      await writeWithTtl(
        cmd,
        keys.memPrefs(UID),
        (tx) => void tx.hset(keys.memPrefs(UID).name, { theme: "dark" }),
      );
      await writeWithTtl(
        cmd,
        keys.memSuppressed(UID),
        (tx) => void tx.sadd(keys.memSuppressed(UID).name, "fp1", "fp2"),
      );
      await writeWithTtl(
        cmd,
        keys.memRecent(UID),
        (tx) => void tx.lpush(keys.memRecent(UID).name, scanId),
      );
      await writeWithTtl(
        cmd,
        keys.aiThreads(UID),
        (tx) => void tx.zadd(keys.aiThreads(UID).name, 1, "thr_1"),
      );
      await writeWithTtl(
        cmd,
        keys.quota(UID, "20270120"),
        (tx) => void tx.incr(keys.quota(UID, "20270120").name),
      );
      const limiter = keys.rateLimit({ userId: UID }, "analyze", 30_000);
      await writeWithTtl(cmd, limiter, (tx) => void tx.zadd(limiter.name, Date.now(), "m1"));

      const written = [
        keys.transientCode(scanId),
        keys.memPrefs(UID),
        keys.memSuppressed(UID),
        keys.memRecent(UID),
        keys.aiThreads(UID),
        keys.quota(UID, "20270120"),
        limiter,
      ];
      for (const key of written) {
        const ttl = await cmd.ttl(key.name);
        expect(ttl, key.name).toBeGreaterThan(0);
        expect(ttl, key.name).toBeLessThanOrEqual(key.ttlSeconds ?? 0);
      }
      expect(await cmd.ttl(limiter.name)).toBeLessThanOrEqual(31);

      // The nightly audit of §6: no cs:it:* key without a TTL.
      const [, found] = await cmd.scan("0", "MATCH", "cs:it:*", "COUNT", 500);
      expect(found.length).toBeGreaterThanOrEqual(written.length);
      for (const name of found) expect(await cmd.ttl(name), name).toBeGreaterThan(0);
    } finally {
      await clients.close();
    }
  });

  it("NX claims once (idempotency §5.2), KEEPTTL keeps the expiry, and writing again refreshes a sliding TTL", async () => {
    const clients = await connectRedis({ url: redisUrl(container) });
    const { cmd } = clients;
    try {
      const idem = keys.idempotency(UID, "k-1");
      expect(await setWithTtl(cmd, idem, '{"status":"processing"}', { onlyIfAbsent: true })).toBe(
        true,
      );
      expect(await setWithTtl(cmd, idem, "other", { onlyIfAbsent: true })).toBe(false);
      expect(await cmd.get(idem.name)).toBe('{"status":"processing"}');

      await cmd.expire(idem.name, 50);
      expect(await setWithTtl(cmd, idem, '{"status":"done"}', { keepTtl: true })).toBe(true);
      expect(await cmd.ttl(idem.name)).toBeLessThanOrEqual(50);

      const thread = keys.aiThreadMessages("thr_1");
      await writeWithTtl(cmd, thread, (tx) => void tx.rpush(thread.name, "m1"));
      await cmd.expire(thread.name, 100);
      await writeWithTtl(cmd, thread, (tx) => void tx.rpush(thread.name, "m2"));
      expect(await cmd.ttl(thread.name)).toBeGreaterThan(100);
    } finally {
      await clients.close();
    }
  });

  it("the helpers refuse a TTL-less key and write nothing to Redis", async () => {
    const clients = await connectRedis({ url: redisUrl(container) });
    try {
      await expect(setWithTtl(clients.cmd, keys.denylist(), "x")).rejects.toThrow(TypeError);
      expect(await clients.cmd.exists(keys.denylist().name)).toBe(0);
    } finally {
      await clients.close();
    }
  });
});

describe("REDIS_DESIGN §2 three connections", () => {
  it("cmd, pub and sub work: a message published on pub reaches sub", async () => {
    const clients = await connectRedis({ url: redisUrl(container) });
    try {
      const channel = keys.jobEvents("job_1").name;
      const received = new Promise<string>((resolve) => {
        clients.sub.on("message", (_ch, message) => resolve(message));
      });
      await clients.sub.subscribe(channel);
      await clients.pub.publish(channel, '{"seq":1}');
      expect(await received).toBe('{"seq":1}');
      expect(await clients.cmd.ping()).toBe("PONG");
    } finally {
      await clients.close();
    }
  });
});

describe("T-DB-002 connect failure and a lost connection", () => {
  it("connectRedis rejects when nothing answers, and leaves nothing running", async () => {
    await expect(
      connectRedis({ url: "redis://127.0.0.1:1", connectTimeoutMs: 300 }),
    ).rejects.toThrow();
  });

  it("/readyz redis goes down, commands map to DEPENDENCY_UNAVAILABLE, and cmd and sub recover by themselves", async () => {
    const proxy = new Proxy(await freePort(), {
      host: container.getHost(),
      port: container.getMappedPort(6379),
    });
    await proxy.start();
    const clients = await connectRedis({ url: `redis://127.0.0.1:${proxy.port}` });
    const check = { redis: redisReadinessCheck(clients.cmd) };
    const status = async () => (await checkReadiness(check)).status.redis;
    const channel = keys.jobEvents("job_2").name;
    const seen: string[] = [];
    clients.sub.on("message", (_ch, message) => seen.push(message));
    // A second, direct connection plays the Worker that publishes.
    const direct = await connectRedis({ url: redisUrl(container) });
    try {
      await clients.sub.subscribe(channel);
      expect(await status()).toBe("ok");

      await proxy.stop();
      await until(async () => (await status()) === "down");
      const failure = await clients.cmd.get(keys.modelSet().name).catch((e: unknown) => e);
      expect(isRedisUnreachable(failure)).toBe(true);
      expect(normalize(failure).code).toBe("DEPENDENCY_UNAVAILABLE");

      await proxy.start();
      await until(async () => (await status()) === "ok");
      expect(await clients.cmd.get(keys.modelSet().name)).toBeNull();

      // The subscriber re-subscribed on its own.
      await until(async () => {
        await direct.pub.publish(channel, "after-outage");
        return seen.includes("after-outage");
      });
    } finally {
      await Promise.all([clients.close(), direct.close()]);
      await proxy.stop();
    }
  }, 60_000);
});
