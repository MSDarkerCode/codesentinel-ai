// IT-GW-14, IT-GW-15, MG-4 (DATA_MIGRATION §8), DATABASE_INDEXING §6: migrations on a real MongoDB.
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import type { StartedMongoDBContainer } from "@testcontainers/mongodb";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import {
  LOCK_COLLECTION,
  MIGRATIONS_COLLECTION,
  MigrationError,
  migrateDown,
  migrateUp,
  migrationStatus,
  withLock,
  type MigrationRecord,
} from "../../src/data/migrate.ts";
import { preferencesModel } from "../../src/data/models/preferences.ts";
import { userLimitsModel } from "../../src/data/models/userLimits.ts";
import {
  mongoUri,
  openFreshDb,
  REAL_MIGRATIONS,
  runOptions,
  startMongo,
  tempMigrations,
  type TestDb,
} from "./helpers.ts";

let container: StartedMongoDBContainer;
let t: TestDb;

beforeAll(async () => {
  container = await startMongo();
});
afterAll(async () => {
  await container.stop();
});

async function fresh(): Promise<void> {
  if (t) await t.close();
  t = await openFreshDb(mongoUri(container));
}

const indexesOf = async (name: string) =>
  (await t.db.collection(name).listIndexes().toArray()).map((i) => ({
    name: i.name as string,
    key: i.key as Record<string, number>,
    unique: i.unique === true,
  }));

/** DATABASE_INDEXING §2 for the collections migration 0001 creates. */
const CATALOGUE: Record<string, { name: string; key: Record<string, number>; unique: boolean }[]> =
  {
    preferences: [
      { name: "_id_", key: { _id: 1 }, unique: false },
      { name: "userId_1", key: { userId: 1 }, unique: true },
    ],
    user_limits: [
      { name: "_id_", key: { _id: 1 }, unique: false },
      { name: "userId_1", key: { userId: 1 }, unique: true },
    ],
  };

const SLOW = (marker: string) => `
import type { MigrationCtx, MigrationKind } from "../src/data/migrate.ts";
export const kind: MigrationKind = "data";
export async function up({ db }: MigrationCtx): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 400));
  await db.collection("probe").insertOne({ marker: "${marker}" });
}
`;

describe("IT-GW-14 migrations from an empty database", () => {
  it("applies 0001, and a second run applies nothing and changes no record (MG-4)", async () => {
    await fresh();
    const opts = runOptions(t.db, REAL_MIGRATIONS);
    expect(await migrateUp(opts)).toEqual(["0001_base_collections"]);
    const first = await t.db
      .collection<MigrationRecord>(MIGRATIONS_COLLECTION)
      .find({}, { projection: { _id: 0 } })
      .toArray();
    expect(first).toHaveLength(1);
    expect(first[0]).toMatchObject({ name: "0001_base_collections", gitSha: "abcdef1" });
    expect(first[0]?.checksum).toMatch(/^[0-9a-f]{64}$/);

    expect(await migrateUp(opts)).toEqual([]);
    const second = await t.db
      .collection<MigrationRecord>(MIGRATIONS_COLLECTION)
      .find({}, { projection: { _id: 0 } })
      .toArray();
    expect(second).toEqual(first);
  });

  it("creates exactly the indexes in the DATABASE_INDEXING §2 catalogue", async () => {
    await fresh();
    await migrateUp(runOptions(t.db, REAL_MIGRATIONS));
    for (const [collection, expected] of Object.entries(CATALOGUE)) {
      expect(await indexesOf(collection)).toEqual(expected);
    }
  });

  it("keeps the unique name index on the migrations collection", async () => {
    await fresh();
    await migrateUp(runOptions(t.db, REAL_MIGRATIONS));
    expect(await indexesOf(MIGRATIONS_COLLECTION)).toContainEqual({
      name: "name_1",
      key: { name: 1 },
      unique: true,
    });
  });

  it("status lists applied and pending migrations", async () => {
    await fresh();
    const opts = runOptions(t.db, REAL_MIGRATIONS);
    expect((await migrationStatus(opts)).map((m) => m.state)).toEqual(["pending"]);
    await migrateUp(opts);
    expect((await migrationStatus(opts)).map((m) => m.state)).toEqual(["applied"]);
  });
});

