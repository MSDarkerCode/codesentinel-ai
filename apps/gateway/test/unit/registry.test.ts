// API_SPECIFICATION §1 route registry: access, flags, validation and declaration checks.
// AZ-1 deny by default, AZ-3 bad path IDs look missing, AZ-4 role 403, AZ-6 flags, RV §4.2 strict query.
import { Router } from "express";
import request from "supertest";
import { z } from "zod";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { DEFAULT_FLAGS, type Flags } from "../../src/config/flags.ts";
import {
  defineRoute,
  registerRoutes,
  type AnyRoute,
  type RegistryDeps,
} from "../../src/http/routes/registry.ts";
import { respond } from "../../src/http/respond.ts";
import { createUserJwtVerifier } from "../../src/modules/auth/jwt.ts";
import { AUDIENCE, ISSUER, TestIdp } from "../helpers/idp.ts";
import { makeApp } from "../helpers/app.ts";

const idp = new TestIdp();
beforeAll(() => idp.start());
afterAll(() => idp.stop());

const NOW = new Date("2027-01-20T10:00:00.000Z");

function deps(overrides: Partial<RegistryDeps> = {}, flags: Partial<Flags> = {}): RegistryDeps {
  return {
    auth: {
      verifier: createUserJwtVerifier({ issuer: ISSUER, audience: AUDIENCE, jwksUrl: idp.url }),
      denylist: {
        isDenied: async () => false,
        deny: async () => undefined,
        undeny: async () => undefined,
        replaceAll: async () => undefined,
      },
    },
    flags: { ...DEFAULT_FLAGS, ...flags },
    clock: () => NOW,
    ...overrides,
  };
}

const ping = (over: Partial<Parameters<typeof defineRoute>[0]> = {}): AnyRoute =>
  defineRoute({
    id: "t.ping",
    method: "GET",
    path: "/ping",
    auth: "user",
    rate: "read",
    handler: async (ctx) => respond.view({ who: ctx.user?.id ?? null, at: ctx.now.toISOString() }),
    ...over,
  });

const appWith = (defs: AnyRoute[], d: RegistryDeps = deps()) =>
  makeApp({ v1Routers: [registerRoutes(Router(), defs, d)] }).app;
const bearer = async (sub = "usr_1", role = "user") => `Bearer ${await idp.mint({ sub, role })}`;

describe("AZ-1 declarations are checked when the app starts", () => {
  it("refuses a duplicate method and path", () => {
    expect(() => registerRoutes(Router(), [ping(), ping({ id: "t.again" })], deps())).toThrow(
      "Invalid route declaration: t.again",
    );
  });

  it.each([
    ["a route without an access class", { auth: undefined }],
    ["an unsupported access class", { auth: "webhook" }],
    ["an unknown rate tier", { rate: "turbo" }],
  ])("refuses %s", (_name, bad) => {
    expect(() => registerRoutes(Router(), [ping(bad as never)], deps())).toThrow(
      "Invalid route declaration",
    );
  });

  it("accepts the same path under different methods", () => {
    const defs = [ping(), ping({ id: "t.post", method: "POST" })];
    expect(() => registerRoutes(Router(), defs, deps())).not.toThrow();
  });
});

describe("access classes", () => {
  it("user: 401 without a token, 200 with one, and the handler sees Ctx", async () => {
    const app = appWith([ping()]);
    expect((await request(app).get("/api/v1/ping")).status).toBe(401);
    const res = await request(app)
      .get("/api/v1/ping")
      .set("Authorization", await bearer("usr_7"));
    expect(res.status).toBe(200);
    expect(res.body).toEqual({ who: "usr_7", at: NOW.toISOString() });
  });

  it("optionalUser: a guest passes, a signed-in caller is known, a bad token is refused", async () => {
    const app = appWith([ping({ auth: "optionalUser" })]);
    const guest = await request(app).get("/api/v1/ping");
    expect(guest.status).toBe(200);
    expect(guest.body.who).toBeNull();
    const user = await request(app)
      .get("/api/v1/ping")
      .set("Authorization", await bearer("usr_3"));
    expect(user.body.who).toBe("usr_3");
    for (const header of ["Bearer not.a.token", "Basic abc", "Bearer ", ""]) {
      const res = await request(app).get("/api/v1/ping").set("Authorization", header);
      expect(res.status, `header ${JSON.stringify(header)}`).toBe(401);
    }
  });

  it("optionalUser still refuses a disabled user instead of treating them as a guest", async () => {
    const denied = deps();
    denied.auth.denylist.isDenied = async () => true;
    const res = await request(appWith([ping({ auth: "optionalUser" })], denied))
      .get("/api/v1/ping")
      .set("Authorization", await bearer());
    expect(res.status).toBe(403);
    expect(res.body.error.code).toBe("ACCOUNT_DISABLED");
  });

  it("AZ-4 admin: 401 guest, 403 user, 200 admin", async () => {
    const app = appWith([ping({ auth: "admin", rate: "admin" })]);
    expect((await request(app).get("/api/v1/ping")).status).toBe(401);
    const user = await request(app)
      .get("/api/v1/ping")
      .set("Authorization", await bearer());
    expect(user.status).toBe(403);
    expect(user.body.error.code).toBe("FORBIDDEN");
    const admin = await request(app)
      .get("/api/v1/ping")
      .set("Authorization", await bearer("usr_a", "admin"));
    expect(admin.status).toBe(200);
  });
});

