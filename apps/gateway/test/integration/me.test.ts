// T-GW-002 on real MongoDB and Redis: GET /me and GET /config through the route registry, with the
// real migrations (unique indexes) and the real denylist. FR-AUTH-03, FR-PREF-01, AZ-2.
import { validateResponse } from "contracts/harness";
import { Types } from "mongoose";
import request from "supertest";
import type { StartedMongoDBContainer } from "@testcontainers/mongodb";
import type { StartedTestContainer } from "testcontainers";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createKeys } from "../../src/data/keys.ts";
import { preferencesModel } from "../../src/data/models/preferences.ts";
import { userLimitsModel } from "../../src/data/models/userLimits.ts";
import { connectRedis, type RedisClients } from "../../src/data/redis.ts";
import { migrateUp } from "../../src/data/migrate.ts";
import { createUsersReader } from "../../src/data/users.ts";
import { v1Router } from "../../src/http/routes/v1/index.ts";
import { createAccount } from "../../src/modules/account/me.ts";
import { createDenylist } from "../../src/modules/auth/denylist.ts";
import { createUserJwtVerifier } from "../../src/modules/auth/jwt.ts";
import { createPreferences } from "../../src/modules/preferences/preferences.ts";
import { AUDIENCE, ISSUER, TestIdp } from "../helpers/idp.ts";
import { makeApp, makeConfig } from "../helpers/app.ts";
import {
  mongoUri,
  openFreshDb,
  REAL_MIGRATIONS,
  redisUrl,
  runOptions,
  startMongo,
  startRedis,
  type TestDb,
} from "./helpers.ts";

let mongo: StartedMongoDBContainer;
let redisBox: StartedTestContainer;
let clients: RedisClients;
let db: TestDb;
const idp = new TestIdp();
const keys = createKeys("it");
/** Fixed time: the quota day and the reset instant come from it, not from the wall clock. */
const NOW = new Date("2027-01-20T10:00:00.000Z");

beforeAll(async () => {
  [mongo, redisBox] = await Promise.all([startMongo(), startRedis()]);
  clients = await connectRedis({ url: redisUrl(redisBox) });
  db = await openFreshDb(mongoUri(mongo));
  await migrateUp(runOptions(db.db, REAL_MIGRATIONS));
  await idp.start();
});
afterAll(async () => {
  await db?.close();
  await clients?.close();
  await idp.stop();
  await Promise.all([mongo?.stop(), redisBox?.stop()]);
});

const users = () => db.db.collection("user");
const prefs = () => preferencesModel(db.connection);
const limits = () => userLimitsModel(db.connection);

function build() {
  const account = createAccount({
    users: createUsersReader(db.db),
    preferences: createPreferences(prefs()),
    limits: limits(),
    redis: clients.cmd,
    keys,
  });
  const verifier = createUserJwtVerifier({ issuer: ISSUER, audience: AUDIENCE, jwksUrl: idp.url });
  const config = makeConfig();
  const router = v1Router(
    { account, config },
    {
      auth: { verifier, denylist: createDenylist(clients.cmd, keys) },
      flags: config.flags,
      clock: () => NOW,
    },
  );
  return makeApp({ v1Routers: [router] });
}

/** A user as Better Auth's MongoDB adapter stores it: an ObjectId `_id`, and the same hex as the JWT `sub`. */
async function seedUser(extra: Record<string, unknown> = {}) {
  const _id = new Types.ObjectId();
  await users().insertOne({
    _id,
    name: "Ada Lovelace",
    email: "ada@example.com",
    emailVerified: true,
    image: "https://example.com/ada.png",
    role: "user",
    banned: false,
    createdAt: NOW,
    updatedAt: NOW,
    ...extra,
  });
  return _id.toHexString();
}
const me = async (app: ReturnType<typeof build>["app"], sub: string, role = "user") =>
  request(app)
    .get("/api/v1/me")
    .set("Authorization", `Bearer ${await idp.mint({ sub, role })}`);