describe("DATA_MIGRATION §2 checksum, order and failure", () => {
  it("fails the run when an applied file was changed", async () => {
    await fresh();
    const dir = tempMigrations();
    await migrateUp(runOptions(t.db, dir));
    writeFileSync(join(dir, "0001_base_collections.ts"), "// edited\n", { flag: "a" });
    await expect(migrateUp(runOptions(t.db, dir))).rejects.toThrow(/was changed/);
  });

  it("fails when an applied migration's file is gone", async () => {
    await fresh();
    const dir = tempMigrations();
    await migrateUp(runOptions(t.db, dir));
    await t.db.collection(MIGRATIONS_COLLECTION).insertOne({ name: "0002_ghost", checksum: "x" });
    await expect(migrateUp(runOptions(t.db, dir))).rejects.toThrow(/has no file/);
  });

  it("fails when a pending migration is numbered below an applied one", async () => {
    await fresh();
    const dir = tempMigrations({ "0003_late.ts": SLOW("late") });
    await migrateUp(runOptions(t.db, dir));
    writeFileSync(join(dir, "0002_early.ts"), SLOW("early"));
    await expect(migrateUp(runOptions(t.db, dir))).rejects.toThrow(/numbered below/);
  });

  it("applies migrations in number order", async () => {
    await fresh();
    const dir = tempMigrations({ "0003_c.ts": SLOW("c"), "0002_b.ts": SLOW("b") });
    expect(await migrateUp(runOptions(t.db, dir))).toEqual([
      "0001_base_collections",
      "0002_b",
      "0003_c",
    ]);
  });

  it("records nothing and releases the lock when a migration fails, so a retry works", async () => {
    await fresh();
    const dir = tempMigrations({
      "0002_boom.ts": `export const kind = "data";\nexport async function up() { throw new Error("boom"); }\n`,
    });
    await expect(migrateUp(runOptions(t.db, dir))).rejects.toThrow("boom");
    const names = (await t.db.collection(MIGRATIONS_COLLECTION).find().toArray()).map(
      (r) => r.name,
    );
    expect(names).toEqual(["0001_base_collections"]);
    // The lock is free again: a corrected migration with the same number now applies.
    const fixed = tempMigrations({
      "0002_ok.ts": `export const kind = "data";\nexport async function up() {}\n`,
    });
    expect(await migrateUp(runOptions(t.db, fixed, { lockWaitMs: 300 }))).toEqual(["0002_ok"]);
  });

  it("T-DB-004 keeps the records of another service in its own collection and leaves the Gateway's untouched", async () => {
    await fresh();
    const dir = mkdtempSync(join(tmpdir(), "cs-web-migrations-"));
    writeFileSync(
      join(dir, "0001_web_one.ts"),
      `export const kind = "index";\nexport async function up() {}\nexport async function down() {}\n`,
    );
    const web = { ...runOptions(t.db, dir), records: "migrations_web" };
    expect(await migrateUp(web)).toEqual(["0001_web_one"]);
    expect(await migrateUp(web)).toEqual([]);
    expect(await t.db.collection("migrations_web").countDocuments()).toBe(1);
    expect(await t.db.collection(MIGRATIONS_COLLECTION).countDocuments()).toBe(0);
    expect(await migrationStatus(web)).toEqual([
      expect.objectContaining({ name: "0001_web_one", state: "applied" }),
    ]);
    expect(await migrateDown(web)).toBe("0001_web_one");
    expect(await t.db.collection("migrations_web").countDocuments()).toBe(0);
    // The Gateway's own history is separate: its 0001 still applies on the same database.
    expect(await migrateUp(runOptions(t.db, REAL_MIGRATIONS))).toEqual(["0001_base_collections"]);
  });

  it("rejects a file that does not export kind and up()", async () => {
    await fresh();
    const dir = tempMigrations({ "0002_bad.ts": "export const x = 1;\n" });
    await expect(migrateUp(runOptions(t.db, dir))).rejects.toThrow(MigrationError);
  });
});

