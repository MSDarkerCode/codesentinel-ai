// Read-only access to Better Auth's `user` collection, which the Web writes (DATABASE_USERS: the
// Gateway role may only `find` it). Only the fields GET /me shows are read.
import { Types } from "mongoose";
import type { Db } from "./mongo.ts";

export type UserProfile = { name: string; email: string; image: string | null };
export type UsersReader = { findProfile: (userId: string) => Promise<UserProfile | null> };

/** Better Auth's MongoDB adapter stores the ID as an ObjectId; the JWT carries its hex string. */
const idFilter = (userId: string) =>
  Types.ObjectId.isValid(userId) && /^[0-9a-f]{24}$/i.test(userId)
    ? { $or: [{ _id: new Types.ObjectId(userId) }, { _id: userId as unknown as Types.ObjectId }] }
    : { _id: userId as unknown as Types.ObjectId };

export function createUsersReader(db: Db): UsersReader {
  const users = db.collection("user");
  return {
    findProfile: async (userId) => {
      const doc = await users.findOne(idFilter(userId), {
        projection: { name: 1, email: 1, image: 1 },
      });
      if (!doc) return null;
      return {
        name: String(doc.name ?? ""),
        email: String(doc.email ?? ""),
        image: typeof doc.image === "string" && doc.image !== "" ? doc.image : null,
      };
    },
  };
}
