// Identity indexes that Better Auth does not create (DATABASE_SCHEMA §5, DATABASE_INDEXING §2):
// TTL on `session.expiresAt` and `verification.expiresAt`, and the unique OAuth link
// `{ providerId, accountId }` on `account`. `createIndex` with the same definition is a no-op, so
// a re-run changes nothing (DATA_MIGRATION MG-4). A migration file may only use `import type`.
import type { Db } from "mongodb";

export const kind = "index";

export async function up({ db }: { db: Db }): Promise<void> {
  // expireAfterSeconds 0: the document goes once `expiresAt` has passed. Better Auth moves
  // `expiresAt` forward when it refreshes a session, so an active session is never removed.
  await db
    .collection("session")
    .createIndex({ expiresAt: 1 }, { name: "expiresAt_ttl", expireAfterSeconds: 0 });
  await db
    .collection("verification")
    .createIndex({ expiresAt: 1 }, { name: "expiresAt_ttl", expireAfterSeconds: 0 });
  // Fails, naming the index, when existing accounts already link one provider account twice.
  await db
    .collection("account")
    .createIndex({ providerId: 1, accountId: 1 }, { name: "provider_account_1", unique: true });
}

export async function down({ db }: { db: Db }): Promise<void> {
  await db.collection("session").dropIndex("expiresAt_ttl");
  await db.collection("verification").dropIndex("expiresAt_ttl");
  await db.collection("account").dropIndex("provider_account_1");
}
