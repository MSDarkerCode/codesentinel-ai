// Validated auth configuration (ENVIRONMENT_CONFIGURATION §4, REQUEST_VALIDATION RV-8).
// Parsing is a pure function of the given environment so tests can call it with any values.
import { z } from "zod";

export const APP_ENVS = ["local", "test", "preview", "staging", "prod"] as const;
export type AppEnv = (typeof APP_ENVS)[number];

/** Environments served over HTTPS from a deployed build: secure cookies and TLS Redis are mandatory. */
const DEPLOYED_ENVS: ReadonlySet<AppEnv> = new Set(["preview", "staging", "prod"]);
/** The only environments where the test identity provider may exist (AUTHENTICATION_FLOW §8). */
const TEST_MODE_ENVS: ReadonlySet<AppEnv> = new Set(["local", "test"]);

/** DATABASE_SCHEMA §1: `codesentinel_{env}`. */
export const defaultDbName = (appEnv: AppEnv): string => `codesentinel_${appEnv}`;

/** The database name comes from MONGODB_DB only; a name in the URI path would be a second source. */
const MONGO_URI_PATTERN = /^mongodb(\+srv)?:\/\/[^/?]+\/?(\?.*)?$/;

const flag = z
  .enum(["0", "1"])
  .optional()
  .transform((v) => v === "1");

const EnvSchema = z
  .object({
    APP_ENV: z.enum(APP_ENVS).default("local"),
    PUBLIC_WEB_URL: z.url({ protocol: /^https?$/ }),
    // 32+ characters: generated with `openssl rand -base64 32` (AUTHENTICATION_FLOW §8).
    BETTER_AUTH_SECRET: z.string().min(32),
    GOOGLE_CLIENT_ID: z.string().min(1).optional(),
    GOOGLE_CLIENT_SECRET: z.string().min(1).optional(),
    MONGODB_URI: z
      .string()
      .refine((uri) => MONGO_URI_PATTERN.test(uri), { message: "mongo_uri_without_database_name" }),
    MONGODB_DB: z
      .string()
      .regex(/^[A-Za-z0-9_-]{1,38}$/)
      .optional(),
    REDIS_URL: z.url({ protocol: /^rediss?$/ }),
    REDIS_KEY_ENV: z
      .string()
      .regex(/^[a-z0-9-]{1,16}$/)
      .optional(),
    // `aud` of the Gateway JWT; must equal the Gateway's JWT_AUDIENCE_GATEWAY (SYSTEM_DESIGN §9).
    JWT_AUDIENCE_GATEWAY: z
      .string()
      .regex(/^[A-Za-z0-9._-]{1,64}$/)
      .default("codesentinel-gateway"),
    AUTH_TEST_MODE: flag,
    // Base URL of the stub OIDC provider; only read in test mode.
    AUTH_TEST_IDP_URL: z.url({ protocol: /^https?$/ }).optional(),
  })
  .superRefine((env, ctx) => {
    const issue = (path: string, message: string) =>
      ctx.addIssue({ code: "custom", path: [path], message });

    if (env.AUTH_TEST_MODE) {
      if (!TEST_MODE_ENVS.has(env.APP_ENV))
        issue("AUTH_TEST_MODE", "forbidden_outside_local_and_test");
      if (!env.AUTH_TEST_IDP_URL) issue("AUTH_TEST_IDP_URL", "required_in_test_mode");
    } else {
      if (!env.GOOGLE_CLIENT_ID) issue("GOOGLE_CLIENT_ID", "required");
      if (!env.GOOGLE_CLIENT_SECRET) issue("GOOGLE_CLIENT_SECRET", "required");
    }

    if (!DEPLOYED_ENVS.has(env.APP_ENV)) return;
    if (new URL(env.PUBLIC_WEB_URL).protocol !== "https:")
      issue("PUBLIC_WEB_URL", "https_required");
    if (new URL(env.REDIS_URL).protocol !== "rediss:") issue("REDIS_URL", "tls_required");
  });

export type AuthConfig = {
  appEnv: AppEnv;
  /** Origin of PUBLIC_WEB_URL: the only trusted origin. */
  origin: string;
  baseURL: string;
  secret: string;
  /** `aud` of the Gateway JWT. The `iss` is `origin`, exactly as the Gateway derives it. */
  jwtAudience: string;
  /** Cookies carry the Secure attribute (and the `__Secure-` prefix) when the site is served over HTTPS. */
  secureCookies: boolean;
  google: { clientId: string; clientSecret: string } | undefined;
  mongo: { uri: string; dbName: string };
  redis: { url: string; keyEnv: string | undefined };
  /** Present only when AUTH_TEST_MODE=1 in local or test. */
  testIdp: { baseUrl: string } | undefined;
};

export class AuthConfigError extends Error {
  readonly issues: readonly string[];
  constructor(issues: readonly string[]) {
    // Names and reasons only: values may be secrets.
    super(`Invalid auth configuration: ${issues.join(", ")}`);
    this.name = "AuthConfigError";
    this.issues = issues;
  }
}

export function loadAuthConfig(source: Readonly<Record<string, string | undefined>>): AuthConfig {
  const parsed = EnvSchema.safeParse(source);
  if (!parsed.success) {
    throw new AuthConfigError(
      parsed.error.issues.map((i) => `${i.path.join(".") || "env"}: ${i.message}`),
    );
  }
  const env = parsed.data;
  const origin = new URL(env.PUBLIC_WEB_URL).origin;
  return {
    appEnv: env.APP_ENV,
    origin,
    baseURL: origin,
    secret: env.BETTER_AUTH_SECRET,
    jwtAudience: env.JWT_AUDIENCE_GATEWAY,
    secureCookies: new URL(origin).protocol === "https:",
    google:
      env.GOOGLE_CLIENT_ID && env.GOOGLE_CLIENT_SECRET
        ? { clientId: env.GOOGLE_CLIENT_ID, clientSecret: env.GOOGLE_CLIENT_SECRET }
        : undefined,
    mongo: { uri: env.MONGODB_URI, dbName: env.MONGODB_DB ?? defaultDbName(env.APP_ENV) },
    redis: { url: env.REDIS_URL, keyEnv: env.REDIS_KEY_ENV },
    testIdp:
      env.AUTH_TEST_MODE && env.AUTH_TEST_IDP_URL ? { baseUrl: env.AUTH_TEST_IDP_URL } : undefined,
  };
}
