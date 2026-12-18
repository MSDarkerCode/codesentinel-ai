// The single Better Auth wrapper (ARCHITECTURE AR-6, ADR-0006): Google sign-in, MongoDB for users and
// sessions, Redis as secondary storage, short-lived JWTs for the Gateway (T-AUTH-002), and the admin
// plugin for the `role` and `banned` fields (T-AUTH-003).
import { betterAuth, type BetterAuthPlugin } from "better-auth";
import { randomUUID } from "node:crypto";
import { APIError } from "better-auth/api";
import { mongodbAdapter } from "better-auth/adapters/mongodb";
import { admin, genericOAuth, jwt } from "better-auth/plugins";
import type { Redis } from "ioredis";
import type { MongoClient } from "mongodb";
import { loadAuthConfig, type AuthConfig } from "./auth-env";
import { authDb, authMongoClient } from "./auth-mongo";
import { authKeyPrefix, connectAuthRedis, redisSecondaryStorage } from "./auth-redis";

/** Idle lifetime 7 days, refreshed at most once a day (FR-AUTH-02). */
export const SESSION_EXPIRES_IN = 7 * 24 * 60 * 60;
export const SESSION_UPDATE_AGE = 24 * 60 * 60;
/** Cookie names become `cs.session_token`, or `__Secure-cs.session_token` over HTTPS. */
export const COOKIE_PREFIX = "cs";
/** Where Better Auth sends sign-in errors (`/login?error=…`, AUTHENTICATION_FLOW §2). */
export const LOGIN_PATH = "/login";
export const TEST_PROVIDER_ID = "test-idp";
/** Gateway JWT lifetime: 5 minutes (AUTHENTICATION §4.1); the Gateway refuses anything longer. */
export const GATEWAY_JWT_EXPIRES_IN = "5m";
/** Signing keys rotate every 90 days; a retired key stays published for an hour (AUTHENTICATION §5.3). */
export const JWKS_ROTATION_INTERVAL = 90 * 24 * 60 * 60;
export const JWKS_GRACE_PERIOD = 60 * 60;

/**
 * Every HTTP endpoint of the admin plugin, all switched off. Roles are granted only by the owner
 * outside the product (AUTHORIZATION_RULES AS-1), admin screens use the Gateway (AZ-5), and
 * impersonation would let an admin read another user's data. The plugin is here for its `role` and
 * `banned` user fields and its sign-in ban check. Server-side `auth.api.*` calls are not affected.
 * A test fails when a Better Auth upgrade adds an endpoint that is missing from this list.
 */
export const ADMIN_PLUGIN_PATHS = [
  "/admin/set-role",
  "/admin/get-user",
  "/admin/create-user",
  "/admin/update-user",
  "/admin/list-users",
  "/admin/list-user-sessions",
  "/admin/unban-user",
  "/admin/ban-user",
  "/admin/impersonate-user",
  "/admin/stop-impersonating",
  "/admin/revoke-user-session",
  "/admin/revoke-user-sessions",
  "/admin/remove-user",
  "/admin/set-user-password",
  "/admin/has-permission",
] as const;

const accountDisabled = () =>
  new APIError("FORBIDDEN", { code: "account_disabled", message: "This account is disabled" });

/**
 * Refuses a session to a banned user with our own `account_disabled` code (AUTH-06). Listed before
 * `admin()` in `plugins`, because plugin hooks run in that order and the admin plugin's own check
 * would otherwise answer first with its `BANNED_USER` code. An expired timed ban no longer counts.
 */
const bannedUserGate = {
  id: "cs-banned-user-gate",
  init: () => ({
    options: {
      databaseHooks: {
        session: {
          create: {
            before: async (
              session: { userId: string },
              ctx: {
                context: { internalAdapter: { findUserById: (id: string) => Promise<unknown> } };
              } | null,
            ) => {
              const user = (await ctx?.context.internalAdapter.findUserById(session.userId)) as
                { banned?: boolean | null; banExpires?: Date | string | null } | null | undefined;
              const expired = user?.banExpires ? new Date(user.banExpires) <= new Date() : false;
              if (user?.banned === true && !expired) throw accountDisabled();
            },
          },
        },
      },
    },
  }),
} satisfies BetterAuthPlugin;

const unverifiedEmail = () =>
  new APIError("FORBIDDEN", { code: "unverified_email", message: "Email address is not verified" });

export type AuthDeps = { mongo: MongoClient; redis: Redis };

