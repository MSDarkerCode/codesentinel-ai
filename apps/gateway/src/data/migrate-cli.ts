// `pnpm --filter gateway migrate | migrate:status | migrate:down | migrate:new <name>`
// (DATA_MIGRATION §9). Exit 0 on success, 1 on any failure; prints no connection strings.
// The Web runs its own migrations through this runner: `--dir <path> --records migrations_web`.
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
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
/** The Gateway's own collection, or `migrations_` plus one lowercase word (the Web's `migrations_web`). */
const RECORDS_PATTERN = /^migrations(_[a-z]{2,16})?$/;

type Target = { dir: string; records: string | undefined };

async function run(command: Command, arg: string | undefined, target: Target): Promise<void> {
  const log = createBootLogger();
  if (command === "new") {
    if (target.records) throw new MigrationError("migrate:new creates Gateway migrations only");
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
    const opts = {
      dir: target.dir,
      records: target.records,
      db: dbOf(connection),
      log,
      gitSha: config.gitSha,
    };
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

function parseTarget(args: string[]): { positionals: string[]; target: Target } {
  const { values, positionals } = parseArgs({
    args,
    allowPositionals: true,
    options: { dir: { type: "string" }, records: { type: "string" } },
  });
  if (values.records !== undefined && !RECORDS_PATTERN.test(values.records)) {
    throw new MigrationError("--records must be migrations or migrations_<service>");
  }
  if ((values.dir === undefined) !== (values.records === undefined)) {
    throw new MigrationError("Use --dir and --records together, or neither");
  }
  const dir = values.dir === undefined ? MIGRATIONS_DIR : resolve(process.cwd(), values.dir);
  return { positionals, target: { dir, records: values.records } };
}

try {
  const { positionals, target } = parseTarget(process.argv.slice(2));
  const [command = "up", arg] = positionals;
  if (!COMMANDS.includes(command as Command)) {
    process.stderr.write(`Unknown command "${command}". Use: ${COMMANDS.join(" | ")}\n`);
    process.exitCode = 1;
  } else {
    await run(command as Command, arg, target);
  }
} catch (err: unknown) {
  // Config and migration errors name the problem, never a value; anything else only its type.
  const known = err instanceof ConfigError || err instanceof MigrationError;
  process.stderr.write(
    `${known ? (err as Error).message : `Migration run failed (${(err as Error).name})`}\n`,
  );
  process.exitCode = 1;
}
