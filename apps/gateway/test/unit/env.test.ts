// RV-8 config/env.ts (ENVIRONMENT_CONFIGURATION §4). Process-level boot checks: test/process.
import { describe, expect, it } from "vitest";
import { ConfigError, LOCAL_SHA, loadConfig } from "../../src/config/env.ts";
import { DEFAULT_FLAGS } from "../../src/config/flags.ts";

const STARTED_AT = new Date("2027-01-20T09:00:00.000Z");
const MONGO = { MONGODB_URI: "mongodb://localhost:27017/?replicaSet=rs0" };
const REDIS = { REDIS_URL: "redis://localhost:6379" };
const VALID = { PUBLIC_WEB_URL: "http://localhost:3000", ...MONGO, ...REDIS };
const DEPLOYED = {
  APP_ENV: "prod",
  PUBLIC_WEB_URL: "https://codesentinel.example",
  ...MONGO,
  REDIS_URL: "rediss://redis.example:6380",
  TRUST_PROXY_HOPS: "1",
  GIT_SHA: "4acebdd9f1c2",
  BUILT_AT: "2027-01-20T09:00:00Z",
};

function issuesOf(env: Record<string, string>): { variable: string; issue: string }[] {
  try {
    loadConfig(env, STARTED_AT);
  } catch (err) {
    if (err instanceof ConfigError) return err.issues;
    throw err;
  }
  throw new Error("configuration was accepted");
}