export function createAuth(config: AuthConfig, deps: AuthDeps) {
  const secondaryStorage = redisSecondaryStorage(deps.redis, authKeyPrefix(config.redis.keyEnv));

  return betterAuth({
    baseURL: config.baseURL,
    secret: config.secret,
    // Only our own origin is trusted: callbackURL, errorCallbackURL and redirects must be paths on it.
    trustedOrigins: [config.origin],
    database: mongodbAdapter(authDb(deps.mongo, config.mongo.dbName)),
    secondaryStorage,
    socialProviders: config.google
      ? {
          google: {
            clientId: config.google.clientId,
            clientSecret: config.google.clientSecret,
            prompt: "select_account",
            scope: ["openid", "email", "profile"],
          },
        }
      : {},
    session: {
      expiresIn: SESSION_EXPIRES_IN,
      updateAge: SESSION_UPDATE_AGE,
      // With secondary storage Better Auth keeps sessions only in Redis unless told otherwise;
      // DATABASE_SCHEMA §5.2 wants them in MongoDB too, and sign-out must delete both.
      storeSessionInDatabase: true,
    },
    account: {
      // Google tokens are not used after sign-in. They are stripped before storage (hooks below);
      // anything that still reaches the database is encrypted.
      encryptOAuthTokens: true,
      accountLinking: { enabled: false },
    },
    user: {
      additionalFields: {
        plan: { type: "string", defaultValue: "free", input: false },
        lastLoginAt: { type: "date", required: false, input: false },
      },
    },
    advanced: {
      cookiePrefix: COOKIE_PREFIX,
      useSecureCookies: config.secureCookies,
      defaultCookieAttributes: { httpOnly: true, sameSite: "lax", secure: config.secureCookies },
      // Better Auth 1.7.30 turns origin and CSRF checks off by default when NODE_ENV is "test".
      // Pinned on so tests exercise the same checks as production.
      disableOriginCheck: false,
      disableCSRFCheck: false,
    },
    rateLimit: { enabled: true, storage: "secondary-storage" },
    onAPIError: { errorURL: LOGIN_PATH },
    databaseHooks: {
      user: {
        create: {
          before: async (user) => {
            if (user.emailVerified !== true) throw unverifiedEmail();
            return { data: user };
          },
        },
      },
      account: {
        create: { before: async (account) => ({ data: withoutProviderTokens(account) }) },
        update: { before: async (account) => ({ data: withoutProviderTokens(account) }) },
      },
      session: {
        create: {
          before: async (session, ctx) => {
            const user = await ctx?.context.internalAdapter.findUserById(session.userId);
            if (user && user.emailVerified !== true) throw unverifiedEmail();
            return { data: session };
          },
          after: async (session, ctx) => {
            await ctx?.context.internalAdapter.updateUser(session.userId, {
              lastLoginAt: new Date(),
            });
          },
        },
      },
    },
    // The token endpoint would hand a browser its own Gateway JWT; JWTs are minted server-side only
    // (ADR-0006) with auth.api.getToken, which this does not affect. JWKS stays at /api/auth/jwks.
    disabledPaths: ["/token", ...ADMIN_PLUGIN_PATHS],
    plugins: [
      bannedUserGate,
      admin({ defaultRole: "user", adminRoles: ["admin"] }),
      jwt({
        jwks: {
          // EdDSA / Ed25519 is the plugin default; the Gateway pins it.
          keyPairConfig: { alg: "EdDSA", crv: "Ed25519" },
          rotationInterval: JWKS_ROTATION_INTERVAL,
          gracePeriod: JWKS_GRACE_PERIOD,
        },
        jwt: {
          issuer: config.origin,
          audience: config.jwtAudience,
          expirationTime: GATEWAY_JWT_EXPIRES_IN,
          // `role` is the admin plugin's user field. `jti` is not set by the plugin.
          definePayload: ({ user }) => ({
            role: user.role === "admin" ? "admin" : "user",
            jti: randomUUID(),
          }),
        },
        // Never copy the JWT into a response header: the browser must not see it.
        disableSettingJwtHeader: true,
      }),
      ...(config.testIdp
        ? [
            // Test identity provider (AUTHENTICATION_FLOW §8). Present only when loadAuthConfig
            // accepted AUTH_TEST_MODE, which it does only for APP_ENV local or test.
            genericOAuth({
              config: [
                {
                  providerId: TEST_PROVIDER_ID,
                  clientId: "test-client",
                  clientSecret: "test-secret",
                  discoveryUrl: `${config.testIdp.baseUrl}/.well-known/openid-configuration`,
                  scopes: ["openid", "email", "profile"],
                  pkce: true,
                },
              ],
            }),
          ]
        : []),
    ],
  });
}

/** Drops the provider's access, refresh and ID tokens (and their expiry) before they are stored. */
function withoutProviderTokens<T extends Record<string, unknown>>(account: T): T {
  return {
    ...account,
    accessToken: null,
    refreshToken: null,
    idToken: null,
    accessTokenExpiresAt: null,
    refreshTokenExpiresAt: null,
  };
}

export type Auth = ReturnType<typeof createAuth>;

const globalForAuth = globalThis as unknown as { __csAuth?: Auth };

/** The process-wide instance, built on first use so `next build` needs no environment. */
export function getAuth(): Auth {
  if (!globalForAuth.__csAuth) {
    const config = loadAuthConfig(process.env);
    globalForAuth.__csAuth = createAuth(config, {
      mongo: authMongoClient(config.mongo.uri),
      redis: connectAuthRedis(config.redis.url),
    });
  }
  return globalForAuth.__csAuth;
}
