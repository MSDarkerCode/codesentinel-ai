// UT-GW-09 Redis key builders (REDIS_DESIGN §3–§4, TTL-1, TTL-2); T-DB-002 acceptance: every
// non-queue key gets a TTL. The sample table must list every builder, so a new key cannot ship
// without its name and TTL being checked here.
import { fileURLToPath } from "node:url";
import { ESLint } from "eslint";
import { describe, expect, it } from "vitest";
import { createKeys, type KeyKind, type Keys } from "../../src/data/keys.ts";
import {
  DAY,
  HOUR,
  MINUTE,
  rateLimitTtl,
  requireTtl,
  setWithTtl,
  writeWithTtl,
} from "../../src/data/ttl.ts";

const UID = "usr_fake_1";
const HASH = "a".repeat(64);
const DAY_ID = "20270120";

type Expected = { name: string; kind: KeyKind; ttl: number | null };
/** One row per builder, with the name and TTL REDIS_DESIGN §4 gives. */
const CATALOGUE = (
  k: Keys,
): Record<keyof Keys, Expected & { actual: ReturnType<Keys[keyof Keys]> }> => {
  const row = (
    actual: ReturnType<Keys[keyof Keys]>,
    name: string,
    kind: KeyKind,
    ttl: number | null,
  ) => ({ actual, name, kind, ttl });
  return {
    analysis: row(k.analysis(HASH, "c", "ms-1"), `cs:cache:an:${HASH}:c:ms-1`, "string", 7 * DAY),
    explanation: row(
      k.explanation(HASH, "xgboost", "1.2.0"),
      `cs:cache:ex:${HASH}:xgboost:1.2.0`,
      "string",
      7 * DAY,
    ),
    modelSet: row(k.modelSet(), "cs:ml:modelset", "string", 60),
    dashboard: row(k.dashboard(UID, "30d"), `cs:dash:${UID}:30d`, "string", 5 * MINUTE),
    aiResponse: row(k.aiResponse(HASH), `cs:ai:resp:${HASH}`, "string", 7 * DAY),
    aiResponsesByScan: row(
      k.aiResponsesByScan("scn_ab12"),
      "cs:ai:resp:byScan:scn_ab12",
      "set",
      7 * DAY,
    ),
    embedding: row(
      k.embedding("voyage-4-nano", 1024, HASH),
      `cs:emb:voyage-4-nano:1024:${HASH}`,
      "string",
      DAY,
    ),
    retrieval: row(k.retrieval("kb-2027-01", HASH), `cs:ret:kb-2027-01:${HASH}`, "string", DAY),
    memPrefs: row(k.memPrefs(UID), `cs:mem:${UID}:prefs`, "hash", DAY),
    memSuppressed: row(k.memSuppressed(UID), `cs:mem:${UID}:supp`, "set", DAY),
    memRecent: row(k.memRecent(UID), `cs:mem:${UID}:recent`, "list", 30 * DAY),
    aiThread: row(k.aiThread("thr_1"), "cs:ai:thread:thr_1", "hash", 24 * HOUR),
    aiThreadMessages: row(
      k.aiThreadMessages("thr_1"),
      "cs:ai:thread:thr_1:msgs",
      "list",
      24 * HOUR,
    ),
    aiThreads: row(k.aiThreads(UID), `cs:ai:threads:${UID}`, "zset", 24 * HOUR),
    transientCode: row(k.transientCode("scn_ab12"), "cs:code:scn_ab12", "string", 24 * HOUR),
    upload: row(k.upload("upl_1"), "cs:upload:upl_1", "string", HOUR),
    rateLimit: row(
      k.rateLimit({ userId: UID }, "analyze", 60_000),
      `cs:rl:u:${UID}:analyze`,
      "zset",
      61,
    ),
    quota: row(k.quota(UID, DAY_ID), `cs:quota:${UID}:${DAY_ID}`, "counter", 36 * HOUR),
    idempotency: row(k.idempotency(UID, "key-1"), `cs:idem:${UID}:key-1`, "string", 24 * HOUR),
    streamToken: row(k.streamToken("jti_1", "stream"), "cs:st:jti_1", "string", 60),
    denylist: row(k.denylist(), "cs:auth:deny", "set", null),
    aiBudgetUser: row(
      k.aiBudgetUser(UID, DAY_ID),
      `cs:ai:budget:user:${UID}:${DAY_ID}`,
      "counter",
      40 * DAY,
    ),
    aiBudgetGlobal: row(
      k.aiBudgetGlobal("202701"),
      "cs:ai:budget:global:202701",
      "counter",
      40 * DAY,
    ),
    jobState: row(k.jobState("job_1"), "cs:job:job_1:state", "hash", DAY),
    jobEvents: row(k.jobEvents("job_1"), "cs:job:job_1:ev", "channel", null),
    jobSeq: row(k.jobSeq("job_1"), "cs:job:job_1:seq", "counter", DAY),
    jobCancel: row(k.jobCancel("job_1"), "cs:job:job_1:cancel", "string", HOUR),
    jobsActive: row(k.jobsActive(UID), `cs:jobs:active:${UID}`, "set", DAY),
  };
};

