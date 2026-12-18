// AUTH-17 on a real Redis: the denylist is a TTL-less set, read on every request after the token
// has verified (AUTHENTICATION_FLOW §3.2 check 5, REDIS_DESIGN §4.4).
import { Router } from "express";
import request from "supertest";
import type { StartedTestContainer } from "testcontainers";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createKeys } from "../../src/data/keys.ts";
import { connectRedis, type RedisClients } from "../../src/data/redis.ts";
import { requireUser } from "../../src/http/middleware/auth.ts";
import { createDenylist } from "../../src/modules/auth/denylist.ts";
import { createUserJwtVerifier } from "../../src/modules/auth/jwt.ts";
import { AUDIENCE, ISSUER, TestIdp } from "../helpers/idp.ts";
import { makeApp } from "../helpers/app.ts";
import { redisUrl, startRedis } from "./helpers.ts";

let container: StartedTestContainer;
let clients: RedisClients;
const idp = new TestIdp();
const keys = createKeys("it");

beforeAll(async () => {
  container = await startRedis();
  clients = await connectRedis({ url: redisUrl(container) });
  await idp.start();
});
afterAll(async () => {
  await clients?.close();
  await idp.stop();
  await container?.stop();
});

function app() {
  const router = Router();
  const verifier = createUserJwtVerifier({ issuer: ISSUER, audience: AUDIENCE, jwksUrl: idp.url });
  router.get(
    "/whoami",
    requireUser({ verifier, denylist: createDenylist(clients.cmd, keys) }),
    (req, res) => {
      res.json({ user: req.user });
    },
  );
  return makeApp({ v1Routers: [router] }).app;
}
const get = async (a: ReturnType<typeof app>, sub: string) =>
  request(a)
    .get("/api/v1/whoami")
    .set("Authorization", `Bearer ${await idp.mint({ sub })}`);

describe("AUTH-17 denylist on Redis", () => {
  it("blocks a denied user on the next request and lets them back after undeny", async () => {
    const a = app();
    const denylist = createDenylist(clients.cmd, keys);
    expect((await get(a, "usr_a")).status).toBe(200);

    await denylist.deny("usr_a");
    const blocked = await get(a, "usr_a");
    expect(blocked.status).toBe(403);
    expect(blocked.body.error.code).toBe("ACCOUNT_DISABLED");
    expect((await get(a, "usr_b")).status).toBe(200);

    await denylist.undeny("usr_a");
    expect((await get(a, "usr_a")).status).toBe(200);
  });

  it("uses the cs:auth:deny set, which is the one key without a TTL", async () => {
    const denylist = createDenylist(clients.cmd, keys);
    await denylist.deny("usr_ttl");
    expect(keys.denylist().name).toBe("cs:it:auth:deny");
    expect(await clients.cmd.ttl(keys.denylist().name)).toBe(-1);
    expect(await clients.cmd.sismember(keys.denylist().name, "usr_ttl")).toBe(1);
    expect(await denylist.isDenied("usr_ttl")).toBe(true);
    await denylist.undeny("usr_ttl");
    expect(await denylist.isDenied("usr_ttl")).toBe(false);
  });
});
