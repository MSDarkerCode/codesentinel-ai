// @vitest-environment node
import { Redis } from "ioredis";
import { MongoClient } from "mongodb";
import { afterEach, describe, expect, it } from "vitest";
import {
  ADMIN_PLUGIN_PATHS,
  COOKIE_PREFIX,
  GATEWAY_JWT_EXPIRES_IN,
  JWKS_GRACE_PERIOD,
  JWKS_ROTATION_INTERVAL,
  LOGIN_PATH,
  SESSION_EXPIRES_IN,
  SESSION_UPDATE_AGE,
  createAuth,
} from "../lib/auth";
import { loadAuthConfig } from "../lib/auth-env";

/** Order matters: our ban gate must run before the admin plugin's own ban check (AUTH-06). */
const PLUGINS = ["cs-banned-user-gate", "admin", "jwt"];

const env = {
  APP_ENV: "test",
  PUBLIC_WEB_URL: "http://localhost:3000",
  BETTER_AUTH_SECRET: "x".repeat(32),
  GOOGLE_CLIENT_ID: "id",
  GOOGLE_CLIENT_SECRET: "secret",
  MONGODB_URI: "mongodb://127.0.0.1:1/?directConnection=true",
  REDIS_URL: "redis://127.0.0.1:1",
};

const opened: Redis[] = [];
const build = (overrides: Record<string, string | undefined> = {}) => {
  const redis = new Redis(env.REDIS_URL, { lazyConnect: true });
  opened.push(redis);
  return createAuth(loadAuthConfig({ ...env, ...overrides }), {
    mongo: new MongoClient(env.MONGODB_URI),
    redis,
  });
};
afterEach(() => opened.splice(0).forEach((r) => r.disconnect()));

describe("createAuth configuration", () => {
  it("sets the session lifetime from FR-AUTH-02 and stores sessions in MongoDB as well as Redis", () => {
    const o = build().options;
    expect(SESSION_EXPIRES_IN).toBe(7 * 86_400);
    expect(SESSION_UPDATE_AGE).toBe(86_400);
    expect(o.session).toMatchObject({
      expiresIn: 604_800,
      updateAge: 86_400,
      storeSessionInDatabase: true,
    });
    expect(o.secondaryStorage).toBeDefined();
  });

  it("uses the cs cookie prefix with HttpOnly and SameSite=Lax; Secure follows the origin", () => {
    const http = build().options.advanced;
    expect(http).toMatchObject({ cookiePrefix: COOKIE_PREFIX, useSecureCookies: false });
    expect(http?.defaultCookieAttributes).toEqual({
      httpOnly: true,
      sameSite: "lax",
      secure: false,
    });
    const https = build({ PUBLIC_WEB_URL: "https://app.example.com" }).options.advanced;
    expect(https).toMatchObject({ useSecureCookies: true });
    expect(https?.defaultCookieAttributes).toEqual({
      httpOnly: true,
      sameSite: "lax",
      secure: true,
    });
  });

  it("keeps the origin and CSRF checks on even when NODE_ENV is test", () => {
    expect(process.env.NODE_ENV).toBe("test");
    expect(build().options.advanced).toMatchObject({
      disableOriginCheck: false,
      disableCSRFCheck: false,
    });
  });

  it("trusts only its own origin, with errors going to the login page", () => {
    const o = build({ PUBLIC_WEB_URL: "http://localhost:3000/some/path" }).options;
    expect(o.trustedOrigins).toEqual(["http://localhost:3000"]);
    expect(o.onAPIError?.errorURL).toBe(LOGIN_PATH);
  });

  it("requests only openid, email and profile, with Google as the only social provider", () => {
    const o = build().options;
    expect(Object.keys(o.socialProviders ?? {})).toEqual(["google"]);
    expect(o.socialProviders?.google?.scope).toEqual(["openid", "email", "profile"]);
  });

  it("does not link accounts and encrypts any provider token it might still store", () => {
    const o = build().options;
    expect(o.account?.accountLinking?.enabled).toBe(false);
    expect(o.account?.encryptOAuthTokens).toBe(true);
  });

  it("T-AUTH-002 issues 5-minute EdDSA Gateway JWTs for the Web origin, with key rotation", () => {
    const plugins = build({ PUBLIC_WEB_URL: "http://localhost:3000/x/" }).options.plugins ?? [];
    const jwt = plugins.find((p) => p.id === "jwt");
    expect(jwt).toBeDefined();
    const options = (jwt as unknown as { options: Record<string, unknown> }).options;
    expect(options.jwt).toMatchObject({
      issuer: "http://localhost:3000",
      audience: "codesentinel-gateway",
      expirationTime: GATEWAY_JWT_EXPIRES_IN,
    });
    expect(GATEWAY_JWT_EXPIRES_IN).toBe("5m");
    expect(options.jwks).toMatchObject({
      keyPairConfig: { alg: "EdDSA", crv: "Ed25519" },
      rotationInterval: JWKS_ROTATION_INTERVAL,
      gracePeriod: JWKS_GRACE_PERIOD,
    });
    expect(JWKS_ROTATION_INTERVAL).toBe(90 * 86_400);
    expect(options.disableSettingJwtHeader).toBe(true);
  });

  it("T-AUTH-002 disables the token endpoint over HTTP", () => {
    expect(build().options.disabledPaths).toEqual(["/token", ...ADMIN_PLUGIN_PATHS]);
  });

  it("registers no test identity provider unless test mode was accepted", () => {
    expect((build().options.plugins ?? []).map((p) => p.id)).toEqual(PLUGINS);
    const test = build({
      AUTH_TEST_MODE: "1",
      AUTH_TEST_IDP_URL: "http://127.0.0.1:9",
      GOOGLE_CLIENT_ID: undefined,
      GOOGLE_CLIENT_SECRET: undefined,
    }).options;
    expect(test.plugins?.map((p) => p.id)).toEqual([...PLUGINS, "generic-oauth"]);
    expect(Object.keys(test.socialProviders ?? {})).toEqual([]);
  });

  it("cannot be built for a deployed environment with test mode on", () => {
    expect(() =>
      build({
        APP_ENV: "prod",
        PUBLIC_WEB_URL: "https://x.example.com",
        REDIS_URL: "rediss://r:1",
        AUTH_TEST_MODE: "1",
        AUTH_TEST_IDP_URL: "http://127.0.0.1:9",
      }),
    ).toThrow(/AUTH_TEST_MODE: forbidden_outside_local_and_test/);
  });
});