const keys = createKeys();

describe("UT-GW-09 key catalogue (REDIS_DESIGN §4)", () => {
  it("has a row for every builder", () => {
    expect(Object.keys(CATALOGUE(keys)).sort()).toEqual(Object.keys(keys).sort());
  });

  it.each(Object.entries(CATALOGUE(keys)))(
    "%s builds the documented name, kind and TTL",
    (_n, row) => {
      expect(row.actual).toEqual({ name: row.name, kind: row.kind, ttlSeconds: row.ttl });
    },
  );

  it("T-DB-002 acceptance: every non-queue key gets a TTL (TTL-1)", () => {
    const withoutTtl = Object.entries(CATALOGUE(keys))
      .filter(([, row]) => row.actual.ttlSeconds === null)
      .map(([name]) => name);
    // The denylist is bounded by the user count; a channel stores nothing (REDIS_DESIGN §4.4–4.5).
    expect(withoutTtl.sort()).toEqual(["denylist", "jobEvents"]);
    for (const row of Object.values(CATALOGUE(keys))) {
      if (row.actual.ttlSeconds !== null) {
        expect(Number.isInteger(row.actual.ttlSeconds) && row.actual.ttlSeconds > 0).toBe(true);
        expect(requireTtl(row.actual)).toBe(row.actual.ttlSeconds);
      }
    }
  });

  it("only stores data under keys that expire: the TTL-less keys cannot be written by the helpers", () => {
    expect(() => requireTtl(keys.denylist())).toThrow(TypeError);
    expect(() => requireTtl(keys.jobEvents("job_1"))).toThrow(TypeError);
  });

  it("stream and upload tokens differ in TTL (60 s / 5 min)", () => {
    expect(keys.streamToken("jti_1", "stream").ttlSeconds).toBe(60);
    expect(keys.streamToken("jti_1", "upload").ttlSeconds).toBe(300);
  });

  it("rate-limit keys outlive their window by one second, for users and hashed IPs", () => {
    expect(rateLimitTtl(30_000)).toBe(31);
    expect(rateLimitTtl(1_500)).toBe(3);
    expect(() => rateLimitTtl(0)).toThrow(RangeError);
    expect(keys.rateLimit({ ipHash: HASH }, "login", 900_000)).toMatchObject({
      name: `cs:rl:ip:${HASH}:login`,
      ttlSeconds: 901,
    });
  });
});

describe("UT-GW-09 prefix and environment segment (ENV-3)", () => {
  it("adds the environment segment to every key", () => {
    const staged = createKeys("staging");
    for (const row of Object.values(CATALOGUE(staged))) {
      expect(row.actual.name.startsWith("cs:staging:")).toBe(true);
    }
    expect(staged.quota(UID, DAY_ID).name).toBe(`cs:staging:quota:${UID}:${DAY_ID}`);
  });

  it("without an environment every key starts with cs:", () => {
    for (const row of Object.values(CATALOGUE(keys)))
      expect(row.actual.name.startsWith("cs:")).toBe(true);
  });

  it("rejects an invalid environment segment", () => {
    for (const bad of ["Stage", "a:b", "", "x".repeat(17), "with space"]) {
      expect(() => createKeys(bad)).toThrow(TypeError);
    }
  });
});

describe("UT-GW-09 segments cannot inject or collide", () => {
  const bad = ["a:b", "a b", "a*", "a\nb", "", "x".repeat(129), "é", "a/b", "{x}", "[a]"];
  it.each(bad)("rejects %j as an ID and never echoes it", (value) => {
    let message = "";
    try {
      keys.idempotency(UID, value);
    } catch (err) {
      message = (err as Error).message;
    }
    expect(message).toContain("Invalid idempotencyKey");
    if (value) expect(message).not.toContain(value);
  });

  it("checks every segment of a multi-part key", () => {
    expect(() => keys.analysis(HASH, "c:d", "ms-1")).toThrow(TypeError);
    expect(() => keys.analysis(HASH, "c", "ms 1")).toThrow(TypeError);
    expect(() => keys.rateLimit({ userId: "u:1" }, "analyze", 1000)).toThrow(TypeError);
    expect(() => keys.rateLimit({ userId: UID }, "a:b", 1000)).toThrow(TypeError);
  });

  it("a user ID can never reach into another key's namespace", () => {
    // Without the guard "x:supp" would build cs:mem:x:supp:prefs, another key's name.
    expect(() => keys.memPrefs("x:supp")).toThrow(TypeError);
  });
});