describe("T-GW-002 acceptance: the first call creates default preferences (FR-PREF-01)", () => {
  it("has no preferences before, the documented defaults after, and keeps one document", async () => {
    const { app } = build();
    const sub = await seedUser();
    expect(await prefs().countDocuments({ userId: sub })).toBe(0);

    const first = await me(app, sub);
    expect(first.status).toBe(200);
    expect(first.body.preferences).toEqual({
      defaultLanguage: "auto",
      policy: "balanced",
      minSeverity: "low",
      rulePacks: ["c-core", "py-core", "js-core"],
      theme: "system",
      saveCode: false,
      prBot: { minSeverity: "medium", maxInlineComments: 25 },
    });
    expect(await prefs().countDocuments({ userId: sub })).toBe(1);
    const stored = await prefs().findOne({ userId: sub }).lean();
    expect(stored?.createdAt).toBeInstanceOf(Date);

    const second = await me(app, sub);
    expect(second.body.preferences).toEqual(first.body.preferences);
    expect(await prefs().countDocuments({ userId: sub })).toBe(1);
  });

  it("ten first calls at once still create exactly one document, and all succeed", async () => {
    const { app } = build();
    const sub = await seedUser({ email: "race@example.com" });
    const results = await Promise.all(Array.from({ length: 10 }, () => me(app, sub)));
    expect(results.map((r) => r.status)).toEqual(Array(10).fill(200));
    expect(await prefs().countDocuments({ userId: sub })).toBe(1);
  });

  it("returns the stored values once they exist, and never touches another user's document (AZ-2)", async () => {
    const { app } = build();
    const a = await seedUser({ email: "a@example.com" });
    const b = await seedUser({ email: "b@example.com" });
    await prefs().create({ userId: a, theme: "dark", saveCode: true, rulePacks: ["c-core"] });

    const resA = await me(app, a);
    expect(resA.body.preferences).toMatchObject({
      theme: "dark",
      saveCode: true,
      rulePacks: ["c-core"],
    });
    const resB = await me(app, b);
    expect(resB.body.preferences).toMatchObject({ theme: "system", saveCode: false });
    expect(await prefs().countDocuments({ userId: b })).toBe(1);
    expect((await prefs().findOne({ userId: a }).lean())?.theme).toBe("dark");
  });
});

describe("FR-AUTH-03 GET /me", () => {
  it("returns the profile, role from the token, limits and recent, and matches the contract", async () => {
    const { app } = build();
    const sub = await seedUser({ email: "me@example.com", name: "Me Myself" });
    const res = await me(app, sub, "admin");
    expect(res.status).toBe(200);
    expect(res.body.user).toEqual({
      id: sub,
      name: "Me Myself",
      email: "me@example.com",
      image: "https://example.com/ada.png",
      role: "admin",
    });
    expect(res.body.limits).toEqual({
      dailyQuota: 100,
      usedToday: 0,
      resetsAt: "2027-01-21T00:00:00.000Z",
    });
    expect(res.body.recent).toEqual([]);
    expect(
      validateResponse({
        contract: "gateway",
        method: "get",
        path: "/me",
        status: 200,
        body: res.body,
        mediaType: res.headers["content-type"],
      }).errors,
    ).toEqual([]);
    expect(res.headers["cache-control"]).toBe("no-store");
  });

  it("sends no storage fields, no other user's data, and logs no name or email", async () => {
    const { app, logs } = build();
    const sub = await seedUser({ email: "private@example.com", name: "Private Person" });
    await seedUser({ email: "someone-else@example.com" });
    const res = await me(app, sub);
    const text = JSON.stringify(res.body);
    for (const leak of [
      "_id",
      "userId",
      "createdAt",
      "updatedAt",
      "someone-else",
      "banned",
      "emailVerified",
    ]) {
      expect(text, leak).not.toContain(leak);
    }
    expect(logs.text).not.toContain("private@example.com");
    expect(logs.text).not.toContain("Private Person");
  });

  it("shows image as null when the user has none", async () => {
    const { app } = build();
    const none = await me(app, await seedUser({ email: "n1@example.com", image: undefined }));
    expect(none.body.user.image).toBeNull();
    const empty = await me(app, await seedUser({ email: "n2@example.com", image: "" }));
    expect(empty.body.user.image).toBeNull();
  });

  it("finds a user whose id was stored as a string too", async () => {
    const { app } = build();
    const id = "usr_string_id_01";
    await users().insertOne({
      _id: id as never,
      name: "Str",
      email: "str@example.com",
      role: "user",
    });
    expect((await me(app, id)).body.user.id).toBe(id);
  });

  it("answers 401 for a valid token whose account no longer exists", async () => {
    const { app } = build();
    const res = await me(app, new Types.ObjectId().toHexString());
    expect(res.status).toBe(401);
    expect(res.body.error.code).toBe("UNAUTHENTICATED");
  });

  it("uses the admin-set daily quota and the Redis counter of the current UTC day", async () => {
    const { app } = build();
    const sub = await seedUser({ email: "quota@example.com" });
    await limits().create({ userId: sub, dailyQuota: 7 });
    await clients.cmd.set(keys.quota(sub, "20270120").name, "3", "EX", 60);
    await clients.cmd.set(keys.quota(sub, "20270119").name, "99", "EX", 60); // yesterday: not counted
    const res = await me(app, sub);
    expect(res.body.limits).toMatchObject({ dailyQuota: 7, usedToday: 3 });
    // Reading never writes: the counter keeps its value and TTL.
    expect(await clients.cmd.get(keys.quota(sub, "20270120").name)).toBe("3");
  });

  it("does not create a user_limits row just by being read", async () => {
    const { app } = build();
    const sub = await seedUser({ email: "nolimit@example.com" });
    await me(app, sub);
    expect(await limits().countDocuments({ userId: sub })).toBe(0);
  });

  it("refuses a disabled user before reading anything", async () => {
    const { app } = build();
    const sub = await seedUser({ email: "off@example.com" });
    await createDenylist(clients.cmd, keys).deny(sub);
    const res = await me(app, sub);
    expect(res.status).toBe(403);
    expect(res.body.error.code).toBe("ACCOUNT_DISABLED");
    expect(await prefs().countDocuments({ userId: sub })).toBe(0);
    await createDenylist(clients.cmd, keys).undeny(sub);
  });

  it("answers 401 without a token and 400 for an unknown query parameter", async () => {
    const { app } = build();
    expect((await request(app).get("/api/v1/me")).status).toBe(401);
    const sub = await seedUser({ email: "q@example.com" });
    const bad = await request(app)
      .get("/api/v1/me?include=everything")
      .set("Authorization", `Bearer ${await idp.mint({ sub })}`);
    expect(bad.status).toBe(400);
    expect(bad.body.error.code).toBe("VALIDATION_ERROR");
  });
});

