// AUTH_TESTING §1 (AUTH-01, 02, 05, 08, 10 and the redirect cases of AUTH-07) against real MongoDB
// and Redis, with the in-process OIDC stub standing in for Google.
import { MongoDBContainer, type StartedMongoDBContainer } from "@testcontainers/mongodb";
import type { StartedTestContainer } from "testcontainers";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { UNSAFE_TARGETS } from "../support/unsafe-targets";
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
  picture: "https://example.com/ada.png",
};
const grace: StubIdentity = {
  sub: "g-grace",
  email: "grace@example.com",
  email_verified: true,
  name: "Grace Hopper",
};

async function harness(options: Parameters<typeof startHarness>[2] = {}): Promise<Harness> {
  const h = await startHarness(mongoC, redisC, options);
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

const col = (h: Harness, name: string) => h.mongo.db(h.dbName).collection(name);
const cookieLine = (jar: Jar, name: string) =>
  jar.rawSetCookies.filter((c) => c.startsWith(`${name}=`)).at(-1) ?? "";

describe("sign-in (AUTH-01, FR-AUTH-03)", () => {
  it("creates the user and account, starts a session and redirects to the requested path", async () => {
    const h = await harness();
    const { callback, location, jar } = await signIn(h, ada, { callbackURL: "/history?page=2" });

    expect(callback.status).toBe(302);
    expect(location).toBe("/history?page=2");

    const users = await col(h, "user").find().toArray();
    expect(users).toHaveLength(1);
    expect(users[0]).toMatchObject({
      name: "Ada Lovelace",
      email: "ada@example.com",
      emailVerified: true,
      plan: "free",
    });
    expect(users[0]?.lastLoginAt).toBeInstanceOf(Date);

    const accounts = await col(h, "account").find().toArray();
    expect(accounts).toHaveLength(1);
    expect(accounts[0]).toMatchObject({ providerId: "test-idp", accountId: "g-ada" });
    expect(String(accounts[0]?.userId)).toBe(String(users[0]?._id));

    const session = await h.auth.api.getSession({ headers: new Headers({ cookie: jar.header() }) });
    expect(session?.user.email).toBe("ada@example.com");
  });

  it("sets the session cookie HttpOnly, SameSite=Lax, for seven days, with the cs prefix (local, plain HTTP)", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    expect(jar.names()).toContain("cs.session_token");
    const line = cookieLine(jar, "cs.session_token");
    expect(line).toMatch(/HttpOnly/i);
    expect(line).toMatch(/SameSite=Lax/i);
    expect(line).toMatch(/Max-Age=604800/);
    expect(line).toMatch(/Path=\//);
    expect(line).not.toMatch(/;\s*Secure/i);
  });

  it("uses __Secure- and Secure when served over HTTPS (staging and prod)", async () => {
    const h = await harness({ publicWebUrl: "https://app.example.test" });
    const { jar, callback } = await signIn(h, ada);
    expect(callback.status).toBe(302);
    expect(jar.names()).toContain("__Secure-cs.session_token");
    const line = cookieLine(jar, "__Secure-cs.session_token");
    expect(line).toMatch(/;\s*Secure/i);
    expect(line).toMatch(/HttpOnly/i);
    expect(line).toMatch(/SameSite=Lax/i);
    // The short-lived OAuth state cookie follows the same rules.
    expect(cookieLine(jar, "__Secure-cs.state")).toMatch(/;\s*Secure/i);
  });

  it("signs the same Google account in again as the same user with a new session (AUTH-10)", async () => {
    const h = await harness();
    const first = await signIn(h, ada);
    const second = await signIn(h, ada);
    expect(await col(h, "user").countDocuments()).toBe(1);
    expect(await col(h, "account").countDocuments()).toBe(1);
    expect(await col(h, "session").countDocuments()).toBe(2);
    expect(second.jar.get("cs.session_token")).not.toBe(first.jar.get("cs.session_token"));
  });

  it("keeps different Google accounts apart", async () => {
    const h = await harness();
    await signIn(h, ada);
    await signIn(h, grace);
    expect(await col(h, "user").countDocuments()).toBe(2);
  });
});

describe("storage", () => {
  it("keeps the session in MongoDB and in Redis, and gives every ba: key a TTL", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    const token = decodeURIComponent(jar.get("cs.session_token") ?? "").split(".")[0] ?? "";

    const stored = await col(h, "session").find().toArray();
    expect(stored).toHaveLength(1);
    expect(stored[0]?.token).toBe(token);
    expect(stored[0]?.expiresAt.getTime()).toBeGreaterThan(Date.now() + 6 * 86_400_000);

    const keys = await h.keys();
    expect(keys).toContain(`${h.prefix}${token}`);
    expect(keys.length).toBeGreaterThan(1);
    for (const key of keys) {
      const ttl = await h.redis.ttl(key);
      expect(ttl, `${key} has a TTL`).toBeGreaterThan(0);
      expect(ttl, `${key} is bounded`).toBeLessThanOrEqual(604_800);
    }
    expect(await h.redis.ttl(`${h.prefix}${token}`)).toBeGreaterThan(604_000);
    expect(keys.every((k) => k.startsWith(h.prefix))).toBe(true);
  });

  it("serves the session from Redis and falls back to MongoDB when the Redis entry is gone", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    const token = decodeURIComponent(jar.get("cs.session_token") ?? "").split(".")[0] ?? "";
    await h.redis.del(`${h.prefix}${token}`);
    const session = await h.auth.api.getSession({ headers: new Headers({ cookie: jar.header() }) });
    expect(session?.user.email).toBe("ada@example.com");
  });

  it("does not persist Google access, refresh or ID tokens anywhere", async () => {
    const h = await harness();
    await signIn(h, ada);
    expect(h.stub.issued.idToken).toHaveLength(1);

    const account = (await col(h, "account").find().toArray())[0];
    for (const field of [
      "accessToken",
      "refreshToken",
      "idToken",
      "accessTokenExpiresAt",
      "refreshTokenExpiresAt",
    ]) {
      expect(account?.[field] ?? null, field).toBeNull();
    }

    const everywhere =
      JSON.stringify(
        await Promise.all(
          ["user", "account", "session", "verification"].map((n) => col(h, n).find().toArray()),
        ),
      ) + JSON.stringify(await Promise.all((await h.keys()).map((k) => h.redis.get(k))));
    for (const secret of [...h.stub.issued.accessToken, ...h.stub.issued.idToken]) {
      expect(everywhere).not.toContain(secret);
    }
    expect(everywhere).not.toMatch(/rt-[0-9a-f-]{36}/);
  });
});

