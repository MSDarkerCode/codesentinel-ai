// Validated configuration (SYSTEM_DESIGN §9, ENVIRONMENT_CONFIGURATION §4, REQUEST_VALIDATION RV-8).
// The process refuses to start on invalid configuration. Each task adds the variables it uses.
// This file imports `zod` and nothing else: the Web's cross-service test loads it as it is
// (apps/web/test/integration/gateway-jwt.test.ts), so a relative import here breaks the Web typecheck.
import { z } from "zod";

// Feature flags (SYSTEM_DESIGN §10): environment-driven, read once at boot. `FLAGS` is a comma list
// of `name=on|off` that overrides the defaults below, e.g. `prBot=on,semanticSearch=off`.
export const FLAG_NAMES = [
  "uploads",
  "repoScan",
  "prBot",
  "mlExplain",
  "semanticSearch",
  "llmFix",
  "guestMode",
  "maintenance",
  "statusBanner",
] as const;
export type FlagName = (typeof FLAG_NAMES)[number];
export type Flags = Record<FlagName, boolean>;

export const DEFAULT_FLAGS: Flags = {
  uploads: true,
  repoScan: true,
  prBot: false,
  mlExplain: true,
  semanticSearch: false,
  llmFix: false,
  guestMode: true,
  maintenance: false,
  statusBanner: false,
};

export type FlagsParse = { ok: true; flags: Flags } | { ok: false; issue: string };

/** A bad entry refuses boot: a typo in a flag must not silently leave a feature on or off. */
export function parseFlags(raw: string | undefined): FlagsParse {
  const flags: Flags = { ...DEFAULT_FLAGS };
  const entries = (raw ?? "")
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean);
  for (const entry of entries) {
    const [name, value, ...rest] = entry.split("=");
    if (rest.length > 0 || name === undefined || value === undefined) {
      return { ok: false, issue: "flags_malformed" };
    }
    const flag = FLAG_NAMES.find((known) => known === name.trim());
    if (!flag) return { ok: false, issue: "flags_unknown_name" };
    const state = value.trim();
    if (state !== "on" && state !== "off") return { ok: false, issue: "flags_value_not_on_off" };
    flags[flag] = state === "on";
  }
  return { ok: true, flags };
}

export const APP_ENVS = ["local", "test", "preview", "staging", "prod"] as const;
export const LOG_LEVELS = ["debug", "info", "warn", "error"] as const;
export type AppEnv = (typeof APP_ENVS)[number];
export type LogLevel = (typeof LOG_LEVELS)[number];

/** Environments that run a built image: build metadata and HTTPS are mandatory there. */
const DEPLOYED_ENVS: ReadonlySet<AppEnv> = new Set(["staging", "prod"]);
/** Local and test runs sit behind at most one proxy (BACKEND_ARCHITECTURE §8 default). */
const DEFAULT_TRUST_PROXY_HOPS = 1;
/** Placeholder SHA for local and test runs, which have no image build. */
export const LOCAL_SHA = "0000000";

/** DATABASE_SCHEMA §1: `codesentinel_{env}`. */
export const defaultDbName = (appEnv: AppEnv): string => `codesentinel_${appEnv}`;

/**
 * The database name is MONGODB_DB only: a name in the URI path would be a second, conflicting
 * source, so a URI with a path is rejected.
 */
const MONGO_URI_PATTERN = /^mongodb(\+srv)?:\/\/[^/?]+\/?(\?.*)?$/;
export const MongoUriSchema = z
  .string()
  .refine((uri) => MONGO_URI_PATTERN.test(uri), { message: "mongo_uri_without_database_name" });
export const MongoDbNameSchema = z.string().regex(/^[A-Za-z0-9_-]{1,38}$/);

