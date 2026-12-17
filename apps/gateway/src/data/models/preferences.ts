import { Schema, type Connection, type Model } from "mongoose";

type Preferences = {
  userId: string;
  defaultLanguage: "auto" | "c" | "cpp" | "python" | "javascript";
  policy: "balanced" | "precision" | "recall";
  minSeverity: "low" | "medium" | "high" | "critical";
  rulePacks: string[];
  theme: "system" | "light" | "dark";
  saveCode: boolean;
  prBot: {
    minSeverity: "medium" | "high" | "critical";
    maxInlineComments: number;
  };
  createdAt: Date;
  updatedAt: Date;
};

const preferencesSchema = new Schema<Preferences>(
  {
    userId: { type: String, required: true },
    defaultLanguage: {
      type: String,
      enum: ["auto", "c", "cpp", "python", "javascript"],
      default: "auto",
    },
    policy: { type: String, enum: ["balanced", "precision", "recall"], default: "balanced" },
    minSeverity: {
      type: String,
      enum: ["low", "medium", "high", "critical"],
      default: "low",
    },
    rulePacks: {
      type: [String],
      default: ["c-core", "py-core", "js-core"],
      validate: { validator: (value: string[]) => value.length > 0 },
    },
    theme: { type: String, enum: ["system", "light", "dark"], default: "system" },
    saveCode: { type: Boolean, default: false },
    prBot: {
      minSeverity: { type: String, enum: ["medium", "high", "critical"], default: "medium" },
      maxInlineComments: { type: Number, min: 0, max: 50, default: 25 },
    },
  },
  { collection: "preferences", timestamps: true },
);

export function preferencesModel(connection: Connection): Model<Preferences> {
  return (
    (connection.models.Preferences as Model<Preferences> | undefined) ??
    connection.model<Preferences>("Preferences", preferencesSchema)
  );
}
