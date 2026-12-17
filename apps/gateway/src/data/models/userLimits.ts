import { Schema, type Connection, type Model } from "mongoose";

type UserLimits = {
  userId: string;
  dailyQuota: number;
  disabled: boolean;
  disabledReason?: string;
  updatedBy?: string;
  updatedAt: Date;
};

const userLimitsSchema = new Schema<UserLimits>(
  {
    userId: { type: String, required: true },
    dailyQuota: { type: Number, min: 0, default: 100 },
    disabled: { type: Boolean, default: false },
    disabledReason: { type: String },
    updatedBy: { type: String },
  },
  { collection: "user_limits", timestamps: { createdAt: false, updatedAt: true } },
);

export function userLimitsModel(connection: Connection): Model<UserLimits> {
  return (
    (connection.models.UserLimits as Model<UserLimits> | undefined) ??
    connection.model<UserLimits>("UserLimits", userLimitsSchema)
  );
}