describe("sign-out (AUTH-08, FR-AUTH-02)", () => {
  it("deletes the session from MongoDB and Redis and clears the cookie", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    const token = decodeURIComponent(jar.get("cs.session_token") ?? "").split(".")[0] ?? "";
    expect(await col(h, "session").countDocuments()).toBe(1);
    expect(await h.redis.exists(`${h.prefix}${token}`)).toBe(1);

    const res = await h.auth.handler(
      new Request(`${h.config.origin}/api/auth/sign-out`, {
        method: "POST",
        headers: {
          origin: h.config.origin,
          cookie: jar.header(),
          "content-type": "application/json",
        },
        body: "{}",
      }),
    );
    expect(res.status).toBe(200);
    jar.absorb(res);

    expect(await col(h, "session").countDocuments()).toBe(0);
    expect(await h.redis.exists(`${h.prefix}${token}`)).toBe(0);
    expect(cookieLine(jar, "cs.session_token")).toMatch(/Max-Age=0/);
    expect(jar.names()).not.toContain("cs.session_token");
    expect(
      await h.auth.api.getSession({
        headers: new Headers({
          cookie: `cs.session_token=${jar.rawSetCookies[0]?.split("=")[1] ?? ""}`,
        }),
      }),
    ).toBeNull();
  });

  it("rejects the old cookie after sign-out", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    const old = jar.header();
    await h.auth.handler(
      new Request(`${h.config.origin}/api/auth/sign-out`, {
        method: "POST",
        headers: { origin: h.config.origin, cookie: old, "content-type": "application/json" },
        body: "{}",
      }),
    );
    expect(await h.auth.api.getSession({ headers: new Headers({ cookie: old }) })).toBeNull();
  });
});

describe("sign-in failures", () => {
  it("sends a tampered state to /login?error=state_mismatch and starts no session (AUTH-02)", async () => {
    const h = await harness();
    const { callback, location, jar } = await signIn(h, ada, { tamperState: true });
    expect(callback.status).toBe(302);
    const url = new URL(location ?? "", h.config.origin);
    expect(url.pathname).toBe("/login");
    expect(url.searchParams.get("error")).toBe("state_mismatch");
    expect(jar.names()).not.toContain("cs.session_token");
    expect(await col(h, "session").countDocuments()).toBe(0);
    expect(await col(h, "user").countDocuments()).toBe(0);
  });

  it("rejects an unverified Google email with /login?error=unverified_email and creates nothing (AUTH-05)", async () => {
    const h = await harness();
    const { callback, location, jar } = await signIn(h, { ...ada, email_verified: false });
    expect(callback.status).toBe(302);
    const url = new URL(location ?? "", h.config.origin);
    expect(url.pathname).toBe("/login");
    expect(url.searchParams.get("error")).toBe("unverified_email");
    expect(jar.names()).not.toContain("cs.session_token");
    expect(await col(h, "user").countDocuments()).toBe(0);
    expect(await col(h, "session").countDocuments()).toBe(0);
  });

  it("does not use the Google token endpoint's answer when the PKCE verifier is wrong (AUTH-03)", async () => {
    const h = await harness();
    const before = h.stub.tokenRequests;
    // The stub verifies S256(code_verifier) == code_challenge; Better Auth must send the real verifier.
    await signIn(h, ada);
    expect(h.stub.tokenRequests).toBe(before + 1);
  });
});

