// T-AUTH-002 on the Web side: the JWT plugin (AUTHENTICATION §4.1, §5.3, ADR-0006) against real
// MongoDB and Redis, and a cross-check that the Gateway's own verifier and config loader accept
// what Better Auth really mints (AUTH-11, AUTH-13).
import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { MongoDBContainer, type StartedMongoDBContainer } from "@testcontainers/mongodb";
import { decodeJwt, decodeProtectedHeader, type JWK } from "jose";
import type { StartedTestContainer } from "testcontainers";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { GATEWAY_JWT_EXPIRES_IN } from "../../lib/auth";
import { mintGatewayToken } from "../../lib/auth-gateway-token";
// The Gateway's code, imported as it is (tests only): both files depend on `jose` and `zod` alone.
// @ts-expect-error TS5097 the Gateway imports with .ts extensions; the Web's tsconfig does not allow them
import { loadConfig as loadGatewayConfig } from "../../../gateway/src/config/env.ts";
// @ts-expect-error TS5097 see above
import { createUserJwtVerifier } from "../../../gateway/src/modules/auth/jwt.ts";
import type { StubIdentity } from "../support/oidc-stub";
import { Jar, MONGO_IMAGE, signIn, startHarness, startRedis, type Harness } from "./helpers";

type GatewayVerifier = {
  verify: (
    t: string,
  ) => Promise<{ ok: true; user: { id: string; role: string } } | { ok: false; reason: string }>;
};
type GatewayLoad = (
  env: Record<string, string>,
  at: Date,
) => { auth: { issuer: string; audience: string; jwksUrl: string } };
const loadConfig = loadGatewayConfig as unknown as GatewayLoad;
const makeVerifier = createUserJwtVerifier as unknown as (c: {
  issuer: string;
  audience: string;
  jwksUrl: string;
}) => GatewayVerifier;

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

async function harness(options: Parameters<typeof startHarness>[2] = {}): Promise<Harness> {
  const h = await startHarness(mongoC, redisC, options);
  harnesses.push(h);
  return h;
}

/** Serves the Web's real /api/auth/jwks over HTTP, as the Gateway fetches it. */
async function serveJwks(h: Harness): Promise<string> {
  const server = createServer((req, res) => {
    void h.auth.handler(new Request(`${h.config.origin}${req.url ?? "/"}`)).then(async (r) => {
      res.writeHead(r.status, { "content-type": "application/json" });
      res.end(await r.text());
    });
  });
  servers.push(server);
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  return `http://127.0.0.1:${(server.address() as AddressInfo).port}/api/auth/jwks`;
}

const asHeaders = (jar: Jar) => new Headers({ cookie: jar.header() });
const get = (h: Harness, path: string, jar?: Jar) =>
  h.auth.handler(
    new Request(`${h.config.origin}${path}`, { headers: jar ? { cookie: jar.header() } : {} }),
  );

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

describe("T-AUTH-002 the Gateway JWT", () => {
  it("is minted server-side for a signed-in session with the documented claims and header", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    const token = await mintGatewayToken(asHeaders(jar), h.auth);
    expect(token).toEqual(expect.any(String));

    const header = decodeProtectedHeader(token ?? "");
    expect(header.alg).toBe("EdDSA");
    expect(header.kid).toEqual(expect.any(String));

    const claims = decodeJwt(token ?? "");
    const user = await h.mongo
      .db(h.dbName)
      .collection("user")
      .findOne({ email: "ada@example.com" });
    expect(claims.iss).toBe(h.config.origin);
    expect(claims.aud).toBe("codesentinel-gateway");
    expect(claims.sub).toBe(String(user?._id));
    expect(claims.role).toBe("user");
    expect(claims.jti).toMatch(/^[0-9a-f-]{36}$/);
    expect(GATEWAY_JWT_EXPIRES_IN).toBe("5m");
    expect((claims.exp ?? 0) - (claims.iat ?? 0)).toBe(300);
    expect(Object.keys(claims).sort()).toEqual(["aud", "exp", "iat", "iss", "jti", "role", "sub"]);
  });

  it("mints a different jti every time", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    const a = decodeJwt((await mintGatewayToken(asHeaders(jar), h.auth)) ?? "");
    const b = decodeJwt((await mintGatewayToken(asHeaders(jar), h.auth)) ?? "");
    expect(a.jti).not.toBe(b.jti);
  });

  it("refuses to mint without a session", async () => {
    const h = await harness();
    expect(await mintGatewayToken(new Headers(), h.auth)).toBeNull();
    expect(
      await mintGatewayToken(new Headers({ cookie: "cs.session_token=forged.value" }), h.auth),
    ).toBeNull();
  });

  it("is not available over HTTP: /api/auth/token is 404 even with a session, and no response carries the JWT", async () => {
    const h = await harness();
    const { jar, callback } = await signIn(h, ada);
    expect((await get(h, "/api/auth/token", jar)).status).toBe(404);
    for (const res of [callback, await get(h, "/api/auth/get-session", jar)]) {
      expect(res.headers.get("set-auth-jwt")).toBeNull();
      expect(res.headers.get("set-auth-token")).toBeNull();
    }
    const session = await get(h, "/api/auth/get-session", jar);
    expect(await session.text()).not.toMatch(/eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\./);
  });
});