describe("GET /config (guests allowed)", () => {
  it("answers a guest and a signed-in user with the same body, matching the contract", async () => {
    const { app } = build();
    const guest = await request(app).get("/api/v1/config");
    expect(guest.status).toBe(200);
    const signed = await request(app)
      .get("/api/v1/config")
      .set(
        "Authorization",
        `Bearer ${await idp.mint({ sub: await seedUser({ email: "c@example.com" }) })}`,
      );
    expect(signed.body).toEqual(guest.body);
    expect(
      validateResponse({
        contract: "gateway",
        method: "get",
        path: "/config",
        status: 200,
        body: guest.body,
        mediaType: guest.headers["content-type"],
      }).errors,
    ).toEqual([]);
    expect(guest.body.flags).toMatchObject({ guestMode: true, prBot: false, maintenance: false });
    expect(guest.body.limits).toEqual({
      snippetMaxLines: 2000,
      snippetMaxBytes: 204800,
      uploadMaxFiles: 50,
      uploadMaxZipBytes: 10485760,
    });
  });

  it("refuses a broken token instead of treating the caller as a guest", async () => {
    const { app } = build();
    const res = await request(app).get("/api/v1/config").set("Authorization", "Bearer not.a.token");
    expect(res.status).toBe(401);
  });

  it("reads nothing from MongoDB or Redis, so it works with both gone", async () => {
    const config = makeConfig();
    const verifier = createUserJwtVerifier({
      issuer: ISSUER,
      audience: AUDIENCE,
      jwksUrl: idp.url,
    });
    const dead = {
      getMe: async () => {
        throw new Error("must not be called");
      },
    };
    const router = v1Router(
      { account: dead, config },
      {
        auth: { verifier, denylist: createDenylist(clients.cmd, keys) },
        flags: config.flags,
        clock: () => NOW,
      },
    );
    const res = await request(makeApp({ v1Routers: [router] }).app).get("/api/v1/config");
    expect(res.status).toBe(200);
  });
});