describe("DATA_MIGRATION §2 lock", () => {
  it("runs a migration once when two runners start together", async () => {
    await fresh();
    const dir = tempMigrations({ "0002_slow.ts": SLOW("once") });
    const [a, b] = await Promise.all([
      migrateUp(runOptions(t.db, dir)),
      migrateUp(runOptions(t.db, dir)),
    ]);
    expect([...a, ...b].filter((n) => n === "0002_slow")).toHaveLength(1);
    expect(await t.db.collection("probe").countDocuments({ marker: "once" })).toBe(1);
  });

  it("gives up with a clear error while another run holds the lock", async () => {
    await fresh();
    await t.db.collection(LOCK_COLLECTION).insertOne({
      _id: "migrate" as never,
      owner: "other",
      lockedUntil: new Date(Date.now() + 60_000),
    });
    await expect(
      withLock(runOptions(t.db, REAL_MIGRATIONS, { lockWaitMs: 300 }), async () => undefined),
    ).rejects.toThrow(/holds the lock/);
  });

  it("takes over a lock that expired", async () => {
    await fresh();
    await t.db.collection(LOCK_COLLECTION).insertOne({
      _id: "migrate" as never,
      owner: "dead",
      lockedUntil: new Date(Date.now() - 1_000),
    });
    expect(await migrateUp(runOptions(t.db, REAL_MIGRATIONS))).toEqual(["0001_base_collections"]);
  });
});

describe("DATA_MIGRATION §8 down (local and test)", () => {
  it("reverts the last migration and can apply it again", async () => {
    await fresh();
    const opts = runOptions(t.db, REAL_MIGRATIONS);
    await migrateUp(opts);
    expect(await migrateDown(opts)).toBe("0001_base_collections");
    expect(await t.db.listCollections({ name: "preferences" }).toArray()).toHaveLength(0);
    expect(await migrateUp(opts)).toEqual(["0001_base_collections"]);
  });

  it("does nothing on an empty history", async () => {
    await fresh();
    expect(await migrateDown(runOptions(t.db, REAL_MIGRATIONS))).toBeUndefined();
  });

  it("refuses a migration without down()", async () => {
    await fresh();
    const dir = tempMigrations({
      "0002_nodown.ts": `export const kind = "data";\nexport async function up() {}\n`,
    });
    await migrateUp(runOptions(t.db, dir));
    await expect(migrateDown(runOptions(t.db, dir))).rejects.toThrow(/no down/);
  });
});

describe("DATABASE_SCHEMA §6.1–6.2 validators and models", () => {
  it("validators reject malformed documents (DATABASE_SCHEMA §4 enums)", async () => {
    await fresh();
    await migrateUp(runOptions(t.db, REAL_MIGRATIONS));
    await expect(
      t.db.collection("preferences").insertOne({ userId: "usr_fake_1", policy: "nonsense" }),
    ).rejects.toMatchObject({ code: 121 });
    await expect(
      t.db.collection("user_limits").insertOne({ userId: "usr_fake_1", dailyQuota: -1 }),
    ).rejects.toMatchObject({ code: 121 });
  });

  it("models fill the documented defaults and satisfy the validators", async () => {
    await fresh();
    await migrateUp(runOptions(t.db, REAL_MIGRATIONS));
    const prefs = await preferencesModel(t.connection).create({ userId: "usr_fake_1" });
    expect(prefs.toObject()).toMatchObject({
      defaultLanguage: "auto",
      policy: "balanced",
      minSeverity: "low",
      theme: "system",
      saveCode: false,
      rulePacks: ["c-core", "py-core", "js-core"],
      prBot: { minSeverity: "medium", maxInlineComments: 25 },
    });
    const limits = await userLimitsModel(t.connection).create({ userId: "usr_fake_1" });
    expect(limits.toObject()).toMatchObject({ dailyQuota: 100, disabled: false });
    expect(limits.toObject()).not.toHaveProperty("createdAt");
  });

  it("one document per user: a second row for the same userId is rejected", async () => {
    await fresh();
    await migrateUp(runOptions(t.db, REAL_MIGRATIONS));
    const prefs = preferencesModel(t.connection);
    await prefs.create({ userId: "usr_fake_2" });
    await expect(prefs.create({ userId: "usr_fake_2" })).rejects.toMatchObject({ code: 11000 });
  });

  it("IT-GW-15 Q1 preferences.get is served by userId_1, not a collection scan", async () => {
    await fresh();
    await migrateUp(runOptions(t.db, REAL_MIGRATIONS));
    const prefs = preferencesModel(t.connection);
    await prefs.insertMany(Array.from({ length: 300 }, (_, i) => ({ userId: `usr_fake_${i}` })));
    const plan = await t.db
      .collection("preferences")
      .find({ userId: "usr_fake_7" })
      .explain("executionStats");
    const text = JSON.stringify(plan);
    expect(text).toContain("IXSCAN");
    expect(text).not.toContain("COLLSCAN");
    expect(plan.executionStats?.totalDocsExamined).toBeLessThanOrEqual(1);
  });
});
