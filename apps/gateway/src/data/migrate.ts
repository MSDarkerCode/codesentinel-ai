// Migration runner (DATA_MIGRATION §1–§2, §8). Files are `migrations/NNNN_name.ts`, applied in
// number order, each recorded once in `migrations` with a checksum of the file. A second runner
// waits on the `migrations_lock` document. Roll forward is the norm; `down` is for local/staging.
import { createHash, randomUUID } from "node:crypto";
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import type { Logger } from "../lib/logger.ts";
import type { Db } from "./mongo.ts";

export type MigrationKind = "schema" | "index" | "data" | "search";
export type MigrationCtx = { db: Db; log: Logger };
/** The shape of a migration file: `export const kind`, `export async function up`, optional `down`. */
export type Migration = {
  kind: MigrationKind;
  up: (ctx: MigrationCtx) => Promise<void>;
  down?: (ctx: MigrationCtx) => Promise<void>;
};

export type MigrationRecord = {
  name: string;
  appliedAt: Date;
  durationMs: number;
  checksum: string;
  gitSha: string;
};

type MigrationFile = { name: string; number: number; file: string; checksum: string };

export const MIGRATIONS_COLLECTION = "migrations";
export const LOCK_COLLECTION = "migrations_lock";
const LOCK_ID = "migrate";
const FILE_PATTERN = /^(\d{4})_([a-z][a-z0-9_]*)\.ts$/;
const KINDS: readonly MigrationKind[] = ["schema", "index", "data", "search"];

/** A lock is considered abandoned after this long (a run that died without releasing it). */
export const LOCK_TTL_MS = 10 * 60_000;
export const LOCK_WAIT_MS = 30_000;
const LOCK_POLL_MS = 250;

export class MigrationError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "MigrationError";
  }
}

export type RunOptions = {
  dir: string;
  /** Collection that records applied migrations. The Web keeps its own: `migrations_web`. */
  records?: string;
  db: Db;
  log: Logger;
  gitSha: string;
  now?: () => Date;
  lockWaitMs?: number;
};

export function listMigrationFiles(dir: string): MigrationFile[] {
  const files = readdirSync(dir)
    .filter((f) => FILE_PATTERN.test(f))
    .sort();
  const seen = new Set<number>();
  return files.map((f) => {
    const number = Number(FILE_PATTERN.exec(f)?.[1]);
    if (seen.has(number)) throw new MigrationError(`Two migrations share the number ${number}`);
    seen.add(number);
    const file = join(dir, f);
    const checksum = createHash("sha256").update(readFileSync(file)).digest("hex");
    return { name: f.replace(/\.ts$/, ""), number, file, checksum };
  });
}

async function load(file: MigrationFile): Promise<Migration> {
  const mod = (await import(pathToFileURL(file.file).href)) as Partial<Migration>;
  if (typeof mod.up !== "function" || !KINDS.includes(mod.kind as MigrationKind)) {
    throw new MigrationError(`${file.name} must export kind and up()`);
  }
  return mod as Migration;
}

async function appliedRecords(opts: RunOptions): Promise<MigrationRecord[]> {
  const records = opts.records ?? MIGRATIONS_COLLECTION;
  await opts.db.collection(records).createIndex({ name: 1 }, { unique: true, name: "name_1" });
  return opts.db
    .collection<MigrationRecord>(records)
    .find({}, { projection: { _id: 0 } })
    .sort({ name: 1 })
    .toArray();
}

