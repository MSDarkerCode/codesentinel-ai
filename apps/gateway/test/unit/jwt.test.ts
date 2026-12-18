// AUTH-11 – AUTH-18 for the user-JWT verifier (AUTH_TESTING §2, AUTHENTICATION_FLOW §3.2).
import { createSecretKey } from "node:crypto";
import { SignJWT } from "jose";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { createUserJwtVerifier, type VerifyResult } from "../../src/modules/auth/jwt.ts";
import { AUDIENCE, ISSUER, TestIdp, b64url, newKey } from "../helpers/idp.ts";

const idp = new TestIdp();
beforeAll(() => idp.start());
afterAll(() => idp.stop());
afterEach(() => {
  vi.useRealTimers();
});
beforeEach(() => {
  idp.down = false;
  idp.keys.splice(1);
});

const now = () => Math.floor(Date.now() / 1000);
/** Moves only `Date` (which jose reads for cooldowns and expiry); network I/O keeps running. */
const clock = () => vi.useFakeTimers({ toFake: ["Date"], now: new Date() });
const verifierFor = (options: Parameters<typeof createUserJwtVerifier>[1] = {}) =>
  createUserJwtVerifier({ issuer: ISSUER, audience: AUDIENCE, jwksUrl: idp.url }, options);
const reason = (r: VerifyResult) => (r.ok ? "ok" : r.reason);

describe("AUTH-11 a valid token", () => {
  it("yields the user from sub and role", async () => {
    const r = await verifierFor().verify(await idp.mint({ sub: "usr_42" }));
    expect(r).toEqual({ ok: true, user: { id: "usr_42", role: "user" } });
  });

  it("maps only the exact role claim admin to admin", async () => {
    const v = verifierFor();
    const admin = await v.verify(await idp.mint({ role: "admin" }));
    expect(admin).toMatchObject({ ok: true, user: { role: "admin" } });
    for (const role of ["Admin", "root", "superuser", ""]) {
      expect(await v.verify(await idp.mint({ role }))).toMatchObject({ user: { role: "user" } });
    }
    expect(await v.verify(await idp.mint({ claims: {} }))).toMatchObject({
      user: { role: "user" },
    });
  });
});

describe("AUTH-13 issuer, audience and required claims", () => {
  it.each([
    ["a different issuer", { iss: "https://evil.example" }],
    ["the issuer with a trailing slash", { iss: `${ISSUER}/` }],
    ["a missing issuer", { iss: undefined }],
    ["a different audience", { aud: "codesentinel-ml" }],
    ["a missing audience", { aud: undefined }],
    ["a missing subject", { sub: undefined }],
    ["an empty subject", { sub: "" }],
    ["a missing jti", { jti: undefined }],
    ["a missing iat", { iat: undefined }],
    ["a missing exp", { exp: undefined }],
  ])("rejects %s", async (_name, options) => {
    expect(reason(await verifierFor().verify(await idp.mint(options)))).toBe("invalid");
  });

  it("checks the audience inside an audience list too", async () => {
    const token = await new SignJWT({})
      .setProtectedHeader({ alg: "EdDSA", kid: idp.key.kid })
      .setIssuer(ISSUER)
      .setAudience(["codesentinel-ml", AUDIENCE])
      .setSubject("usr_1")
      .setJti("j1")
      .setIssuedAt()
      .setExpirationTime("5m")
      .sign(idp.key.privateKey);
    expect(reason(await verifierFor().verify(token))).toBe("ok");
  });
});

describe("AUTH-14 forged and tampered tokens", () => {
  it("rejects a flipped signature byte and a payload swapped after signing", async () => {
    const v = verifierFor();
    const good = await idp.mint({ role: "user" });
    const [h, p, s] = good.split(".") as [string, string, string];
    const flipped = `${h}.${p}.${s.slice(0, -2)}${s.endsWith("AA") ? "BB" : "AA"}`;
    expect(reason(await v.verify(flipped))).toBe("invalid");
    const claims = JSON.parse(Buffer.from(p, "base64url").toString()) as Record<string, unknown>;
    const swapped = `${h}.${b64url({ ...claims, role: "admin", sub: "usr_admin" })}.${s}`;
    expect(reason(await v.verify(swapped))).toBe("invalid");
  });

  it("rejects alg none, with or without a signature part", async () => {
    const v = verifierFor();
    const claims = {
      iss: ISSUER,
      aud: AUDIENCE,
      sub: "usr_1",
      jti: "j",
      iat: now(),
      exp: now() + 300,
      role: "admin",
    };
    const header = b64url({ alg: "none", typ: "JWT" });
    expect(reason(await v.verify(`${header}.${b64url(claims)}.`))).toBe("invalid");
    expect(reason(await v.verify(`${header}.${b64url(claims)}.AAAA`))).toBe("invalid");
  });

  it("rejects an HS256 token signed with the public key as the secret", async () => {
    const x = Buffer.from(String(idp.key.publicJwk.x), "base64url");
    const token = await new SignJWT({ role: "admin" })
      .setProtectedHeader({ alg: "HS256", kid: idp.key.kid })
      .setIssuer(ISSUER)
      .setAudience(AUDIENCE)
      .setSubject("usr_1")
      .setJti("j")
      .setIssuedAt()
      .setExpirationTime("5m")
      .sign(createSecretKey(x));
    expect(reason(await verifierFor().verify(token))).toBe("invalid");
  });

  it("rejects a token signed with another algorithm (RS256) even by a trusted key id", async () => {
    const rsa = await newKey(idp.key.kid, "RS256");
    expect(reason(await verifierFor().verify(await idp.mint({ key: rsa, alg: "RS256" })))).toBe(
      "invalid",
    );
  });

  it("AUTH-14 pins EdDSA: a validly signed RS256 token from a published key is still refused", async () => {
    const rsa = await newKey("rsa-published", "RS256");
    idp.keys.push(rsa);
    const v = verifierFor();
    expect(reason(await v.verify(await idp.mint({ key: rsa, alg: "RS256" })))).toBe("invalid");
    expect(reason(await v.verify(await idp.mint()))).toBe("ok");
  });

  it("AUTH-16 rejects an admin claim signed by an attacker key", async () => {
    const attacker = await newKey(idp.key.kid);
    expect(
      reason(await verifierFor().verify(await idp.mint({ key: attacker, role: "admin" }))),
    ).toBe("invalid");
  });

  it("rejects garbage", async () => {
    const v = verifierFor();
    for (const t of ["", "abc", "a.b", "a.b.c", "e30.e30.e30", "....", "🙂.🙂.🙂"]) {
      expect(reason(await v.verify(t))).toBe("invalid");
    }
  });
});

