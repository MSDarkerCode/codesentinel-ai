// T-WEB-004 against real Better Auth, MongoDB and Redis, with a fake Gateway on a real socket:
// the BFF proxy (FRONTEND_API_INTEGRATION §3, SEC-16, AUTH-32) and "the JWT never reaches the browser".
import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";
import { MongoDBContainer, type StartedMongoDBContainer } from "@testcontainers/mongodb";
import { createLocalJWKSet, decodeJwt, jwtVerify, type JSONWebKeySet } from "jose";
import type { StartedTestContainer } from "testcontainers";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { mintGatewayToken } from "../../lib/auth-gateway-token";
import { createBffHandler } from "../../lib/bff/proxy";
import { sessionReader } from "../../lib/bff/server";
import type { StubIdentity } from "../support/oidc-stub";
import { Jar, MONGO_IMAGE, signIn, startHarness, startRedis, type Harness } from "./helpers";

type Seen = { method: string; url: string; headers: IncomingMessage["headers"]; body: string };
type Reply = (
  req: Seen,
  call: number,
) => { status: number; headers?: Record<string, string>; body: unknown };

let mongoC: StartedMongoDBContainer;
let redisC: StartedTestContainer;
const harnesses: Harness[] = [];
const servers: Server[] = [];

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
  name: "Bob",
};

beforeAll(async () => {
  [mongoC, redisC] = await Promise.all([new MongoDBContainer(MONGO_IMAGE).start(), startRedis()]);
});
afterAll(async () => {
  for (const s of servers) {
    s.closeAllConnections();
    s.close();
  }
  for (const h of harnesses) await h.close();
  await Promise.all([mongoC?.stop(), redisC?.stop()]);
});

async function fakeGateway(reply: Reply = () => ({ status: 200, body: { ok: true } })) {
  const seen: Seen[] = [];
  const server = createServer((req: IncomingMessage, res: ServerResponse) => {
    const chunks: Buffer[] = [];
    req.on("data", (c: Buffer) => chunks.push(c));
    req.on("end", () => {
      seen.push({
        method: req.method ?? "",
        url: req.url ?? "",
        headers: req.headers,
        body: Buffer.concat(chunks).toString("utf8"),
      });
      const r = reply(seen[seen.length - 1] as Seen, seen.length);
      res.writeHead(r.status, { "content-type": "application/json", ...r.headers });
      res.end(JSON.stringify(r.body));
    });
  });
  servers.push(server);
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  return { seen, origin: `http://127.0.0.1:${(server.address() as AddressInfo).port}` };
}

async function setup(reply?: Reply) {
  const h = await startHarness(mongoC, redisC);
  harnesses.push(h);
  const gateway = await fakeGateway(reply);
  const logs: unknown[] = [];
  const handle = createBffHandler({
    config: { gatewayOrigin: gateway.origin, webOrigin: h.config.origin },
    getSession: sessionReader(h.auth),
    mintToken: (headers) => mintGatewayToken(headers, h.auth),
    fetch,
    log: (entry) => logs.push(entry),
    now: Date.now,
    newRequestId: () => `req_it_${logs.length}`,
  });
  const call = (path: string, jar: Jar | null, init: RequestInit = {}) => {
    const headers = new Headers(init.headers);
    if (jar) headers.set("cookie", jar.header());
    if (init.method && init.method !== "GET") headers.set("origin", h.config.origin);
    return handle(new Request(`${h.config.origin}/api/bff${path}`, { ...init, headers }));
  };
  const jwks = async () =>
    (await (
      await h.auth.handler(new Request(`${h.config.origin}/api/auth/jwks`))
    ).json()) as JSONWebKeySet;
  return { h, gateway, call, logs, jwks };
}

const promote = (h: Harness, who: StubIdentity) =>
  h.mongo
    .db(h.dbName)
    .collection("user")
    .updateOne({ email: who.email }, { $set: { role: "admin" } });

