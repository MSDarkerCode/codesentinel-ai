// T-AUTH-006 on real MongoDB and Redis: admin:grant grants and revokes by email, refuses an unknown
// email and the last admin, prints no secret, and the role shows in the next minted Gateway JWT of
// a session that already exists (AUTHORIZATION_RULES AS-1, AS-3; AUTHENTICATION §4.1).
import { execFile } from "node:child_process";
import path from "node:path";
import { promisify } from "node:util";
import { MongoDBContainer, type StartedMongoDBContainer } from "@testcontainers/mongodb";
import { decodeJwt } from "jose";
import type { StartedTestContainer } from "testcontainers";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { setUserRole } from "../../lib/auth-admin-grant";
import { mintGatewayToken } from "../../lib/auth-gateway-token";
import type { StubIdentity } from "../support/oidc-stub";
import {
  Jar,
  MONGO_IMAGE,
  SECRET,
  signIn,
  startHarness,
  startRedis,
  type Harness,
} from "./helpers";

const run = promisify(execFile);
const SCRIPT = path.resolve(import.meta.dirname, "../../scripts/admin-grant.ts");

let mongoC: StartedMongoDBContainer;
let redisC: StartedTestContainer;
const harnesses: Harness[] = [];

const ada: StubIdentity = {
  sub: "g-ada",
  email: "ada@example.com",
  email_verified: true,
  name: "Ada Lovelace",
};
const bob: StubIdentity = {
  sub: "g-bob",
  email: "bob@example.com",
  email_verified: true,
  name: "Bob Example",
};

async function harness(): Promise<Harness> {
  const h = await startHarness(mongoC, redisC);
  harnesses.push(h);
  return h;
}

beforeAll(async () => {
  [mongoC, redisC] = await Promise.all([new MongoDBContainer(MONGO_IMAGE).start(), startRedis()]);
});
afterAll(async () => {
  for (const h of harnesses) await h.close();
  await Promise.all([mongoC?.stop(), redisC?.stop()]);
});

const users = (h: Harness) => h.mongo.db(h.dbName).collection("user");
const roleInNextJwt = async (h: Harness, jar: Jar) =>
  decodeJwt((await mintGatewayToken(new Headers({ cookie: jar.header() }), h.auth)) ?? "").role;

/** The environment the real command reads, pointing at this harness. */
const envFor = (h: Harness): Record<string, string | undefined> => ({
  PATH: process.env.PATH,
  APP_ENV: "test",
  PUBLIC_WEB_URL: h.config.origin,
  BETTER_AUTH_SECRET: SECRET,
  MONGODB_URI: h.config.mongo.uri,
  MONGODB_DB: h.dbName,
  REDIS_URL: h.config.redis.url,
  REDIS_KEY_ENV: h.config.redis.keyEnv,
  AUTH_TEST_MODE: "1",
  AUTH_TEST_IDP_URL: h.stub.baseUrl,
});

async function command(h: Harness, args: string[]) {
  try {
    const { stdout, stderr } = await run(process.execPath, [SCRIPT, ...args], {
      env: envFor(h) as NodeJS.ProcessEnv,
    });
    return { code: 0, stdout, stderr };
  } catch (error) {
    const e = error as { code: number; stdout: string; stderr: string };
    return { code: e.code, stdout: e.stdout, stderr: e.stderr };
  }
}

describe("AS-1 admin:grant on real MongoDB and Redis", () => {
  it("grants admin and the next JWT of an existing session says admin; revoke brings it back to user", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    await signIn(h, bob);
    expect(await roleInNextJwt(h, jar)).toBe("user");

    expect(await setUserRole(h.auth, "ada@example.com", "admin")).toMatchObject({ ok: true });
    expect(await roleInNextJwt(h, jar)).toBe("admin");

    // Another admin exists, so ada may be revoked (AS-3).
    await setUserRole(h.auth, "bob@example.com", "admin");
    expect(await setUserRole(h.auth, "ada@example.com", "user")).toMatchObject({
      ok: true,
      change: "revoked",
    });
    expect(await roleInNextJwt(h, jar)).toBe("user");
  });

  it("refuses an unknown email and creates no user", async () => {
    const h = await harness();
    await signIn(h, ada);
    const before = await users(h).countDocuments();
    expect(await setUserRole(h.auth, "nobody@example.com", "admin")).toEqual({
      ok: false,
      reason: "USER_NOT_FOUND",
    });
    expect(await users(h).countDocuments()).toBe(before);
  });

  it("AS-3 refuses to revoke the last admin", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    await setUserRole(h.auth, "ada@example.com", "admin");
    expect(await setUserRole(h.auth, "ada@example.com", "user")).toEqual({
      ok: false,
      reason: "LAST_ADMIN",
    });
    expect(await roleInNextJwt(h, jar)).toBe("admin");
  });
});

describe("AS-1 the real command (node scripts/admin-grant.ts)", () => {
  it("grants and revokes by email, refuses an unknown email, and never prints a secret", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    await signIn(h, bob);

    const granted = await command(h, ["--email", "Ada@Example.com"]);
    expect(granted.code).toBe(0);
    expect(granted.stdout).toContain("role admin granted");
    expect(await roleInNextJwt(h, jar)).toBe("admin");

    const unknown = await command(h, ["--email", "nobody@example.com"]);
    expect(unknown.code).toBe(1);
    expect(unknown.stderr).toContain("must sign in once first");

    expect((await command(h, ["--email", "bob@example.com"])).code).toBe(0);
    const revoked = await command(h, ["--email", "ada@example.com", "--revoke"]);
    expect(revoked.code).toBe(0);
    expect(await roleInNextJwt(h, jar)).toBe("user");

    const printed = [granted, unknown, revoked].flatMap((r) => [r.stdout, r.stderr]).join("\n");
    expect(printed).not.toContain(SECRET);
    expect(printed).not.toContain(h.config.mongo.uri);
    expect(printed).not.toContain(h.config.redis.url);
    expect(printed).not.toMatch(/eyJ[A-Za-z0-9_-]+\./);
  });
});
