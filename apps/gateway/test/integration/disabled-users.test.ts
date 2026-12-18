// FR-AUTH-07 on real MongoDB and Redis: user_limits.disabled is the source of truth and
// cs:auth:deny its fast copy. Covers the T-AUTH-003 acceptance: non-admin 403, and a disabled user
// 403 on the very next request, with a token that is still valid.
import { Router } from "express";
import request from "supertest";
import type { StartedMongoDBContainer } from "@testcontainers/mongodb";
import type { StartedTestContainer } from "testcontainers";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createKeys } from "../../src/data/keys.ts";
import { userLimitsModel } from "../../src/data/models/userLimits.ts";
import { connectRedis, type RedisClients } from "../../src/data/redis.ts";
import { requireUser } from "../../src/http/middleware/auth.ts";
import { requireAdmin } from "../../src/http/middleware/authorize.ts";
import { createDenylist } from "../../src/modules/auth/denylist.ts";
import { createDisabledUsers } from "../../src/modules/auth/disabled-users.ts";
import { createUserJwtVerifier } from "../../src/modules/auth/jwt.ts";
import { AUDIENCE, ISSUER, TestIdp } from "../helpers/idp.ts";
import { makeApp } from "../helpers/app.ts";
import { mongoUri, openFreshDb, redisUrl, startMongo, startRedis, type TestDb } from "./helpers.ts";

let mongo: StartedMongoDBContainer;
let redisBox: StartedTestContainer;
let clients: RedisClients;
let db: TestDb;
const idp = new TestIdp();
const keys = createKeys("it");
const deny = () => createDenylist(clients.cmd, keys);
const members = async () => (await clients.cmd.smembers(keys.denylist().name)).sort();

beforeAll(async () => {
  [mongo, redisBox] = await Promise.all([startMongo(), startRedis()]);
  clients = await connectRedis({ url: redisUrl(redisBox) });
  db = await openFreshDb(mongoUri(mongo));
  await idp.start();
});
afterAll(async () => {
  await db?.close();
  await clients?.close();
  await idp.stop();
  await Promise.all([mongo?.stop(), redisBox?.stop()]);
});

const limits = () => userLimitsModel(db.connection);
const service = () => createDisabledUsers({ limits: limits(), denylist: deny() });

function app() {
  const verifier = createUserJwtVerifier({ issuer: ISSUER, audience: AUDIENCE, jwksUrl: idp.url });
  const auth = requireUser({ verifier, denylist: deny() });
  const router = Router();
  router.get("/me", auth, (req, res) => res.json({ user: req.user }));
  router.get("/admin/ping", auth, requireAdmin, (_req, res) => res.json({ ok: true }));
  return makeApp({ v1Routers: [router] }).app;
}
const call = async (a: ReturnType<typeof app>, path: string, sub: string, role = "user") =>
  request(a)
    .get(`/api/v1${path}`)
    .set("Authorization", `Bearer ${await idp.mint({ sub, role })}`);

describe("FR-AUTH-07 rebuild from user_limits.disabled", () => {
  it("makes the Redis set exactly the disabled users, dropping stale members", async () => {
    await limits().deleteMany({});
    await limits().create([
      { userId: "usr_off_1", disabled: true },
      { userId: "usr_off_2", disabled: true, disabledReason: "abuse" },
      { userId: "usr_on", disabled: false },
    ]);
    await deny().replaceAll(["usr_stale", "usr_on"]);

    expect(await service().rebuild()).toBe(2);
    expect(await members()).toEqual(["usr_off_1", "usr_off_2"]);
    expect(await clients.cmd.ttl(keys.denylist().name)).toBe(-1);
  });

  it("empties the set when nobody is disabled", async () => {
    await limits().deleteMany({});
    await deny().replaceAll(["usr_stale"]);
    expect(await service().rebuild()).toBe(0);
    expect(await members()).toEqual([]);
  });

  it("holds more users than one SADD batch", async () => {
    await limits().deleteMany({});
    const ids = Array.from({ length: 2500 }, (_, i) => `usr_bulk_${i}`);
    await limits().insertMany(ids.map((userId) => ({ userId, disabled: true })));
    expect(await service().rebuild()).toBe(2500);
    expect(await clients.cmd.scard(keys.denylist().name)).toBe(2500);
    await limits().deleteMany({});
    await service().rebuild();
  });

  it("a rebuilt user is refused on the first request", async () => {
    await limits().deleteMany({});
    await limits().create({ userId: "usr_boot", disabled: true });
    await service().rebuild();
    const res = await call(app(), "/me", "usr_boot");
    expect(res.status).toBe(403);
    expect(res.body.error.code).toBe("ACCOUNT_DISABLED");
    expect((await call(app(), "/me", "usr_fine")).status).toBe(200);
  });
});

describe("T-AUTH-003 acceptance", () => {
  it("non-admin gets 403 and an admin gets 200 on the same route", async () => {
    await limits().deleteMany({});
    await service().rebuild();
    const a = app();
    const asUser = await call(a, "/admin/ping", "usr_plain", "user");
    expect(asUser.status).toBe(403);
    expect(asUser.body.error.code).toBe("FORBIDDEN");
    expect((await call(a, "/admin/ping", "usr_boss", "admin")).status).toBe(200);
  });

  it("a disabled user gets 403 on the very next request, with a token that has not expired", async () => {
    await limits().deleteMany({});
    await service().rebuild();
    const a = app();
    const token = await idp.mint({ sub: "usr_target" });
    const get = () => request(a).get("/api/v1/me").set("Authorization", `Bearer ${token}`);
    expect((await get()).status).toBe(200);

    await service().disable("usr_target", { adminId: "adm_1", reason: "abuse" });
    const blocked = await get();
    expect(blocked.status).toBe(403);
    expect(blocked.body.error.code).toBe("ACCOUNT_DISABLED");
    expect(await limits().findOne({ userId: "usr_target" }).lean()).toMatchObject({
      disabled: true,
      disabledReason: "abuse",
      updatedBy: "adm_1",
    });

    await service().enable("usr_target", { adminId: "adm_1" });
    expect((await get()).status).toBe(200);
    const row = await limits().findOne({ userId: "usr_target" }).lean();
    expect(row).toMatchObject({ disabled: false, updatedBy: "adm_1" });
    expect(row).not.toHaveProperty("disabledReason");
  });

  it("a disabled admin is refused before the role check, so the role gives no way around a ban", async () => {
    await limits().deleteMany({});
    await service().rebuild();
    await service().disable("usr_boss2", { adminId: "adm_1", reason: "compromised" });
    const res = await call(app(), "/admin/ping", "usr_boss2", "admin");
    expect(res.status).toBe(403);
    expect(res.body.error.code).toBe("ACCOUNT_DISABLED");
  });

  it("a Redis flush loses the copy and the next rebuild restores it from MongoDB", async () => {
    await limits().deleteMany({});
    await service().disable("usr_flush", { adminId: "adm_1", reason: "x" });
    await clients.cmd.del(keys.denylist().name);
    expect((await call(app(), "/me", "usr_flush")).status).toBe(200); // the gap a rebuild closes
    await service().rebuild();
    expect((await call(app(), "/me", "usr_flush")).status).toBe(403);
  });
});