const EnvSchema = z
  .object({
    APP_ENV: z.enum(APP_ENVS).default("local"),
    PORT: z.coerce.number().int().min(0).max(65535).default(8080),
    LOG_LEVEL: z.enum(LOG_LEVELS).default("info"),
    TRUST_PROXY_HOPS: z.coerce.number().int().min(0).max(10).optional(),
    PUBLIC_WEB_URL: z.url({ protocol: /^https?$/ }),
    // JWKS of the Web's Better Auth (AUTHENTICATION §4.2); default `${PUBLIC_WEB_URL}/api/auth/jwks`.
    JWKS_URL: z.url({ protocol: /^https?$/ }).optional(),
    // `aud` the Gateway requires on user JWTs (SYSTEM_DESIGN §9).
    JWT_AUDIENCE_GATEWAY: z
      .string()
      .regex(/^[A-Za-z0-9._-]{1,64}$/)
      .default("codesentinel-gateway"),
    MONGODB_URI: MongoUriSchema,
    MONGODB_DB: MongoDbNameSchema.optional(),
    // Time to find a Mongo server at boot and per operation (default 10 s).
    MONGODB_SERVER_SELECTION_TIMEOUT_MS: z.coerce.number().int().min(100).max(60_000).optional(),
    // TLS (rediss://) is required in staging and prod (NFR-SEC-01, REDIS_DESIGN §2).
    REDIS_URL: z.url({ protocol: /^rediss?$/ }),
    // Added to every key when environments share one Redis instance (ENVIRONMENT_CONFIGURATION ENV-3).
    REDIS_KEY_ENV: z
      .string()
      .regex(/^[a-z0-9-]{1,16}$/)
      .optional(),
    // Time to connect to Redis at boot, ms (default 5000).
    REDIS_CONNECT_TIMEOUT_MS: z.coerce.number().int().min(100).max(60_000).optional(),
    GIT_SHA: z
      .string()
      .regex(/^[0-9a-f]{7,40}$/)
      .optional(),
    BUILT_AT: z.iso.datetime().optional(),
    // Feature flags, `name=on|off` comma list (SYSTEM_DESIGN §10); unset keeps the defaults.
    FLAGS: z
      .string()
      .refine((raw) => parseFlags(raw).ok, { message: "flags_invalid" })
      .optional(),
    // Public limits (SYSTEM_DESIGN §9 †). SNIPPET_MAX_* must equal the ML service's values.
    SNIPPET_MAX_LINES: z.coerce.number().int().min(1).max(100_000).default(2000),
    SNIPPET_MAX_BYTES: z.coerce.number().int().min(1).max(10_485_760).default(204_800),
    UPLOAD_MAX_FILES: z.coerce.number().int().min(1).max(1000).default(50),
    UPLOAD_MAX_ZIP_BYTES: z.coerce.number().int().min(1).max(104_857_600).default(10_485_760),
  })
  .superRefine((env, ctx) => {
    if (!DEPLOYED_ENVS.has(env.APP_ENV)) return;
    if (new URL(env.PUBLIC_WEB_URL).protocol !== "https:") {
      ctx.addIssue({ code: "custom", path: ["PUBLIC_WEB_URL"], message: "https_required" });
    }
    if (env.JWKS_URL && new URL(env.JWKS_URL).protocol !== "https:") {
      ctx.addIssue({ code: "custom", path: ["JWKS_URL"], message: "https_required" });
    }
    if (new URL(env.REDIS_URL).protocol !== "rediss:") {
      ctx.addIssue({ code: "custom", path: ["REDIS_URL"], message: "tls_required" });
    }
    // A wrong hop count lets clients spoof their IP or lumps every client together (rate limits).
    for (const name of ["GIT_SHA", "BUILT_AT", "TRUST_PROXY_HOPS"] as const) {
      if (env[name] === undefined) {
        ctx.addIssue({ code: "custom", path: [name], message: "required_when_deployed" });
      }
    }
  });