describe("AUTH-15 expiry and lifetime", () => {
  it("rejects a token expired beyond the 30 s tolerance as expired, and accepts one inside it", async () => {
    const v = verifierFor();
    expect(reason(await v.verify(await idp.mint({ iat: now() - 400, exp: now() - 60 })))).toBe(
      "expired",
    );
    expect(reason(await v.verify(await idp.mint({ iat: now() - 290, exp: now() - 10 })))).toBe(
      "ok",
    );
  });

  it("rejects a token minted with a lifetime beyond 5 minutes while it is still young", async () => {
    const v = verifierFor();
    expect(reason(await v.verify(await idp.mint({ exp: now() + 3600 })))).toBe("invalid");
    expect(reason(await v.verify(await idp.mint({ exp: now() + 301 + 30 })))).toBe("invalid");
    expect(reason(await v.verify(await idp.mint({ exp: now() + 300 })))).toBe("ok");
  });

  it("rejects a token older than 5 minutes (plus tolerance) whatever its exp says", async () => {
    const v = verifierFor();
    expect(reason(await v.verify(await idp.mint({ iat: now() - 400, exp: now() + 3600 })))).toBe(
      "invalid",
    );
    expect(reason(await v.verify(await idp.mint({ iat: now() - 320, exp: now() + 60 })))).toBe(
      "invalid",
    );
  });

  it("rejects an iat in the future and a non-positive lifetime", async () => {
    const v = verifierFor();
    expect(reason(await v.verify(await idp.mint({ iat: now() + 600, exp: now() + 900 })))).toBe(
      "invalid",
    );
    expect(reason(await v.verify(await idp.mint({ iat: now(), exp: now() })))).not.toBe("ok");
  });
});

describe("the key set (JWKS)", () => {
  it("AUTH-14 refetches once for an unknown kid, and not again within the cooldown", async () => {
    clock();
    const v = verifierFor({ jwksCooldownMs: 300 });
    await v.warm();
    const base = idp.jwksRequests;
    const stranger = await newKey("unknown-kid");

    expect(reason(await v.verify(await idp.mint({ key: stranger })))).toBe("invalid");
    expect(idp.jwksRequests).toBe(base); // cooldown still running after warm-up: no fetch
    vi.setSystemTime(Date.now() + 350);
    expect(reason(await v.verify(await idp.mint({ key: stranger })))).toBe("invalid");
    expect(idp.jwksRequests).toBe(base + 1); // one refetch after the cooldown
    expect(reason(await v.verify(await idp.mint({ key: stranger })))).toBe("invalid");
    expect(idp.jwksRequests).toBe(base + 1); // and none within the next cooldown
  });

  it("picks up a rotated key after the cooldown", async () => {
    clock();
    const v = verifierFor({ jwksCooldownMs: 100 });
    await v.warm();
    const rotated = await newKey("key-2");
    idp.keys.push(rotated);
    vi.setSystemTime(Date.now() + 150);
    expect(reason(await v.verify(await idp.mint({ key: rotated })))).toBe("ok");
  });

  it("AUTH-18 fails closed and reports when the JWKS is unreachable and nothing is cached", async () => {
    const onJwksFailure = vi.fn();
    const down = createUserJwtVerifier(
      { issuer: ISSUER, audience: AUDIENCE, jwksUrl: idp.url },
      { onJwksFailure },
    );
    idp.down = true;
    expect(reason(await down.verify(await idp.mint()))).toBe("jwks_unavailable");
    expect(onJwksFailure).toHaveBeenCalled();
    expect(await down.warm()).toBe(false);
  });

  it("fails closed on a refused connection", async () => {
    const onJwksFailure = vi.fn();
    const dead = createUserJwtVerifier(
      { issuer: ISSUER, audience: AUDIENCE, jwksUrl: "http://127.0.0.1:1/api/auth/jwks" },
      { onJwksFailure },
    );
    expect(reason(await dead.verify(await idp.mint()))).toBe("jwks_unavailable");
    expect(onJwksFailure).toHaveBeenCalled();
  });

  it("keeps verifying with cached keys while the JWKS is down", async () => {
    const v = verifierFor();
    expect(await v.warm()).toBe(true);
    idp.down = true;
    expect(reason(await v.verify(await idp.mint()))).toBe("ok");
  });
});
