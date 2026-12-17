// Unit tests for the migration CLI helpers that need no database (DATA_MIGRATION §2, §9).
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { ConfigError } from "../../src/config/env.ts";
import { createMigrationFile, listMigrationFiles, MigrationError } from "../../src/data/migrate.ts";
import { loadMigrateConfig } from "../../src/data/migrateConfig.ts";
import { isMongoUnreachable } from "../../src/data/mongo.ts";
import { normalize } from "../../src/http/middleware/error.ts";

const URI = "mongodb://localhost:27017/?replicaSet=rs0";
const MIGRATE_URI = "mongodb://migrate.example:27017/?replicaSet=rs0";

describe("DATA_MIGRATION §2 migration files", () => {
  it("numbers new files after the last one, with a 4-digit sequence", () => {
    const dir = mkdtempSync(join(tmpdir(), "cs-mig-"));
    expect(createMigrationFile(dir, "first_one")).toMatch(/0001_first_one\.ts$/);
    expect(createMigrationFile(dir, "second")).toMatch(/0002_second\.ts$/);
    expect(listMigrationFiles(dir).map((f) => f.number)).toEqual([1, 2]);
    expect(readFileSync(join(dir, "0001_first_one.ts"), "utf8")).toContain(
      "export async function up",
    );
  });

  it("rejects bad names and duplicate numbers", () => {
    const dir = mkdtempSync(join(tmpdir(), "cs-mig-"));
    expect(() => createMigrationFile(dir, "Bad Name")).toThrow(MigrationError);
    writeFileSync(join(dir, "0001_a.ts"), "");
    writeFileSync(join(dir, "0001_b.ts"), "");
    expect(() => listMigrationFiles(dir)).toThrow(/share the number 1/);
  });

  it("ignores files that are not migrations and checksums the contents", () => {
    const dir = mkdtempSync(join(tmpdir(), "cs-mig-"));
    writeFileSync(join(dir, "README.md"), "x");
    writeFileSync(join(dir, "0001_a.ts"), "one");
    const before = listMigrationFiles(dir);
    writeFileSync(join(dir, "0001_a.ts"), "two");
    expect(before).toHaveLength(1);
    expect(listMigrationFiles(dir)[0]?.checksum).not.toBe(before[0]?.checksum);
  });
});

describe("DATABASE_SCHEMA §2 migration user", () => {
  it("prefers MONGODB_MIGRATE_URI", () => {
    const c = loadMigrateConfig({
      APP_ENV: "prod",
      MONGODB_MIGRATE_URI: MIGRATE_URI,
      MONGODB_URI: URI,
    });
    expect(c.uri).toBe(MIGRATE_URI);
    expect(c.dbName).toBe("codesentinel_prod");
  });

  it("local and test may fall back to MONGODB_URI; deployed environments may not", () => {
    expect(loadMigrateConfig({ MONGODB_URI: URI }).uri).toBe(URI);
    expect(loadMigrateConfig({ APP_ENV: "test", MONGODB_URI: URI }).dbName).toBe(
      "codesentinel_test",
    );
    for (const appEnv of ["preview", "staging", "prod"]) {
      expect(() => loadMigrateConfig({ APP_ENV: appEnv, MONGODB_URI: URI })).toThrow(ConfigError);
    }
  });

  it("MONGODB_DB is the database name, and a name in the URI is rejected without echoing it", () => {
    expect(loadMigrateConfig({ MONGODB_URI: URI, MONGODB_DB: "cs_x" }).dbName).toBe("cs_x");
    try {
      loadMigrateConfig({ MONGODB_URI: "mongodb://user:fake-pass-123@h:27017/appdb" });
      expect.unreachable("accepted");
    } catch (err) {
      expect((err as ConfigError).message).toContain("MONGODB_URI");
      expect((err as ConfigError).message).not.toContain("fake-pass-123");
    }
  });
});

describe("ERROR_HANDLING §4.1 Mongo errors", () => {
  it.each(["MongoServerSelectionError", "MongoNetworkError", "MongoNotConnectedError"])(
    "%s becomes DEPENDENCY_UNAVAILABLE (503, retryable) with the cause kept for the log",
    (name) => {
      const err = Object.assign(new Error("fake host unreachable"), { name });
      expect(isMongoUnreachable(err)).toBe(true);
      const normalized = normalize(err);
      expect(normalized.code).toBe("DEPENDENCY_UNAVAILABLE");
      expect(normalized.cause).toBe(err);
    },
  );

  it("other errors stay INTERNAL", () => {
    expect(normalize(new Error("x")).code).toBe("INTERNAL");
    expect(isMongoUnreachable("not an error")).toBe(false);
  });
});
