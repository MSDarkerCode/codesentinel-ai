// `pnpm --filter gateway migrate | migrate:status | migrate:down | migrate:new <name>`
// (DATA_MIGRATION §9). Exit 0 on success, 1 on any failure; prints no connection strings.
import { fileURLToPath } from "node:url";
import { ConfigError } from "../config/env.ts";
import { createBootLogger } from "../lib/logger.ts";
import { loadMigrateConfig } from "./migrateConfig.ts";
import {
  createMigrationFile,
  migrateDown,
  migrateUp,
  migrationStatus,
  MigrationError,
} from "./migrate.ts";
import { connectMongo, dbOf } from "./mongo.ts";

const MIGRATIONS_DIR = fileURLToPath(new URL("../../migrations", import.meta.url));
const COMMANDS = ["up", "status", "down", "new"] as const;
type Command = (typeof COMMANDS)[number];

async function run(command: Command, arg: string | undefined): Promise<void> {
  const log = createBootLogger();
  if (command === "new") {
    if (!arg) throw new MigrationError("Usage: migrate:new <snake_case_name>");
    process.stdout.write(`${createMigrationFile(MIGRATIONS_DIR, arg)}\n`);
    return;
  }
  const config = loadMigrateConfig(process.env);
  if (command === "down" && (config.appEnv === "prod" || config.appEnv === "staging")) {
    throw new MigrationError("migrate:down is for local and test only (DATA_MIGRATION §8)");
  }
  const connection = await connectMongo({ uri: config.uri, dbName: config.dbName });
  try {
    const opts = { dir: MIGRATIONS_DIR, db: dbOf(connection), log, gitSha: config.gitSha };
    if (command === "up") {
      const applied = await migrateUp(opts);
      log.info({ applied }, applied.length ? "migrations_applied" : "migrations_up_to_date");
    } else if (command === "down") {
      const reverted = await migrateDown(opts);
      log.info({ reverted: reverted ?? null }, "migration_down_done");
    } else {
      for (const m of await migrationStatus(opts)) {
        process.stdout.write(`${m.state === "applied" ? "applied " : "pending "} ${m.name}\n`);
      }
    }
  } finally {
    await connection.close();
  }
}

const [command = "up", arg] = process.argv.slice(2);
if (!COMMANDS.includes(command as Command)) {
  process.stderr.write(`Unknown command "${command}". Use: ${COMMANDS.join(" | ")}\n`);
  process.exitCode = 1;
} else {
  run(command as Command, arg).catch((err: unknown) => {
    // Config and migration errors name the problem, never a value; anything else only its type.
    const known = err instanceof ConfigError || err instanceof MigrationError;
    process.stderr.write(
      `${known ? (err as Error).message : `Migration run failed (${(err as Error).name})`}\n`,
    );
    process.exitCode = 1;
  });
}
