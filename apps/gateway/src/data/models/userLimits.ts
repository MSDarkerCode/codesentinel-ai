// `user_limits`: per-user quota and the admin disable flag (DATABASE_SCHEMA §6.2, FR-ADM-03).
import { Schema, type Connection, type InferSchemaType } from "mongoose";

export const DEFAULT_DAILY_QUOTA = 100;

export const userLimitsSchema = new Schema(
  {
    userId: { type: String, required: true },
    dailyQuota: { type: Number, min: 0, default: DEFAULT_DAILY_QUOTA, required: true },
    disabled: { type: Boolean, default: false, required: true },
    disabledReason: { type: String, maxlength: 500 },
    updatedBy: { type: String },
  },
  // The schema documents `updatedAt` only: a limits row is created by an admin action or a default.
  {
    timestamps: { createdAt: false, updatedAt: true },
    collection: "user_limits",
    autoIndex: false,
    autoCreate: false,
  },
);

export type UserLimitsDoc = InferSchemaType<typeof userLimitsSchema>;

export const userLimitsModel = (connection: Connection) =>
  connection.model("UserLimits", userLimitsSchema);
