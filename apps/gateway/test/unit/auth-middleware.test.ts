// requireUser (AUTH-11, 12, 15, 17 and the logging rules of AUTH_TESTING §2; ERROR_HANDLING §3).
import { Router } from "express";
import request from "supertest";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { bearerToken, requireUser } from "../../src/http/middleware/auth.ts";
import type { Denylist } from "../../src/modules/auth/denylist.ts";
import { createUserJwtVerifier } from "../../src/modules/auth/jwt.ts";
import { AUDIENCE, ISSUER, TestIdp } from "../helpers/idp.ts";
import { makeApp } from "../helpers/app.ts";

const idp = new TestIdp();
beforeAll(() => idp.start());
afterAll(() => idp.stop());

const now = () => Math.floor(Date.now() / 1000);

function setup(denylist: Partial<Denylist> = {}) {
  const deny: Denylist = {
    isDenied: vi.fn(async () => false),
    deny: vi.fn(async () => undefined),
    undeny: vi.fn(async () => undefined),
    replaceAll: vi.fn(async () => undefined),
    ...denylist,
  };
  const verifier = createUserJwtVerifier({ issuer: ISSUER, audience: AUDIENCE, jwksUrl: idp.url });
  const router = Router();
  router.get("/whoami", requireUser({ verifier, denylist: deny }), (req, res) => {
    res.json({ user: req.user });
  });
  return { ...makeApp({ v1Routers: [router] }), deny };
}

describe("bearerToken", () => {
  it("takes exactly one Bearer token", () => {
    expect(bearerToken("Bearer abc.def.ghi")).toBe("abc.def.ghi");
    expect(bearerToken("bearer abc.def.ghi")).toBe("abc.def.ghi");
    for (const h of [
      undefined,
      "",
      "Bearer",
      "Bearer ",
      "Basic abc",
      "Bearer a b",
      "Bearer a.b.c, Bearer d",
      "Token abc",
      `Bearer ${"a".repeat(5000)}`,
    ]) {
      expect(bearerToken(h)).toBeUndefined();
    }
  });
});

describe("AUTH-11 / AUTH-12 requireUser", () => {
  it("lets a valid token through with req.user set", async () => {
    const { app, deny } = setup();
    const token = await idp.mint({ sub: "usr_77", role: "admin" });
    const res = await request(app).get("/api/v1/whoami").set("Authorization", `Bearer ${token}`);
    expect(res.status).toBe(200);
    expect(res.body).toEqual({ user: { id: "usr_77", role: "admin" } });
    expect(deny.isDenied).toHaveBeenCalledWith("usr_77");
  });

  it.each([
    ["no header", undefined],
    ["a Basic header", "Basic dXNlcjpwYXNz"],
    ["an empty bearer", "Bearer "],
    ["two tokens", "Bearer a.b.c Bearer d.e.f"],
    ["garbage", "Bearer not-a-jwt"],
  ])("answers 401 UNAUTHENTICATED for %s", async (_n, header) => {
    const { app, deny } = setup();
    const req = request(app).get("/api/v1/whoami");
    const res = await (header === undefined ? req : req.set("Authorization", header));
    expect(res.status).toBe(401);
    expect(res.body.error.code).toBe("UNAUTHENTICATED");
    expect(deny.isDenied).not.toHaveBeenCalled();
  });
});

describe("rejections never reach the denylist and use the documented codes", () => {
  it.each([
    ["wrong audience", { aud: "codesentinel-ml" }, 401, "UNAUTHENTICATED"],
    ["wrong issuer", { iss: "https://evil.example" }, 401, "UNAUTHENTICATED"],
    ["a 1 hour token", { exp: now() + 3600 }, 401, "UNAUTHENTICATED"],
    ["an expired token", { iat: now() - 400, exp: now() - 60 }, 401, "TOKEN_EXPIRED"],
  ])("%s → %i %s", async (_n, options, status, code) => {
    const { app, deny } = setup();
    const res = await request(app)
      .get("/api/v1/whoami")
      .set("Authorization", `Bearer ${await idp.mint(options)}`);
    expect(res.status).toBe(status);
    expect(res.body.error.code).toBe(code);
    expect(res.body.error.retryable).toBe(code === "TOKEN_EXPIRED");
    expect(deny.isDenied).not.toHaveBeenCalled();
  });

  it("AUTH-18 answers 401 when the JWKS is down", async () => {
    const dead = createUserJwtVerifier({
      issuer: ISSUER,
      audience: AUDIENCE,
      jwksUrl: "http://127.0.0.1:1/jwks",
    });
    const router = Router();
    router.get(
      "/x",
      requireUser({
        verifier: dead,
        denylist: {
          isDenied: async () => false,
          deny: async () => undefined,
          undeny: async () => undefined,
          replaceAll: async () => undefined,
        },
      }),
      (_q, r) => r.json({}),
    );
    const res = await request(makeApp({ v1Routers: [router] }).app)
      .get("/api/v1/x")
      .set("Authorization", `Bearer ${await idp.mint()}`);
    expect(res.status).toBe(401);
    expect(res.body.error.code).toBe("UNAUTHENTICATED");
  });
});

describe("AUTH-17 denylist", () => {
  it("answers 403 ACCOUNT_DISABLED for a denylisted user", async () => {
    const { app } = setup({ isDenied: async (id) => id === "usr_bad" });
    const bad = await request(app)
      .get("/api/v1/whoami")
      .set("Authorization", `Bearer ${await idp.mint({ sub: "usr_bad" })}`);
    expect(bad.status).toBe(403);
    expect(bad.body.error.code).toBe("ACCOUNT_DISABLED");
    const good = await request(app)
      .get("/api/v1/whoami")
      .set("Authorization", `Bearer ${await idp.mint({ sub: "usr_ok" })}`);
    expect(good.status).toBe(200);
  });

  it("fails closed with 503 when Redis cannot be reached", async () => {
    const down = Object.assign(new Error("Connection is closed."), { name: "Error" });
    const { app } = setup({
      isDenied: async () => {
        throw down;
      },
    });
    const res = await request(app)
      .get("/api/v1/whoami")
      .set("Authorization", `Bearer ${await idp.mint()}`);
    expect(res.status).toBe(503);
    expect(res.body.error.code).toBe("DEPENDENCY_UNAVAILABLE");
  });
});

describe("logging", () => {
  it("never writes a token, a subject or a signature into the logs", async () => {
    const { app, logs } = setup();
    const token = await idp.mint({ sub: "usr_secret_subject" });
    await request(app).get("/api/v1/whoami").set("Authorization", `Bearer ${token}`);
    const bad = `${token.slice(0, -4)}AAAA`;
    await request(app).get("/api/v1/whoami").set("Authorization", `Bearer ${bad}`);
    for (const part of [token, bad, token.split(".")[2] ?? "", "usr_secret_subject"]) {
      expect(logs.text).not.toContain(part);
    }
  });
});
