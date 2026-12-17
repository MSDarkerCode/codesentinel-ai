// `preferences` and `user_limits` with validators and unique `userId_1` indexes
// (DATA_MIGRATION §7, DATABASE_SCHEMA §6.1–6.2, DATABASE_INDEXING §2). Safe to run twice.
import type { MigrationCtx, MigrationKind } from "../src/data/migrate.ts";
import type { Db } from "../src/data/mongo.ts";

export const kind: MigrationKind = "schema";

const LANGUAGES = ["auto", "c", "cpp", "python", "javascript"];
const POLICIES = ["balanced", "precision", "recall"];
const SEVERITIES = ["low", "medium", "high", "critical"];

const preferencesValidator = {
  $jsonSchema: {
    bsonType: "object",
    required: [
      ...["userId", "defaultLanguage", "policy", "minSeverity", "rulePacks", "theme"],
      ...["saveCode", "prBot", "createdAt", "updatedAt"],
    ],
    properties: {
      userId: { bsonType: "string", minLength: 1 },
      defaultLanguage: { enum: LANGUAGES },
      policy: { enum: POLICIES },
      minSeverity: { enum: SEVERITIES },
      rulePacks: { bsonType: "array", minItems: 1, items: { bsonType: "string" } },
      theme: { enum: ["system", "light", "dark"] },
      saveCode: { bsonType: "bool" },
      prBot: {
        bsonType: "object",
        required: ["minSeverity", "maxInlineComments"],
        properties: {
          minSeverity: { enum: ["medium", "high", "critical"] },
          maxInlineComments: { bsonType: ["int", "long", "double"], minimum: 0, maximum: 50 },
        },
      },
      createdAt: { bsonType: "date" },
      updatedAt: { bsonType: "date" },
    },
  },
};

const userLimitsValidator = {
  $jsonSchema: {
    bsonType: "object",
    required: ["userId", "dailyQuota", "disabled", "updatedAt"],
    properties: {
      userId: { bsonType: "string", minLength: 1 },
      dailyQuota: { bsonType: ["int", "long", "double"], minimum: 0 },
      disabled: { bsonType: "bool" },
      disabledReason: { bsonType: "string" },
      updatedBy: { bsonType: "string" },
      updatedAt: { bsonType: "date" },
    },
  },
};

/** Creates the collection with its validator, or updates the validator when it already exists. */
async function ensureCollection(db: Db, name: string, validator: object): Promise<void> {
  const options = { validator, validationLevel: "moderate", validationAction: "error" } as const;
  const exists = (await db.listCollections({ name }, { nameOnly: true }).toArray()).length > 0;
  if (exists) await db.command({ collMod: name, ...options });
  else await db.createCollection(name, options);
}

export async function up({ db }: MigrationCtx): Promise<void> {
  await ensureCollection(db, "preferences", preferencesValidator);
  await db.collection("preferences").createIndex({ userId: 1 }, { unique: true, name: "userId_1" });
  await ensureCollection(db, "user_limits", userLimitsValidator);
  await db.collection("user_limits").createIndex({ userId: 1 }, { unique: true, name: "userId_1" });
}

/** Local and test only (DATA_MIGRATION §8): drops both collections and their data. */
export async function down({ db }: MigrationCtx): Promise<void> {
  await db.collection("preferences").drop();
  await db.collection("user_limits").drop();
}