const post = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify(body),
});
const bearer = (s: Seen) => String(s.headers.authorization ?? "").replace(/^Bearer /, "");

describe("T-WEB-004 acceptance: JWT never reaches the browser", () => {
  it("forwards a real, verifiable 5-minute JWT upstream and shows the browser none of it", async () => {
    const { h, gateway, call, jwks } = await setup();
    const { jar } = await signIn(h, ada);
    const cookiesBefore = jar.header();

    const response = await call("/me", jar);
    expect(response.status).toBe(200);

    expect(gateway.seen).toHaveLength(1);
    const token = bearer(gateway.seen[0] as Seen);
    expect(token).not.toBe("");
    const { payload } = await jwtVerify(token, createLocalJWKSet(await jwks()), {
      issuer: h.config.origin,
      audience: "codesentinel-gateway",
      algorithms: ["EdDSA"],
    });
    expect(payload).toMatchObject({ role: "user" });
    expect((payload.exp ?? 0) - (payload.iat ?? 0)).toBe(300);
    expect(gateway.seen[0]?.url).toBe("/api/v1/me");
    expect(gateway.seen[0]?.headers.cookie).toBeUndefined();

    // Every byte the browser receives: headers, cookies it would store, and the body.
    const visible = JSON.stringify([...response.headers]) + (await response.text());
    expect(visible).not.toContain(token);
    expect(visible).not.toMatch(/eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\./);
    expect(response.headers.getSetCookie()).toEqual([]);
    expect(response.headers.get("set-auth-jwt")).toBeNull();
    jar.absorb(response);
    expect(jar.header()).toBe(cookiesBefore);
  });

  it("does not leak the JWT even when the Gateway reflects it back", async () => {
    const { h, call } = await setup((req) => ({
      status: 200,
      headers: {
        authorization: `Bearer ${bearer(req)}`,
        "set-cookie": `leak=${bearer(req)}`,
        "set-auth-jwt": bearer(req),
      },
      body: { reflected: "none" },
    }));
    const { jar } = await signIn(h, ada);
    const response = await call("/me", jar);
    expect(response.headers.get("authorization")).toBeNull();
    expect(response.headers.getSetCookie()).toEqual([]);
    expect(response.headers.get("set-auth-jwt")).toBeNull();
  });

  it("mints a fresh token for every call", async () => {
    const { h, gateway, call } = await setup();
    const { jar } = await signIn(h, ada);
    await call("/me", jar);
    await call("/me", jar);
    const [a, b] = gateway.seen.map((s) => decodeJwt(bearer(s)).jti);
    expect(a).toBeDefined();
    expect(a).not.toBe(b);
  });
});

describe("AUTH-32 / AUTHORIZATION_RULES §3 with real sessions", () => {
  it("serves a guest /config without Authorization, and refuses /me with 401 before the Gateway", async () => {
    const { gateway, call } = await setup();
    expect((await call("/config", null)).status).toBe(200);
    expect(gateway.seen[0]?.headers.authorization).toBeUndefined();
    const me = await call("/me", null);
    expect(me.status).toBe(401);
    expect(await me.json()).toMatchObject({ error: { code: "UNAUTHENTICATED" } });
    expect(gateway.seen).toHaveLength(1);
  });

  it("treats a forged session cookie as a guest", async () => {
    const { h, gateway, call } = await setup();
    const forged = new Jar();
    forged.absorb(
      new Response(null, { headers: { "set-cookie": "cs.session_token=forged.value; Path=/" } }),
    );
    expect((await call("/me", forged)).status).toBe(401);
    expect(h.config.origin).toBeTruthy();
    expect(gateway.seen).toHaveLength(0);
  });

  it("refuses /admin/** for a signed-in non-admin with 403, and lets a real admin through", async () => {
    const { h, gateway, call } = await setup();
    const { jar } = await signIn(h, ada);
    const denied = await call("/admin/users", jar);
    expect(denied.status).toBe(403);
    expect(await denied.json()).toMatchObject({ error: { code: "FORBIDDEN" } });
    expect(gateway.seen).toHaveLength(0);

    // A role change reaches the BFF with the next sign-in; the Gateway reads the role from each JWT.
    await promote(h, ada);
    const { jar: adminJar } = await signIn(h, ada);
    expect((await call("/admin/users", adminJar)).status).toBe(200);
    expect(decodeJwt(bearer(gateway.seen[0] as Seen)).role).toBe("admin");
  });

  it("never reaches the Gateway for paths off the allow-list, even for an admin", async () => {
    const { h, gateway, call } = await setup();
    await signIn(h, bob);
    await promote(h, bob);
    const { jar } = await signIn(h, bob);
    expect((await call("/me", jar)).status).toBe(200);
    gateway.seen.length = 0;
    for (const path of [
      "/jobs/abc/events",
      "/uploads",
      "/webhooks/github",
      "/healthz",
      "/metrics",
      "/me%2f..%2fadmin%2fx",
      "/scans/abc%00",
      "//evil.example",
    ])
      expect((await call(path, jar)).status).toBe(403);
    expect(gateway.seen).toHaveLength(0);
  });
});

