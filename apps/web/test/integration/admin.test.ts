// T-AUTH-003 on real MongoDB and Redis: roles, bans and the closed admin plugin
// (AUTH-06, AUTH-16, AUTH-37's source of truth, FR-AUTH-05, FR-AUTH-07, AS-1, AZ-5).
import { MongoDBContainer, type StartedMongoDBContainer } from "@testcontainers/mongodb";
import { decodeJwt } from "jose";
import type { StartedTestContainer } from "testcontainers";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { ADMIN_PLUGIN_PATHS } from "../../lib/auth";
import { mintGatewayToken } from "../../lib/auth-gateway-token";
import type { StubIdentity } from "../support/oidc-stub";
import { Jar, MONGO_IMAGE, signIn, startHarness, startRedis, type Harness } from "./helpers";

let mongoC: StartedMongoDBContainer;
let redisC: StartedTestContainer;
const harnesses: Harness[] = [];

const ada: StubIdentity = {
  sub: "g-ada",
  email: "ada@example.com",
  email_verified: true,
  name: "Ada Lovelace",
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
const sessions = (h: Harness) => h.mongo.db(h.dbName).collection("session");
const headers = (jar: Jar) => new Headers({ cookie: jar.header() });
const roleOf = async (h: Harness, jar: Jar) =>
  decodeJwt((await mintGatewayToken(headers(jar), h.auth)) ?? "").role;

describe("FR-AUTH-05 roles", () => {
  it("gives a new user the role user and no ban", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    expect(await users(h).findOne({ email: ada.email })).toMatchObject({
      role: "user",
      banned: false,
    });
    expect(await roleOf(h, jar)).toBe("user");
  });

  it("puts the stored role into the Gateway JWT, and only exactly 'admin' counts", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);

    await users(h).updateOne({ email: ada.email }, { $set: { role: "admin" } });
    // A fresh session read: drop the Redis copy of the session, which also holds the user.
    for (const key of await h.keys()) await h.redis.del(key);
    expect(await roleOf(h, jar)).toBe("admin");

    for (const odd of ["Admin", "superuser", "admin,user", ""]) {
      await users(h).updateOne({ email: ada.email }, { $set: { role: odd } });
      for (const key of await h.keys()) await h.redis.del(key);
      expect(await roleOf(h, jar), `role ${JSON.stringify(odd)}`).toBe("user");
    }
  });

  it("AUTH-16 cannot be raised by the user: role is not accepted as input", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    const res = await h.auth.handler(
      new Request(`${h.config.origin}/api/auth/update-user`, {
        method: "POST",
        headers: {
          "content-type": "application/json",
          origin: h.config.origin,
          cookie: jar.header(),
        },
        body: JSON.stringify({ name: "Ada L.", role: "admin", banned: false }),
      }),
    );
    expect(res.status).toBeLessThan(500);
    expect(await users(h).findOne({ email: ada.email })).toMatchObject({ role: "user" });
    expect(await roleOf(h, jar)).toBe("user");
  });
});

describe("AS-1 / AZ-5 the admin plugin's HTTP endpoints are closed", () => {
  it("answers 404 on every one of them, for an admin session too", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    await users(h).updateOne({ email: ada.email }, { $set: { role: "admin" } });
    for (const key of await h.keys()) await h.redis.del(key);

    for (const path of ADMIN_PLUGIN_PATHS) {
      for (const method of ["GET", "POST"]) {
        const res = await h.auth.handler(
          new Request(`${h.config.origin}/api/auth${path}`, {
            method,
            headers: {
              "content-type": "application/json",
              origin: h.config.origin,
              cookie: jar.header(),
            },
            ...(method === "POST" ? { body: "{}" } : {}),
          }),
        );
        expect(res.status, `${method} ${path}`).toBe(404);
      }
    }
  });

  it("keeps server-side minting working for an admin", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    await users(h).updateOne({ email: ada.email }, { $set: { role: "admin" } });
    for (const key of await h.keys()) await h.redis.del(key);
    expect(await roleOf(h, jar)).toBe("admin");
  });
});

describe("AUTH-06 / FR-AUTH-07 banned users", () => {
  const failure = async (h: Harness) => {
    const { callback, location, jar } = await signIn(h, ada);
    expect(callback.status).toBe(302);
    const url = new URL(location ?? "", h.config.origin);
    return { url, jar };
  };

  it("sends a banned user to /login?error=account_disabled and starts no session", async () => {
    const h = await harness();
    await signIn(h, ada);
    const before = await sessions(h).countDocuments();
    await users(h).updateOne({ email: ada.email }, { $set: { banned: true, banReason: "abuse" } });

    const { url, jar } = await failure(h);
    expect(url.pathname).toBe("/login");
    expect(url.searchParams.get("error")).toBe("account_disabled");
    expect(jar.names()).not.toContain("cs.session_token");
    expect(await sessions(h).countDocuments()).toBe(before);
  });

  it("lets the user back in once the ban is lifted", async () => {
    const h = await harness();
    await signIn(h, ada);
    await users(h).updateOne({ email: ada.email }, { $set: { banned: true } });
    expect((await failure(h)).url.searchParams.get("error")).toBe("account_disabled");

    await users(h).updateOne({ email: ada.email }, { $set: { banned: false } });
    const { location, jar } = await signIn(h, ada);
    expect(location).toBe("/dashboard");
    expect(jar.names()).toContain("cs.session_token");
  });

  it("lets the user in again when a timed ban has expired", async () => {
    const h = await harness();
    await signIn(h, ada);
    await users(h).updateOne(
      { email: ada.email },
      { $set: { banned: true, banExpires: new Date(Date.now() - 60_000) } },
    );
    const { location } = await signIn(h, ada);
    expect(location).toBe("/dashboard");
  });

  it("keeps refusing while a timed ban is still running", async () => {
    const h = await harness();
    await signIn(h, ada);
    await users(h).updateOne(
      { email: ada.email },
      { $set: { banned: true, banExpires: new Date(Date.now() + 3_600_000) } },
    );
    expect((await failure(h)).url.searchParams.get("error")).toBe("account_disabled");
  });
});