describe("T-AUTH-002 the key set", () => {
  it("publishes only public Ed25519 keys at /api/auth/jwks, and keeps the private key encrypted in MongoDB", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    const token = (await mintGatewayToken(asHeaders(jar), h.auth)) ?? "";

    const res = await get(h, "/api/auth/jwks");
    expect(res.status).toBe(200);
    const { keys } = (await res.json()) as { keys: JWK[] };
    expect(keys.length).toBeGreaterThanOrEqual(1);
    for (const key of keys) {
      expect(key).toMatchObject({ kty: "OKP", crv: "Ed25519" });
      expect(key).not.toHaveProperty("d");
    }
    expect(keys.map((k) => k.kid)).toContain(decodeProtectedHeader(token).kid);

    const stored = await h.mongo.db(h.dbName).collection("jwks").find().toArray();
    expect(stored.length).toBeGreaterThanOrEqual(1);
    for (const doc of stored) {
      const priv = String(doc.privateKey);
      expect(priv).not.toMatch(/"d"\s*:/);
      expect(() => JSON.parse(priv) as unknown).not.toThrow(); // an encrypted envelope, not a JWK
      expect(JSON.parse(priv)).not.toHaveProperty("kty");
    }
  });
});

describe("T-AUTH-002 Web ↔ Gateway agree (AUTH-11, AUTH-13)", () => {
  it.each([
    ["a plain origin", "http://localhost:3000"],
    ["a trailing slash", "http://localhost:3000/"],
    ["a path and query", "http://localhost:3000/some/path?x=1"],
  ])(
    "the Gateway's verifier accepts a real token when PUBLIC_WEB_URL has %s",
    async (_name, publicWebUrl) => {
      const h = await harness({ publicWebUrl });
      const { jar } = await signIn(h, ada);
      const token = (await mintGatewayToken(asHeaders(jar), h.auth)) ?? "";
      const jwksUrl = await serveJwks(h);

      // The Gateway derives issuer and audience from the same PUBLIC_WEB_URL with its own loader.
      const gateway = loadConfig(
        {
          PUBLIC_WEB_URL: publicWebUrl,
          MONGODB_URI: "mongodb://localhost:27017",
          REDIS_URL: "redis://localhost:6379",
          JWKS_URL: jwksUrl,
        },
        new Date(),
      ).auth;
      expect(gateway.issuer).toBe(decodeJwt(token).iss);
      expect(gateway.audience).toBe(decodeJwt(token).aud);

      const user = await h.mongo
        .db(h.dbName)
        .collection("user")
        .findOne({ email: "ada@example.com" });
      const result = await makeVerifier(gateway).verify(token);
      expect(result).toEqual({ ok: true, user: { id: String(user?._id), role: "user" } });
    },
  );

  it("the Gateway rejects a real token for another audience and a token with a tampered payload", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    const token = (await mintGatewayToken(asHeaders(jar), h.auth)) ?? "";
    const jwksUrl = await serveJwks(h);
    const base = { issuer: h.config.origin, audience: "codesentinel-gateway", jwksUrl };

    expect(await makeVerifier({ ...base, audience: "codesentinel-ml" }).verify(token)).toEqual({
      ok: false,
      reason: "invalid",
    });
    const [header, , signature] = token.split(".") as [string, string, string];
    const forged = Buffer.from(JSON.stringify({ ...decodeJwt(token), role: "admin" })).toString(
      "base64url",
    );
    expect(await makeVerifier(base).verify(`${header}.${forged}.${signature}`)).toEqual({
      ok: false,
      reason: "invalid",
    });
  });
});
