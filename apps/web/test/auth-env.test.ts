// @vitest-environment node
import { describe, expect, it } from "vitest";
import { AuthConfigError, loadAuthConfig } from "../lib/auth-env";

const SECRET = "x".repeat(32);
const base = {
  APP_ENV: "local",
  PUBLIC_WEB_URL: "http://localhost:3000",
  BETTER_AUTH_SECRET: SECRET,
  GOOGLE_CLIENT_ID: "id",
  GOOGLE_CLIENT_SECRET: "secret",
  MONGODB_URI: "mongodb://localhost:27017/?directConnection=true",
  REDIS_URL: "redis://localhost:6379",
};
const deployed = {
  ...base,
  APP_ENV: "staging",
  PUBLIC_WEB_URL: "https://staging.example.com",
  REDIS_URL: "rediss://r.example.com:6380",
};

const issuesOf = (env: Record<string, string | undefined>): string[] => {
  try {
    loadAuthConfig(env);
  } catch (e) {
    if (e instanceof AuthConfigError) return [...e.issues];
    throw e;
  }
  return [];
};

describe("loadAuthConfig", () => {
  it("accepts a local configuration and derives defaults", () => {
    const c = loadAuthConfig(base);
    expect(c.appEnv).toBe("local");
    expect(c.origin).toBe("http://localhost:3000");
    expect(c.secureCookies).toBe(false);
    expect(c.mongo.dbName).toBe("codesentinel_local");
    expect(c.google).toEqual({ clientId: "id", clientSecret: "secret" });
    expect(c.testIdp).toBeUndefined();
  });

  it("uses MONGODB_DB when given and normalises the origin", () => {
    const c = loadAuthConfig({
      ...base,
      MONGODB_DB: "codesentinel_dev",
      PUBLIC_WEB_URL: "http://localhost:3000/ignored/path",
    });
    expect(c.mongo.dbName).toBe("codesentinel_dev");
    expect(c.baseURL).toBe("http://localhost:3000");
  });

  it("requires a 32 character secret and the Google client outside test mode", () => {
    expect(issuesOf({ ...base, BETTER_AUTH_SECRET: "short" })).toContain(
      "BETTER_AUTH_SECRET: Too small: expected string to have >=32 characters",
    );
    expect(
      issuesOf({ ...base, GOOGLE_CLIENT_ID: undefined, GOOGLE_CLIENT_SECRET: undefined }),
    ).toEqual(["GOOGLE_CLIENT_ID: required", "GOOGLE_CLIENT_SECRET: required"]);
  });

  it("rejects a database name inside the Mongo URI", () => {
    expect(issuesOf({ ...base, MONGODB_URI: "mongodb://localhost:27017/codesentinel" })).toEqual([
      "MONGODB_URI: mongo_uri_without_database_name",
    ]);
  });

  it("requires HTTPS, TLS Redis and secure cookies when deployed", () => {
    expect(loadAuthConfig(deployed).secureCookies).toBe(true);
    expect(issuesOf({ ...deployed, PUBLIC_WEB_URL: "http://staging.example.com" })).toEqual([
      "PUBLIC_WEB_URL: https_required",
    ]);
    expect(issuesOf({ ...deployed, REDIS_URL: "redis://r.example.com:6379" })).toEqual([
      "REDIS_URL: tls_required",
    ]);
  });

  it("never echoes a secret value in an error", () => {
    const issues = issuesOf({
      ...base,
      BETTER_AUTH_SECRET: "tiny-secret-value",
      MONGODB_URI: "mongodb://user:hunter2@h/db",
    });
    expect(issues.join(" ")).not.toMatch(/tiny-secret-value|hunter2/);
  });
});

describe("T-AUTH-002 JWT audience", () => {
  it("defaults to codesentinel-gateway, takes a valid override and rejects a malformed one", () => {
    expect(loadAuthConfig(base).jwtAudience).toBe("codesentinel-gateway");
    expect(loadAuthConfig({ ...base, JWT_AUDIENCE_GATEWAY: "gw-test" }).jwtAudience).toBe(
      "gw-test",
    );
    expect(issuesOf({ ...base, JWT_AUDIENCE_GATEWAY: "has space" })).toHaveLength(1);
  });

  it("the issuer is the origin of PUBLIC_WEB_URL whatever its slash or path", () => {
    for (const url of [
      "http://localhost:3000",
      "http://localhost:3000/",
      "http://localhost:3000/a/b?c=1",
    ]) {
      expect(loadAuthConfig({ ...base, PUBLIC_WEB_URL: url }).origin).toBe("http://localhost:3000");
    }
  });
});

describe("test identity provider guard (AUTHENTICATION_FLOW §8)", () => {
  const testMode = { ...base, AUTH_TEST_MODE: "1", AUTH_TEST_IDP_URL: "http://127.0.0.1:9999" };

  it.each(["local", "test"])("is allowed in %s without Google credentials", (appEnv) => {
    const c = loadAuthConfig({
      ...testMode,
      APP_ENV: appEnv,
      GOOGLE_CLIENT_ID: undefined,
      GOOGLE_CLIENT_SECRET: undefined,
    });
    expect(c.testIdp).toEqual({ baseUrl: "http://127.0.0.1:9999" });
    expect(c.google).toBeUndefined();
  });

  it.each(["preview", "staging", "prod"])("is refused in %s", (appEnv) => {
    const env = {
      ...deployed,
      ...testMode,
      APP_ENV: appEnv,
      PUBLIC_WEB_URL: "https://web.example.com",
      REDIS_URL: "rediss://r.example.com:6380",
    };
    expect(issuesOf(env)).toContain("AUTH_TEST_MODE: forbidden_outside_local_and_test");
  });

  it("is refused with no APP_ENV set to a deployed value either way round", () => {
    expect(issuesOf({ ...deployed, APP_ENV: "prod", AUTH_TEST_MODE: "1" })).toContain(
      "AUTH_TEST_MODE: forbidden_outside_local_and_test",
    );
  });

  it("needs the stub URL", () => {
    expect(issuesOf({ ...base, AUTH_TEST_MODE: "1" })).toContain(
      "AUTH_TEST_IDP_URL: required_in_test_mode",
    );
  });

  it("ignores the stub URL when test mode is off", () => {
    expect(
      loadAuthConfig({ ...base, AUTH_TEST_IDP_URL: "http://127.0.0.1:9999" }).testIdp,
    ).toBeUndefined();
    expect(
      loadAuthConfig({ ...base, AUTH_TEST_MODE: "0", AUTH_TEST_IDP_URL: "http://127.0.0.1:9999" })
        .testIdp,
    ).toBeUndefined();
  });
});
