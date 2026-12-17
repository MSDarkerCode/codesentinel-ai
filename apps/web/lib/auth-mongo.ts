// MongoDB connection for the identity collections (DATABASE_SCHEMA §5). One client per process,
// kept on globalThis so Next.js dev reloads do not open a new pool each time.
import { MongoClient, type Db } from "mongodb";

const globalForMongo = globalThis as unknown as { __csAuthMongo?: Map<string, MongoClient> };

export function authMongoClient(uri: string): MongoClient {
  const clients = (globalForMongo.__csAuthMongo ??= new Map());
  let client = clients.get(uri);
  if (!client) {
    client = new MongoClient(uri, { serverSelectionTimeoutMS: 10_000 });
    clients.set(uri, client);
  }
  return client;
}

export const authDb = (client: MongoClient, dbName: string): Db => client.db(dbName);