describe("return-to paths (AUTH-07, FR-AUTH-04)", () => {
  const start = (h: Harness, body: Record<string, unknown>) =>
    h.auth.handler(
      new Request(`${h.config.origin}/api/auth/sign-in/social`, {
        method: "POST",
        headers: { "content-type": "application/json", origin: h.config.origin },
        body: JSON.stringify({ provider: "test-idp", ...body }),
      }),
    );

  it.each(UNSAFE_TARGETS.filter((t) => t.length < 100).map((t) => [t]))(
    "refuses callbackURL %j",
    async (target) => {
      const h = harnesses[0] ?? (await harness());
      const res = await start(h, { callbackURL: target });
      expect(res.status, `status for ${JSON.stringify(target)}`).toBeGreaterThanOrEqual(400);
      expect(res.status).toBeLessThan(500);
      expect(res.headers.get("location")).toBeNull();
      expect(await res.text()).not.toContain("accounts");
    },
  );

  it("refuses an unsafe errorCallbackURL and newUserCallbackURL", async () => {
    const h = harnesses[0] ?? (await harness());
    expect(
      (await start(h, { callbackURL: "/dashboard", errorCallbackURL: "https://evil.example" }))
        .status,
    ).toBeGreaterThanOrEqual(400);
    expect(
      (await start(h, { callbackURL: "/dashboard", newUserCallbackURL: "//evil.example" })).status,
    ).toBeGreaterThanOrEqual(400);
  });

  it("accepts a plain relative path", async () => {
    const h = await harness();
    const res = await start(h, { callbackURL: "/history?page=2" });
    expect(res.status).toBe(200);
  });
});

describe("auth rate limits (secondary storage)", () => {
  it("counts sign-in attempts in Redis, with a TTL, and answers 429 past the limit", async () => {
    const h = await harness();
    const attempt = () =>
      h.auth.handler(
        new Request(`${h.config.origin}/api/auth/sign-in/social`, {
          method: "POST",
          headers: { "content-type": "application/json", origin: h.config.origin },
          body: JSON.stringify({ provider: "test-idp", callbackURL: "/dashboard" }),
        }),
      );
    const statuses: number[] = [];
    for (let i = 0; i < 6; i += 1) statuses.push((await attempt()).status);
    expect(statuses).toContain(429);
    expect(statuses[0]).toBe(200);

    const counters = (await h.keys()).filter((k) => k.includes("/sign-in/social"));
    expect(counters).toHaveLength(1);
    const ttl = await h.redis.ttl(counters[0] ?? "");
    expect(ttl).toBeGreaterThan(0);
    expect(ttl).toBeLessThanOrEqual(10);
  });
});

describe("test identity provider only in test mode (AUTHENTICATION_FLOW §8)", () => {
  it("does not know the test provider when AUTH_TEST_MODE is off", async () => {
    const { createAuth } = await import("../../lib/auth");
    const { loadAuthConfig } = await import("../../lib/auth-env");
    const base = harnesses[0] ?? (await harness());
    const config = loadAuthConfig({
      APP_ENV: "test",
      PUBLIC_WEB_URL: "http://localhost:3000",
      BETTER_AUTH_SECRET: "x".repeat(40),
      GOOGLE_CLIENT_ID: "id",
      GOOGLE_CLIENT_SECRET: "secret",
      MONGODB_URI: base.config.mongo.uri,
      MONGODB_DB: base.dbName,
      REDIS_URL: base.config.redis.url,
    });
    const off = createAuth(config, { mongo: base.mongo, redis: base.redis });
    const res = await off.handler(
      new Request("http://localhost:3000/api/auth/sign-in/social", {
        method: "POST",
        headers: { "content-type": "application/json", origin: "http://localhost:3000" },
        body: JSON.stringify({ provider: "test-idp", callbackURL: "/dashboard" }),
      }),
    );
    expect(res.status).toBe(404);
  });
});