describe("RV-8 config/env.ts", () => {
  it("applies the documented defaults", () => {
    expect(loadConfig(VALID, STARTED_AT)).toEqual({
      appEnv: "local",
      port: 8080,
      logLevel: "info",
      trustProxyHops: 1,
      publicWebOrigin: "http://localhost:3000",
      auth: {
        issuer: "http://localhost:3000",
        audience: "codesentinel-gateway",
        jwksUrl: "http://localhost:3000/api/auth/jwks",
      },
      redis: { url: REDIS.REDIS_URL, keyEnv: undefined, connectTimeoutMs: undefined },
      mongo: {
        uri: MONGO.MONGODB_URI,
        dbName: "codesentinel_local",
        serverSelectionTimeoutMs: undefined,
      },
      build: { sha: LOCAL_SHA, builtAt: STARTED_AT.toISOString() },
      flags: DEFAULT_FLAGS,
      limits: {
        snippetMaxLines: 2000,
        snippetMaxBytes: 204_800,
        uploadMaxFiles: 50,
        uploadMaxZipBytes: 10_485_760,
      },
    });
  });

  it("keeps only the origin of PUBLIC_WEB_URL and treats empty variables as unset", () => {
    const config = loadConfig(
      {
        ...MONGO,
        ...REDIS,
        PUBLIC_WEB_URL: "http://localhost:3000/some/path",
        LOG_LEVEL: "",
        PORT: "",
      },
      STARTED_AT,
    );
    expect(config.publicWebOrigin).toBe("http://localhost:3000");
    expect(config.logLevel).toBe("info");
    expect(config.port).toBe(8080);
  });

  it("accepts a complete prod configuration, whatever the URL scheme's case", () => {
    const config = loadConfig(
      { ...DEPLOYED, PUBLIC_WEB_URL: "HTTPS://codesentinel.example" },
      STARTED_AT,
    );
    expect(config.appEnv).toBe("prod");
    expect(config.publicWebOrigin).toBe("https://codesentinel.example");
    expect(config.build).toEqual({ sha: "4acebdd9f1c2", builtAt: "2027-01-20T09:00:00Z" });
  });

  it.each([
    ["PUBLIC_WEB_URL missing", {}, "PUBLIC_WEB_URL"],
    ["PUBLIC_WEB_URL not a URL", { PUBLIC_WEB_URL: "fake-not-a-url" }, "PUBLIC_WEB_URL"],
    ["PUBLIC_WEB_URL not http(s)", { PUBLIC_WEB_URL: "ftp://files.example" }, "PUBLIC_WEB_URL"],
    ["REDIS_URL missing", { PUBLIC_WEB_URL: "http://localhost:3000", ...MONGO }, "REDIS_URL"],
    ["REDIS_URL not redis", { ...VALID, REDIS_URL: "http://cache.example" }, "REDIS_URL"],
    ["REDIS_KEY_ENV invalid", { ...VALID, REDIS_KEY_ENV: "Stage:1" }, "REDIS_KEY_ENV"],
    [
      "REDIS timeout too small",
      { ...VALID, REDIS_CONNECT_TIMEOUT_MS: "5" },
      "REDIS_CONNECT_TIMEOUT_MS",
    ],
    ["MONGODB_URI missing", { PUBLIC_WEB_URL: "http://localhost:3000" }, "MONGODB_URI"],
    ["MONGODB_URI not mongodb", { ...VALID, MONGODB_URI: "http://db.example" }, "MONGODB_URI"],
    ["MONGODB_DB invalid", { ...VALID, MONGODB_DB: "bad name!" }, "MONGODB_DB"],
    [
      "MONGODB timeout too small",
      { ...VALID, MONGODB_SERVER_SELECTION_TIMEOUT_MS: "5" },
      "MONGODB_SERVER_SELECTION_TIMEOUT_MS",
    ],
    ["PORT not a number", { ...VALID, PORT: "eighty" }, "PORT"],
    ["PORT out of range", { ...VALID, PORT: "70000" }, "PORT"],
    ["APP_ENV unknown", { ...VALID, APP_ENV: "production" }, "APP_ENV"],
    ["LOG_LEVEL unknown", { ...VALID, LOG_LEVEL: "verbose" }, "LOG_LEVEL"],
    ["TRUST_PROXY_HOPS negative", { ...VALID, TRUST_PROXY_HOPS: "-1" }, "TRUST_PROXY_HOPS"],
    ["GIT_SHA not hex", { ...VALID, GIT_SHA: "main" }, "GIT_SHA"],
    ["BUILT_AT not a timestamp", { ...VALID, BUILT_AT: "yesterday" }, "BUILT_AT"],
  ])("rejects %s", (_name, env, variable) => {
    expect(issuesOf(env).map((i) => i.variable)).toContain(variable);
  });

  it.each(["staging", "prod"])(
    "%s requires HTTPS, an explicit proxy hop count and build metadata",
    (appEnv) => {
      expect(
        issuesOf({
          APP_ENV: appEnv,
          PUBLIC_WEB_URL: "http://codesentinel.example",
          ...MONGO,
          ...REDIS,
        }),
      ).toEqual([
        { variable: "PUBLIC_WEB_URL", issue: "https_required" },
        { variable: "REDIS_URL", issue: "tls_required" },
        { variable: "GIT_SHA", issue: "required_when_deployed" },
        { variable: "BUILT_AT", issue: "required_when_deployed" },
        { variable: "TRUST_PROXY_HOPS", issue: "required_when_deployed" },
      ]);
    },
  );

  it("T-DB-001 MONGODB_DB is the only database name: default per APP_ENV, and no name in the URI", () => {
    expect(loadConfig({ ...DEPLOYED, APP_ENV: "staging" }, STARTED_AT).mongo.dbName).toBe(
      "codesentinel_staging",
    );
    expect(loadConfig({ ...VALID, MONGODB_DB: "cs_custom" }, STARTED_AT).mongo.dbName).toBe(
      "cs_custom",
    );
    for (const uri of [
      "mongodb://h:27017/appdb",
      "mongodb+srv://h.example/appdb?retryWrites=true",
    ]) {
      expect(issuesOf({ ...VALID, MONGODB_URI: uri })).toEqual([
        { variable: "MONGODB_URI", issue: "mongo_uri_without_database_name" },
      ]);
    }
    expect(
      loadConfig({ ...VALID, MONGODB_URI: "mongodb+srv://h.example/?retryWrites=true" }, STARTED_AT)
        .mongo.uri,
    ).toContain("srv");
  });

  it("T-DB-002 REDIS_URL needs TLS in staging and prod only, and REDIS_KEY_ENV reaches the config", () => {
    expect(
      loadConfig({ ...VALID, REDIS_URL: "redis://:fake-pw@cache.example:6379/1" }, STARTED_AT),
    ).toBeDefined();
    expect(
      loadConfig(
        { ...VALID, REDIS_KEY_ENV: "staging", REDIS_CONNECT_TIMEOUT_MS: "800" },
        STARTED_AT,
      ).redis,
    ).toEqual({
      url: REDIS.REDIS_URL,
      keyEnv: "staging",
      connectTimeoutMs: 800,
    });
    for (const appEnv of ["staging", "prod"]) {
      expect(
        issuesOf({ ...DEPLOYED, APP_ENV: appEnv, REDIS_URL: "redis://cache.example:6379" }),
      ).toEqual([{ variable: "REDIS_URL", issue: "tls_required" }]);
    }
  });

  it("T-AUTH-002 derives issuer and JWKS URL from the origin of PUBLIC_WEB_URL, whatever its path or slash", () => {
    for (const url of [
      "https://codesentinel.example",
      "https://codesentinel.example/",
      "https://codesentinel.example/x/y?z=1",
    ]) {
      expect(loadConfig({ ...DEPLOYED, PUBLIC_WEB_URL: url }, STARTED_AT).auth).toEqual({
        issuer: "https://codesentinel.example",
        audience: "codesentinel-gateway",
        jwksUrl: "https://codesentinel.example/api/auth/jwks",
      });
    }
  });

  it("T-AUTH-002 accepts an explicit JWKS_URL and audience, and rejects a malformed audience", () => {
    const c = loadConfig(
      {
        ...VALID,
        JWKS_URL: "http://localhost:3999/api/auth/jwks",
        JWT_AUDIENCE_GATEWAY: "gw-test",
      },
      STARTED_AT,
    );
    expect(c.auth).toMatchObject({
      jwksUrl: "http://localhost:3999/api/auth/jwks",
      audience: "gw-test",
    });
    expect(
      issuesOf({ ...VALID, JWT_AUDIENCE_GATEWAY: "has space" }).map((i) => i.variable),
    ).toEqual(["JWT_AUDIENCE_GATEWAY"]);
    expect(issuesOf({ ...VALID, JWKS_URL: "ftp://x.example/jwks" }).map((i) => i.variable)).toEqual(
      ["JWKS_URL"],
    );
  });

  it("T-AUTH-002 JWKS_URL must be https in staging and prod, like PUBLIC_WEB_URL", () => {
    for (const appEnv of ["staging", "prod"]) {
      expect(
        issuesOf({
          ...DEPLOYED,
          APP_ENV: appEnv,
          JWKS_URL: "http://codesentinel.example/api/auth/jwks",
        }),
      ).toEqual([{ variable: "JWKS_URL", issue: "https_required" }]);
      expect(
        loadConfig(
          { ...DEPLOYED, APP_ENV: appEnv, JWKS_URL: "https://codesentinel.example/api/auth/jwks" },
          STARTED_AT,
        ).auth.jwksUrl,
      ).toBe("https://codesentinel.example/api/auth/jwks");
    }
    // The default follows PUBLIC_WEB_URL, which is already https there.
    expect(loadConfig(DEPLOYED, STARTED_AT).auth.jwksUrl.startsWith("https://")).toBe(true);
  });

  it("names variables and problems but never their values", () => {
    const value = "fake-secret-value-123";
    try {
      loadConfig({ PUBLIC_WEB_URL: value, PORT: value, LOG_LEVEL: value }, STARTED_AT);
      expect.unreachable("configuration was accepted");
    } catch (err) {
      expect(err).toBeInstanceOf(ConfigError);
      const error = err as ConfigError;
      expect(error.message).toContain("PUBLIC_WEB_URL");
      expect(`${error.message} ${JSON.stringify(error.issues)}`).not.toContain(value);
    }
  });
});