export type Config = {
  appEnv: AppEnv;
  port: number;
  logLevel: LogLevel;
  trustProxyHops: number;
  /** Origin of PUBLIC_WEB_URL: the only CORS origin. */
  publicWebOrigin: string;
  /** User-JWT verification (AUTHENTICATION §4): issuer is the Web origin, exactly. */
  auth: { issuer: string; audience: string; jwksUrl: string };
  redis: { url: string; keyEnv: string | undefined; connectTimeoutMs: number | undefined };
  mongo: { uri: string; dbName: string; serverSelectionTimeoutMs: number | undefined };
  build: { sha: string; builtAt: string };
  flags: Flags;
  /** Limits shown to clients in GET /config and enforced by the routes that use them. */
  limits: {
    snippetMaxLines: number;
    snippetMaxBytes: number;
    uploadMaxFiles: number;
    uploadMaxZipBytes: number;
  };
};

export type ConfigIssue = { variable: string; issue: string };

/** Lists the variables at fault and the kind of problem, never their values (they may be secrets). */
export class ConfigError extends Error {
  readonly issues: ConfigIssue[];

  constructor(issues: ConfigIssue[]) {
    super(`Invalid configuration: ${issues.map((i) => `${i.variable} (${i.issue})`).join(", ")}`);
    this.name = "ConfigError";
    this.issues = issues;
  }
}

/** Empty variables count as unset, so `FOO=` in a compose file means "use the default". */
function withoutEmpty(env: NodeJS.ProcessEnv): Record<string, string> {
  return Object.fromEntries(
    Object.entries(env).filter((entry): entry is [string, string] => Boolean(entry[1])),
  );
}

/** The schema already refused an invalid list, so this only unwraps it. */
function flagsOf(raw: string | undefined): Flags {
  const parsed = parseFlags(raw);
  if (!parsed.ok) throw new ConfigError([{ variable: "FLAGS", issue: parsed.issue }]);
  return parsed.flags;
}

export function loadConfig(env: NodeJS.ProcessEnv, startedAt: Date): Config {
  const parsed = EnvSchema.safeParse(withoutEmpty(env));
  if (!parsed.success) {
    throw new ConfigError(
      parsed.error.issues.map((i) => ({
        variable: i.path.map(String).join(".") || "(root)",
        // Custom checks carry their reason in the message; Zod's own issues use their code.
        issue: i.code === "custom" ? i.message : i.code,
      })),
    );
  }
  const e = parsed.data;
  return {
    appEnv: e.APP_ENV,
    port: e.PORT,
    logLevel: e.LOG_LEVEL,
    trustProxyHops: e.TRUST_PROXY_HOPS ?? DEFAULT_TRUST_PROXY_HOPS,
    publicWebOrigin: new URL(e.PUBLIC_WEB_URL).origin,
    auth: {
      issuer: new URL(e.PUBLIC_WEB_URL).origin,
      audience: e.JWT_AUDIENCE_GATEWAY,
      jwksUrl: e.JWKS_URL ?? `${new URL(e.PUBLIC_WEB_URL).origin}/api/auth/jwks`,
    },
    redis: {
      url: e.REDIS_URL,
      keyEnv: e.REDIS_KEY_ENV,
      connectTimeoutMs: e.REDIS_CONNECT_TIMEOUT_MS,
    },
    mongo: {
      uri: e.MONGODB_URI,
      dbName: e.MONGODB_DB ?? defaultDbName(e.APP_ENV),
      serverSelectionTimeoutMs: e.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
    },
    build: { sha: e.GIT_SHA ?? LOCAL_SHA, builtAt: e.BUILT_AT ?? startedAt.toISOString() },
    flags: flagsOf(e.FLAGS),
    limits: {
      snippetMaxLines: e.SNIPPET_MAX_LINES,
      snippetMaxBytes: e.SNIPPET_MAX_BYTES,
      uploadMaxFiles: e.UPLOAD_MAX_FILES,
      uploadMaxZipBytes: e.UPLOAD_MAX_ZIP_BYTES,
    },
  };
}