type Call = [string, ...unknown[]];
function fakeRedis(options: { execFails?: boolean } = {}) {
  const calls: Call[] = [];
  const tx = {
    hset: (...a: unknown[]) => (calls.push(["tx.hset", ...a]), tx),
    sadd: (...a: unknown[]) => (calls.push(["tx.sadd", ...a]), tx),
    expire: (...a: unknown[]) => (calls.push(["tx.expire", ...a]), tx),
    exec: async () => {
      calls.push(["tx.exec"]);
      return options.execFails
        ? [[new Error("WRONGTYPE"), null]]
        : [
            [null, 1],
            [null, 1],
          ];
    },
  };
  const redis = {
    set: async (...a: unknown[]) => (calls.push(["set", ...a]), "OK"),
    multi: () => tx,
  };
  return { redis: redis as never, calls };
}

describe("TTL-2 the TTL is written with the value", () => {
  it("setWithTtl sends SET … EX ttl in one command", async () => {
    const { redis, calls } = fakeRedis();
    expect(await setWithTtl(redis, keys.modelSet(), "v")).toBe(true);
    expect(calls).toEqual([["set", "cs:ml:modelset", "v", "EX", 60]]);
  });

  it("onlyIfAbsent adds NX; keepTtl sends KEEPTTL", async () => {
    const a = fakeRedis();
    await setWithTtl(a.redis, keys.idempotency(UID, "k"), "v", { onlyIfAbsent: true });
    expect(a.calls[0]).toEqual(["set", `cs:idem:${UID}:k`, "v", "EX", 86400, "NX"]);
    const b = fakeRedis();
    await setWithTtl(b.redis, keys.idempotency(UID, "k"), "v2", { keepTtl: true });
    expect(b.calls[0]).toEqual(["set", `cs:idem:${UID}:k`, "v2", "KEEPTTL"]);
  });

  it("setWithTtl refuses a key that has no TTL, and sends nothing", async () => {
    const { redis, calls } = fakeRedis();
    await expect(setWithTtl(redis, keys.denylist(), "v")).rejects.toThrow(TypeError);
    expect(calls).toEqual([]);
  });

  it("writeWithTtl wraps the writes and EXPIRE in one transaction", async () => {
    const { redis, calls } = fakeRedis();
    await writeWithTtl(
      redis,
      keys.memSuppressed(UID),
      (tx) => void tx.sadd(`cs:mem:${UID}:supp`, "fp1"),
    );
    expect(calls.map((c) => c[0])).toEqual(["tx.sadd", "tx.expire", "tx.exec"]);
    expect(calls[1]).toEqual(["tx.expire", `cs:mem:${UID}:supp`, 86400]);
  });

  it("writeWithTtl surfaces a failed command in the transaction", async () => {
    const { redis } = fakeRedis({ execFails: true });
    await expect(
      writeWithTtl(redis, keys.memPrefs(UID), (tx) => void tx.hset("x", "a", "1")),
    ).rejects.toThrow("WRONGTYPE");
  });

  it("writeWithTtl refuses a TTL-less key before opening a transaction", async () => {
    const { redis, calls } = fakeRedis();
    await expect(writeWithTtl(redis, keys.denylist(), () => undefined)).rejects.toThrow(TypeError);
    expect(calls).toEqual([]);
  });
});

describe("L-5 lint rule: no cs: key literals outside data/keys.ts", () => {
  const eslint = new ESLint({ cwd: fileURLToPath(new URL("../..", import.meta.url)) });
  const lint = async (filePath: string, code: string) => {
    const [result] = await eslint.lintText(code, {
      filePath: fileURLToPath(new URL(`../../${filePath}`, import.meta.url)),
    });
    return result?.messages.filter((m) => m.ruleId === "no-restricted-syntax") ?? [];
  };

  it("flags a string literal and a template literal", async () => {
    expect(await lint("src/modules/x.ts", 'export const k = "cs:cache:an:x";\n')).toHaveLength(1);
    expect(
      await lint("src/modules/x.ts", "export const id = 1;\nexport const k = `cs:rl:${id}`;\n"),
    ).toHaveLength(1);
  });

  it("allows unrelated strings and data/keys.ts itself", async () => {
    expect(await lint("src/modules/x.ts", 'export const k = "csv:file";\n')).toEqual([]);
    expect(await lint("src/data/keys.ts", 'export const k = "cs:cache";\n')).toEqual([]);
  });
});