describe("SEC-16 / T23 cross-site requests", () => {
  it("blocks a cross-site POST before the session is even read, and forwards a same-origin one", async () => {
    const { h, gateway, call } = await setup();
    const { jar } = await signIn(h, ada);

    const headers = new Headers({
      "content-type": "application/json",
      cookie: jar.header(),
      origin: "https://evil.example",
    });
    const cross = await createBffHandler({
      config: { gatewayOrigin: gateway.origin, webOrigin: h.config.origin },
      getSession: sessionReader(h.auth),
      mintToken: (hs) => mintGatewayToken(hs, h.auth),
      fetch,
      log: () => undefined,
      now: Date.now,
      newRequestId: () => "req_x",
    })(
      new Request(`${h.config.origin}/api/bff/preferences`, {
        method: "PATCH",
        headers,
        body: "{}",
      }),
    );
    expect(cross.status).toBe(403);
    expect(gateway.seen).toHaveLength(0);

    const same = await call("/preferences", jar, { ...post({ theme: "dark" }), method: "PATCH" });
    expect(same.status).toBe(200);
    expect(gateway.seen[0]).toMatchObject({ method: "PATCH", body: '{"theme":"dark"}' });
  });
});

describe("TOKEN_EXPIRED with real minting", () => {
  it("retries once with a newly minted token and the identical body", async () => {
    const { h, gateway, call } = await setup((_req, n) =>
      n === 1
        ? {
            status: 401,
            body: {
              error: {
                code: "TOKEN_EXPIRED",
                message: "Please sign in again.",
                retryable: false,
                requestId: "req_up",
              },
            },
          }
        : { status: 201, body: { id: "scan_1" } },
    );
    const { jar } = await signIn(h, ada);
    const response = await call("/analyze", jar, post({ code: "print(1)" }));
    expect(response.status).toBe(201);
    expect(gateway.seen).toHaveLength(2);
    const [first, second] = gateway.seen as [Seen, Seen];
    expect(decodeJwt(bearer(first)).jti).not.toBe(decodeJwt(bearer(second)).jti);
    expect(second.body).toBe(first.body);
  });
});

describe("logging", () => {
  it("records method, route pattern and status only", async () => {
    const { h, call, logs } = await setup();
    const { jar } = await signIn(h, ada);
    await call("/scans/secret_scan_id?cursor=SECRET_CURSOR", jar);
    expect(logs).toEqual([
      {
        method: "GET",
        route: "/scans/:id",
        status: 200,
        durationMs: expect.any(Number),
        requestId: "req_it_0",
      },
    ]);
    expect(JSON.stringify(logs)).not.toMatch(/secret|SECRET|ada@/);
  });
});
