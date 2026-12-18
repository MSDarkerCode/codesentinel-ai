// FR-AUTH-05 / AZ-4: a non-admin calling an admin route gets 403 FORBIDDEN. The role comes only from
// the signed claim (AUTH-16 covers a forged one); AUTH-31 is the matrix row for admin routes.
import { Router } from "express";
import request from "supertest";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { requireUser } from "../../src/http/middleware/auth.ts";
import { requireAdmin } from "../../src/http/middleware/authorize.ts";
import { createUserJwtVerifier } from "../../src/modules/auth/jwt.ts";
import { AUDIENCE, ISSUER, TestIdp } from "../helpers/idp.ts";
import { makeApp } from "../helpers/app.ts";

const idp = new TestIdp();
beforeAll(() => idp.start());
afterAll(() => idp.stop());

function setup() {
  const isDenied = vi.fn(async () => false);
  const denylist = {
    isDenied,
    deny: async () => undefined,
    undeny: async () => undefined,
    replaceAll: async () => undefined,
  };
  const verifier = createUserJwtVerifier({ issuer: ISSUER, audience: AUDIENCE, jwksUrl: idp.url });
  const router = Router();
  router.get("/admin/ping", requireUser({ verifier, denylist }), requireAdmin, (req, res) => {
    res.json({ ok: true, as: req.user });
  });
  // A route that forgot requireUser must fail closed, not treat the caller as an admin.
  router.get("/admin/forgot-auth", requireAdmin, (_req, res) => res.json({ ok: true }));
  router.get("/user/ping", requireUser({ verifier, denylist }), (_req, res) => {
    res.json({ ok: true });
  });
  return makeApp({ v1Routers: [router] }).app;
}

const bearer = async (opts: Parameters<TestIdp["mint"]>[0]) => `Bearer ${await idp.mint(opts)}`;

describe("AUTH-31 / FR-AUTH-05 requireAdmin", () => {
  it("lets an admin through", async () => {
    const res = await request(setup())
      .get("/api/v1/admin/ping")
      .set("Authorization", await bearer({ sub: "usr_admin", role: "admin" }));
    expect(res.status).toBe(200);
    expect(res.body).toEqual({ ok: true, as: { id: "usr_admin", role: "admin" } });
  });

  it("answers 403 FORBIDDEN to a user, with the standard error envelope", async () => {
    const res = await request(setup())
      .get("/api/v1/admin/ping")
      .set("Authorization", await bearer({ sub: "usr_1", role: "user" }));
    expect(res.status).toBe(403);
    expect(res.body.error.code).toBe("FORBIDDEN");
    expect(res.body.error.retryable).toBe(false);
  });

  it("answers 401 to a caller with no token, before any role check", async () => {
    const res = await request(setup()).get("/api/v1/admin/ping");
    expect(res.status).toBe(401);
    expect(res.body.error.code).toBe("UNAUTHENTICATED");
  });

  it.each(["superuser", "ADMIN", "Admin", "", "admin,user"])(
    "treats the unknown role claim %j as a plain user",
    async (role) => {
      const res = await request(setup())
        .get("/api/v1/admin/ping")
        .set("Authorization", await bearer({ sub: "usr_1", role }));
      expect(res.status).toBe(403);
    },
  );

  it("treats a missing or non-string role claim as a plain user", async () => {
    for (const claims of [{}, { role: ["admin"] }, { role: { admin: true } }, { role: true }]) {
      const res = await request(setup())
        .get("/api/v1/admin/ping")
        .set("Authorization", await bearer({ sub: "usr_1", claims }));
      expect(res.status).toBe(403);
    }
  });

  it("fails closed when the route has no requireUser", async () => {
    const res = await request(setup()).get("/api/v1/admin/forgot-auth");
    expect(res.status).toBe(401);
  });

  it("is only a gate: user routes stay open to admins and users alike", async () => {
    const app = setup();
    for (const role of ["user", "admin"]) {
      const res = await request(app)
        .get("/api/v1/user/ping")
        .set("Authorization", await bearer({ sub: "usr_1", role }));
      expect(res.status).toBe(200);
    }
  });
});