/** Applied records must match the files on disk (DATA_MIGRATION §2: checksum, order). */
function verifyHistory(files: MigrationFile[], applied: MigrationRecord[]): MigrationFile[] {
  const byName = new Map(files.map((f) => [f.name, f]));
  for (const record of applied) {
    const file = byName.get(record.name);
    if (!file) throw new MigrationError(`Applied migration ${record.name} has no file`);
    if (file.checksum !== record.checksum) {
      throw new MigrationError(
        `Applied migration ${record.name} was changed; write a new migration instead`,
      );
    }
  }
  const done = new Set(applied.map((r) => r.name));
  const pending = files.filter((f) => !done.has(f.name));
  const lastApplied = applied.at(-1)?.name;
  if (lastApplied && pending.some((f) => f.name < lastApplied)) {
    throw new MigrationError("A pending migration is numbered below an applied one; renumber it");
  }
  return pending;
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Runs `fn` while holding the lock; waits up to `lockWaitMs` for another runner to finish. */
export async function withLock<T>(opts: RunOptions, fn: () => Promise<T>): Promise<T> {
  const now = opts.now ?? (() => new Date());
  const locks = opts.db.collection<{ _id: string; owner: string; lockedUntil: Date }>(
    LOCK_COLLECTION,
  );
  const owner = randomUUID();
  const deadline = Date.now() + (opts.lockWaitMs ?? LOCK_WAIT_MS);
  for (;;) {
    try {
      // Matches only a free or expired lock; against a held lock the upsert hits the duplicate _id.
      await locks.findOneAndUpdate(
        { _id: LOCK_ID, lockedUntil: { $lt: now() } },
        { $set: { owner, lockedUntil: new Date(now().getTime() + LOCK_TTL_MS) } },
        { upsert: true },
      );
      break;
    } catch (err) {
      if ((err as { code?: number }).code !== 11000) throw err;
      if (Date.now() >= deadline) throw new MigrationError("Another migration run holds the lock");
      await sleep(LOCK_POLL_MS);
    }
  }
  try {
    return await fn();
  } finally {
    await locks.updateOne({ _id: LOCK_ID, owner }, { $set: { lockedUntil: new Date(0) } });
  }
}

/** Applies pending migrations in order. Returns the names applied (empty on a repeat run). */
export async function migrateUp(opts: RunOptions): Promise<string[]> {
  return withLock(opts, async () => {
    const files = listMigrationFiles(opts.dir);
    const pending = verifyHistory(files, await appliedRecords(opts));
    const applied: string[] = [];
    for (const file of pending) {
      const migration = await load(file);
      const started = Date.now();
      opts.log.info({ migration: file.name, kind: migration.kind }, "migration_started");
      await migration.up({ db: opts.db, log: opts.log });
      await opts.db.collection<MigrationRecord>(opts.records ?? MIGRATIONS_COLLECTION).insertOne({
        name: file.name,
        appliedAt: (opts.now ?? (() => new Date()))(),
        durationMs: Date.now() - started,
        checksum: file.checksum,
        gitSha: opts.gitSha,
      });
      opts.log.info(
        { migration: file.name, durationMs: Date.now() - started },
        "migration_applied",
      );
      applied.push(file.name);
    }
    return applied;
  });
}

export type MigrationStatus = { name: string; state: "applied" | "pending"; appliedAt?: Date };

export async function migrationStatus(opts: RunOptions): Promise<MigrationStatus[]> {
  const files = listMigrationFiles(opts.dir);
  const applied = await appliedRecords(opts);
  const pending = new Set(verifyHistory(files, applied).map((f) => f.name));
  const appliedAt = new Map(applied.map((r) => [r.name, r.appliedAt]));
  return files.map((f) =>
    pending.has(f.name)
      ? { name: f.name, state: "pending" }
      : { name: f.name, state: "applied", appliedAt: appliedAt.get(f.name) },
  );
}

/** Reverts the most recently applied migration. Refuses when it has no `down`. */
export async function migrateDown(opts: RunOptions): Promise<string | undefined> {
  return withLock(opts, async () => {
    const files = listMigrationFiles(opts.dir);
    const applied = await appliedRecords(opts);
    verifyHistory(files, applied);
    const last = applied.at(-1);
    if (!last) return undefined;
    const file = files.find((f) => f.name === last.name);
    const migration = file ? await load(file) : undefined;
    if (!migration?.down)
      throw new MigrationError(`${last.name} has no down(); roll forward instead`);
    await migration.down({ db: opts.db, log: opts.log });
    await opts.db.collection(opts.records ?? MIGRATIONS_COLLECTION).deleteOne({ name: last.name });
    opts.log.info({ migration: last.name }, "migration_reverted");
    return last.name;
  });
}

const TEMPLATE = `import type { MigrationCtx, MigrationKind } from "../src/data/migrate.ts";

export const kind: MigrationKind = "schema";

export async function up({ db }: MigrationCtx): Promise<void> {
  void db;
}
`;

/** Creates the next numbered migration file and returns its path. */
export function createMigrationFile(dir: string, name: string): string {
  if (!/^[a-z][a-z0-9_]*$/.test(name)) {
    throw new MigrationError(
      "Use lowercase letters, digits and underscores, starting with a letter",
    );
  }
  const last = listMigrationFiles(dir).at(-1)?.number ?? 0;
  const file = join(dir, `${String(last + 1).padStart(4, "0")}_${name}.ts`);
  if (existsSync(file)) throw new MigrationError(`${file} already exists`);
  writeFileSync(file, TEMPLATE, { flag: "wx" });
  return file;
}
