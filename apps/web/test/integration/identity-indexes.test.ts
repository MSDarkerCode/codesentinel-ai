// T-DB-004 on a real MongoDB: the Web migration creates the identity indexes (DATABASE_SCHEMA §5,
// DATABASE_INDEXING §2), is idempotent (DATA_MIGRATION MG-4), keeps its own record collection
// `migrations_web`, and a duplicate OAuth account link is rejected.
import { execFile } from "node:child_process";
import path from "node:path";
import { promisify } from "node:util";
import { MongoDBContainer, type StartedMongoDBContainer } from "@testcontainers/mongodb";
import type { Db, MongoClient } from "mongodb";
import { MongoClient as Client } from "mongodb";
import type { StartedTestContainer } from "testcontainers";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import type { StubIdentity } from "../support/oidc-stub";
import { MONGO_IMAGE, signIn, startHarness, startRedis } from "./helpers";

const run = promisify(execFile);
/** execFile wants ProcessEnv, which requires NODE_ENV; these children need none. */
const env = (vars: Record<string, string | undefined>) => vars as NodeJS.ProcessEnv;
const WEB_DIR = path.resolve(import.meta.dirname, "../..");
const CLI = path.resolve(WEB_DIR, "../gateway/src/data/migrate-cli.ts");

let mongoC: StartedMongoDBContainer;
let redisC: StartedTestContainer;
let client: MongoClient;
let counter = 0;

beforeAll(async () => {
  [mongoC, redisC] = await Promise.all([new MongoDBContainer(MONGO_IMAGE).start(), startRedis()]);
  client = new Client(uri(), { directConnection: true });
  await client.connect();
});
afterAll(async () => {
  await client?.close();
  await Promise.all([mongoC?.stop(), redisC?.stop()]);
});

function uri(): string {
  return `mongodb://${mongoC.getHost()}:${mongoC.getMappedPort(27017)}/?directConnection=true`;
}

/** A fresh database name per test, dropped at the end of the test. */
const freshDb = (): { name: string; db: Db } => {
  const name = `idx_it_${process.pid}_${++counter}`;
  return { name, db: client.db(name) };
};

/** The real command (`pnpm --filter web migrate`, without the .env.local file), pointed at `name`. */
async function migrate(name: string, command: "up" | "status" | "down" = "up") {
  try {
    const { stdout, stderr } = await run(
      process.execPath,
      [CLI, command, "--dir", "migrations", "--records", "migrations_web"],
      {
        cwd: WEB_DIR,
        env: env({ PATH: process.env.PATH, APP_ENV: "test", MONGODB_URI: uri(), MONGODB_DB: name }),
      },
    );
    return { code: 0, stdout, stderr };
  } catch (error) {
    const e = error as { code: number; stdout: string; stderr: string };
    return { code: e.code, stdout: e.stdout, stderr: e.stderr };
  }
}

type Idx = {
  name?: string;
  key: Record<string, number>;
  unique?: boolean;
  expireAfterSeconds?: number;
};
const indexes = async (db: Db, collection: string): Promise<Idx[]> =>
  (await db.collection(collection).indexes()) as Idx[];
const byName = (list: Idx[], name: string) => list.find((i) => i.name === name);

const account = (accountId: string, providerId = "google") => ({
  providerId,
  accountId,
  userId: "u1",
  createdAt: new Date(),
  updatedAt: new Date(),
});

