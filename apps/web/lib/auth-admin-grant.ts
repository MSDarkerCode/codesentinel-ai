// Grants and revokes the admin role by email (AUTHORIZATION_RULES AS-1, T-AUTH-006). The owner runs
// it outside the product: `pnpm --filter web admin:grant --email you@example.com`. It goes through
// Better Auth's own user update, so the role also reaches the cached sessions in Redis and shows in
// the next Gateway JWT (AUTHENTICATION §4.1). It never creates a user and never prints a secret.
import { parseArgs } from "node:util";
import type { Redis } from "ioredis";
import type { MongoClient } from "mongodb";
import { createAuth, type Auth } from "./auth.ts";
import { AuthConfigError, loadAuthConfig, type AppEnv } from "./auth-env.ts";
import { authMongoClient } from "./auth-mongo.ts";
import { connectAuthRedis } from "./auth-redis.ts";

export type Role = "admin" | "user";

export type SetRoleResult =
  | { ok: true; change: "granted" | "revoked" | "unchanged"; role: Role }
  | { ok: false; reason: "USER_NOT_FOUND" | "LAST_ADMIN" };

/** Environments that serve real users: the script asks for `--yes` before it writes to one. */
const DEPLOYED_ENVS: ReadonlySet<AppEnv> = new Set(["preview", "staging", "prod"]);

/**
 * Sets the role of an existing user. An unknown email is refused (the user must sign in once
 * first), and the last admin cannot be revoked (AS-3).
 */
export async function setUserRole(auth: Auth, email: string, role: Role): Promise<SetRoleResult> {
  const ctx = await auth.$context;
  const found = await ctx.internalAdapter.findUserByEmail(email);
  if (!found) return { ok: false, reason: "USER_NOT_FOUND" };
  // `role` is the admin plugin's field; the core user type does not list it.
  const stored = (found.user as { role?: unknown }).role;
  const current: Role = stored === "admin" ? "admin" : "user";
  if (current === role) return { ok: true, change: "unchanged", role };
  if (role === "user") {
    const admins = await ctx.adapter.count({
      model: "user",
      where: [{ field: "role", value: "admin" }],
    });
    if (admins <= 1) return { ok: false, reason: "LAST_ADMIN" };
  }
  await ctx.internalAdapter.updateUser(found.user.id, { role });
  return { ok: true, change: role === "admin" ? "granted" : "revoked", role };
}

const USAGE = [
  "Usage: pnpm --filter web admin:grant --email <address> [--revoke] [--yes]",
  "  --email   the user's email address (the user must have signed in once)",
  "  --revoke  remove the admin role instead of granting it",
  "  --yes     required when APP_ENV is preview, staging or prod",
  "Reads the same environment as the web app (apps/web/.env.local when present).",
].join("\n");

export type CliIo = { out: (line: string) => void; err: (line: string) => void };

export type CliDeps = {
  /** Builds the auth instance and the function that closes its connections. */
  connect: (env: Readonly<Record<string, string | undefined>>) => Promise<{
    auth: Auth;
    appEnv: AppEnv;
    dbName: string;
    close: () => Promise<void>;
  }>;
};

/** Real MongoDB and Redis from the environment, closed when the command ends. */
export const connectFromEnv: CliDeps["connect"] = async (env) => {
  const config = loadAuthConfig(env);
  const mongo: MongoClient = authMongoClient(config.mongo.uri);
  const redis: Redis = connectAuthRedis(config.redis.url);
  const auth = createAuth(config, { mongo, redis });
  return {
    auth,
    appEnv: config.appEnv,
    dbName: config.mongo.dbName,
    close: async () => {
      await mongo.close();
      redis.disconnect();
    },
  };
};

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** Exit codes: 0 done (or already so), 1 refused, 2 bad usage or configuration. */
export async function runAdminGrant(
  argv: readonly string[],
  env: Readonly<Record<string, string | undefined>>,
  io: CliIo,
  deps: CliDeps = { connect: connectFromEnv },
): Promise<number> {
  let values: { email?: string; revoke?: boolean; yes?: boolean; help?: boolean };
  try {
    ({ values } = parseArgs({
      args: [...argv],
      options: {
        email: { type: "string" },
        revoke: { type: "boolean" },
        yes: { type: "boolean" },
        help: { type: "boolean", short: "h" },
      },
      strict: true,
    }));
  } catch {
    io.err(USAGE);
    return 2;
  }
  if (values.help) {
    io.out(USAGE);
    return 0;
  }
  const email = values.email?.trim() ?? "";
  if (!EMAIL.test(email)) {
    io.err(`A valid --email is required.\n${USAGE}`);
    return 2;
  }
  const role: Role = values.revoke ? "user" : "admin";

  let session: Awaited<ReturnType<CliDeps["connect"]>>;
  try {
    session = await deps.connect(env);
  } catch (error) {
    // AuthConfigError lists variable names and reasons only; anything else is reported by name.
    io.err(
      error instanceof AuthConfigError
        ? error.message
        : `Could not connect: ${error instanceof Error ? error.name : "unknown error"}`,
    );
    return 2;
  }
  try {
    io.out(`Environment ${session.appEnv}, database ${session.dbName}`);
    if (DEPLOYED_ENVS.has(session.appEnv) && !values.yes) {
      io.err(`APP_ENV is ${session.appEnv}: run again with --yes to change a role here.`);
      return 2;
    }
    const result = await setUserRole(session.auth, email, role);
    if (!result.ok) {
      io.err(
        result.reason === "USER_NOT_FOUND"
          ? `No user with the email ${email}. The user must sign in once first.`
          : "Refused: this is the last admin (AUTHORIZATION_RULES AS-3). Grant another admin first.",
      );
      return 1;
    }
    io.out(
      result.change === "unchanged"
        ? `${email} already has the role ${result.role}. Nothing changed.`
        : `${email}: role ${result.change === "granted" ? "admin granted" : "admin revoked"}. ` +
            "It shows in the user's next Gateway JWT.",
    );
    return 0;
  } finally {
    await session.close();
  }
}