describe("AZ-6 feature flags", () => {
  it("answers 404 NOT_FOUND while the flag is off, and works when it is on", async () => {
    const route = ping({ flag: "uploads" });
    const off = appWith([route], deps({}, { uploads: false }));
    const res = await request(off)
      .get("/api/v1/ping")
      .set("Authorization", await bearer());
    expect(res.status).toBe(404);
    expect(res.body.error.code).toBe("NOT_FOUND");
    const on = appWith([route], deps({}, { uploads: true }));
    expect(
      (
        await request(on)
          .get("/api/v1/ping")
          .set("Authorization", await bearer())
      ).status,
    ).toBe(200);
  });

  it("checks access before the flag, so a guest learns nothing about a hidden route", async () => {
    const off = appWith([ping({ flag: "uploads" })], deps({}, { uploads: false }));
    expect((await request(off).get("/api/v1/ping")).status).toBe(401);
  });
});

describe("RV §4 validation", () => {
  const list = defineRoute({
    id: "t.list",
    method: "GET",
    path: "/things",
    auth: "user",
    rate: "read",
    schemas: {
      query: z.object({ limit: z.coerce.number().int().min(1).max(50).default(20) }).strict(),
    },
    handler: async (_ctx, { query }) => respond.view({ limit: query.limit }),
  });

  it("parses and defaults a query", async () => {
    const app = appWith([list]);
    const auth = await bearer();
    expect((await request(app).get("/api/v1/things").set("Authorization", auth)).body).toEqual({
      limit: 20,
    });
    expect(
      (await request(app).get("/api/v1/things?limit=5").set("Authorization", auth)).body,
    ).toEqual({ limit: 5 });
  });

  it("answers 400 VALIDATION_ERROR with field paths and never echoes the value", async () => {
    const res = await request(appWith([list]))
      .get("/api/v1/things?limit=999-secret-marker")
      .set("Authorization", await bearer());
    expect(res.status).toBe(400);
    expect(res.body.error.code).toBe("VALIDATION_ERROR");
    expect(res.body.error.details.fields[0].path).toBe("query.limit");
    expect(JSON.stringify(res.body)).not.toContain("secret-marker");
  });

  it("rejects an unknown query parameter, also on a route that declares none", async () => {
    const auth = await bearer();
    const strict = await request(appWith([list]))
      .get("/api/v1/things?limt=5")
      .set("Authorization", auth);
    expect(strict.status).toBe(400);
    const none = await request(appWith([ping()]))
      .get("/api/v1/ping?debug=1")
      .set("Authorization", auth);
    expect(none.status).toBe(400);
    expect(none.body.error.details.fields[0]).toMatchObject({ path: "query" });
  });

  it("AZ-3 answers a malformed path ID exactly like a missing resource", async () => {
    const byId = defineRoute({
      id: "t.byId",
      method: "GET",
      path: "/things/:thingId",
      auth: "user",
      rate: "read",
      schemas: { params: z.object({ thingId: z.string().regex(/^thg_[A-Za-z0-9]{6}$/) }).strict() },
      handler: async (_ctx, { params }) => respond.view({ id: params.thingId }),
    });
    const app = appWith([byId]);
    const auth = await bearer();
    const bad = await request(app).get("/api/v1/things/not-an-id").set("Authorization", auth);
    expect(bad.status).toBe(404);
    expect(bad.body.error.code).toBe("NOT_FOUND");
    expect(
      (await request(app).get("/api/v1/things/thg_abc123").set("Authorization", auth)).status,
    ).toBe(200);
  });

  it("validates a body and hands the parsed value to the handler", async () => {
    const create = defineRoute({
      id: "t.create",
      method: "POST",
      path: "/things",
      auth: "user",
      rate: "write",
      schemas: { body: z.object({ name: z.string().trim().min(1).max(10) }).strict() },
      handler: async (_ctx, { body }) => respond.view({ name: body.name }, 201),
    });
    const app = appWith([create]);
    const auth = await bearer();
    const ok = await request(app)
      .post("/api/v1/things")
      .set("Authorization", auth)
      .send({ name: "  abc " });
    expect(ok.status).toBe(201);
    expect(ok.body).toEqual({ name: "abc" });
    const extra = await request(app)
      .post("/api/v1/things")
      .set("Authorization", auth)
      .send({ name: "a", role: "admin" });
    expect(extra.status).toBe(400);
    expect(extra.body.error.details.fields[0].path).toBe("body");
  });
});

describe("rate-limit hook", () => {
  it("calls the hook with each route's tier, after access checks and before validation", async () => {
    const seen: string[] = [];
    const rateLimit = vi.fn((tier: string) => (_req: unknown, _res: unknown, next: () => void) => {
      seen.push(tier);
      next();
    });
    const app = appWith(
      [ping({ rate: "export" })],
      deps({ rateLimit: rateLimit as unknown as RegistryDeps["rateLimit"] }),
    );
    await request(app).get("/api/v1/ping"); // guest: refused before the limiter
    expect(seen).toEqual([]);
    await request(app)
      .get("/api/v1/ping")
      .set("Authorization", await bearer());
    expect(seen).toEqual(["export"]);
    expect(rateLimit).toHaveBeenCalledTimes(1);
  });
});

describe("handler failures", () => {
  it("turns an AppError and a crash into the standard envelope", async () => {
    const boom = ping({
      handler: async () => {
        throw new Error("secret-internal-detail");
      },
    });
    const res = await request(appWith([boom]))
      .get("/api/v1/ping")
      .set("Authorization", await bearer());
    expect(res.status).toBe(500);
    expect(res.body.error.code).toBe("INTERNAL");
    expect(JSON.stringify(res.body)).not.toContain("secret-internal-detail");
  });
});