describe("T-DB-004 identity indexes", () => {
  it("creates the TTL indexes and the unique OAuth link, and records 0001 in migrations_web only", async () => {
    const { name, db } = freshDb();
    const result = await migrate(name);
    expect(result.code).toBe(0);

    for (const collection of ["session", "verification"]) {
      expect(byName(await indexes(db, collection), "expiresAt_ttl")).toMatchObject({
        key: { expiresAt: 1 },
        expireAfterSeconds: 0,
      });
    }
    expect(byName(await indexes(db, "account"), "provider_account_1")).toMatchObject({
      key: { providerId: 1, accountId: 1 },
      unique: true,
    });

    const records = await db.collection("migrations_web").find().toArray();
    expect(records.map((r) => r.name)).toEqual(["0001_identity_indexes"]);
    const collections = (await db.listCollections().toArray()).map((c) => c.name);
    expect(collections).not.toContain("migrations");
    await db.dropDatabase();
  });

  it("MG-4 is idempotent: a second run changes nothing", async () => {
    const { name, db } = freshDb();
    await migrate(name);
    const before = {
      records: await db.collection("migrations_web").find().toArray(),
      session: await indexes(db, "session"),
      verification: await indexes(db, "verification"),
      account: await indexes(db, "account"),
    };
    const again = await migrate(name);
    expect(again.code).toBe(0);
    expect(again.stderr + again.stdout).toContain("migrations_up_to_date");
    expect({
      records: await db.collection("migrations_web").find().toArray(),
      session: await indexes(db, "session"),
      verification: await indexes(db, "verification"),
      account: await indexes(db, "account"),
    }).toEqual(before);
    expect((await migrate(name, "status")).stdout).toContain("applied  0001_identity_indexes");
    await db.dropDatabase();
  });

  it("rejects a duplicate account link and accepts a different account or provider", async () => {
    const { name, db } = freshDb();
    await migrate(name);
    const accounts = db.collection("account");
    await accounts.insertOne(account("google-sub-1"));
    await expect(accounts.insertOne(account("google-sub-1"))).rejects.toMatchObject({
      code: 11000,
    });
    await accounts.insertOne(account("google-sub-2"));
    await accounts.insertOne(account("google-sub-1", "test-idp"));
    expect(await accounts.countDocuments()).toBe(3);
    await db.dropDatabase();
  });

  it("fails without a record when accounts already link one provider account twice, and succeeds once fixed", async () => {
    const { name, db } = freshDb();
    await db.collection("account").insertMany([account("dup"), account("dup")]);
    const failed = await migrate(name);
    expect(failed.code).toBe(1);
    expect(failed.stderr).toContain("Migration run failed");
    expect(await db.collection("migrations_web").countDocuments()).toBe(0);

    await db.collection("account").deleteOne({ accountId: "dup" });
    expect((await migrate(name)).code).toBe(0);
    expect(await db.collection("migrations_web").countDocuments()).toBe(1);
    await db.dropDatabase();
  });

  it("down removes the three indexes and the record, and up restores them", async () => {
    const { name, db } = freshDb();
    await migrate(name);
    expect((await migrate(name, "down")).code).toBe(0);
    expect(byName(await indexes(db, "session"), "expiresAt_ttl")).toBeUndefined();
    expect(byName(await indexes(db, "verification"), "expiresAt_ttl")).toBeUndefined();
    expect(byName(await indexes(db, "account"), "provider_account_1")).toBeUndefined();
    expect(await db.collection("migrations_web").countDocuments()).toBe(0);
    expect((await migrate(name)).code).toBe(0);
    expect(byName(await indexes(db, "account"), "provider_account_1")).toBeDefined();
    await db.dropDatabase();
  });

  it("refuses a records name that is not migrations or migrations_<service>", async () => {
    const { stderr } = await run(
      process.execPath,
      [CLI, "up", "--dir", "migrations", "--records", "users"],
      {
        cwd: WEB_DIR,
        env: env({ PATH: process.env.PATH }),
      },
    ).catch((e: { stderr: string }) => ({ stderr: e.stderr }));
    expect(stderr).toContain("--records must be migrations or migrations_<service>");
  });

  it("Better Auth sign-in still works on the migrated database and links the Google account once", async () => {
    const h = await startHarness(mongoC, redisC);
    try {
      expect((await migrate(h.dbName)).code).toBe(0);
      const ada: StubIdentity = {
        sub: "g-ada",
        email: "ada@example.com",
        email_verified: true,
        name: "Ada Lovelace",
      };
      expect((await signIn(h, ada)).location).toContain("/dashboard");
      expect((await signIn(h, ada)).location).toContain("/dashboard");
      const db = h.mongo.db(h.dbName);
      expect(await db.collection("account").countDocuments({ accountId: "g-ada" })).toBe(1);
      expect(byName(await indexes(db, "session"), "expiresAt_ttl")).toBeDefined();
    } finally {
      await h.close();
    }
  });
});
