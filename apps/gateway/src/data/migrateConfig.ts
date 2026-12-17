// Settings of the migration CLI (DATA_MIGRATION §3.1, DATABASE_SCHEMA §2). Migrations run as the
// separate `cs_migrate` user, so the deploy job passes MONGODB_MIGRATE_URI. Only local and test
// runs may fall back to MONGODB_URI, so a deployed environment never migrates with the runtime user.
import { z } from "zod";
import {
  APP_ENVS,
  ConfigError,
  defaultDbName,
  MongoDbNameSchema,
  MongoUriSchema,
  type AppEnv,
} from "../config/env.ts";

const MigrateEnvSchema = z.object({
  APP_ENV: z.enum(APP_ENVS).default("local"),
  MONGODB_MIGRATE_URI: MongoUriSchema.optional(),
  MONGODB_URI: MongoUriSchema.optional(),
  MONGODB_DB: MongoDbNameSchema.optional(),
  GIT_SHA: z
    .string()
    .regex(/^[0-9a-f]{7,40}$/)
    .optional(),
});

export type MigrateConfig = { appEnv: AppEnv; uri: string; dbName: string; gitSha: string };

const LOCAL_ENVS: ReadonlySet<AppEnv> = new Set(["local", "test"]);

export function loadMigrateConfig(env: NodeJS.ProcessEnv): MigrateConfig {
  const parsed = MigrateEnvSchema.safeParse(
    Object.fromEntries(Object.entries(env).filter(([, value]) => Boolean(value))),
  );
  if (!parsed.success) {
    throw new ConfigError(
      parsed.error.issues.map((i) => ({
        variable: i.path.map(String).join("."),
        issue: i.code === "custom" ? i.message : i.code,
      })),
    );
  }
  const e = parsed.data;
  const uri = e.MONGODB_MIGRATE_URI ?? (LOCAL_ENVS.has(e.APP_ENV) ? e.MONGODB_URI : undefined);
  if (!uri) throw new ConfigError([{ variable: "MONGODB_MIGRATE_URI", issue: "required" }]);
  return {
    appEnv: e.APP_ENV,
    uri,
    dbName: e.MONGODB_DB ?? defaultDbName(e.APP_ENV),
    gitSha: e.GIT_SHA ?? "0000000",
  };
}
