// `preferences`: one document per user, created lazily (DATABASE_SCHEMA §6.1, BUSINESS_LOGIC §7).
import { Schema, type Connection, type InferSchemaType } from "mongoose";

export const LANGUAGES = ["auto", "c", "cpp", "python", "javascript"] as const;
export const POLICIES = ["balanced", "precision", "recall"] as const;
export const SEVERITIES = ["low", "medium", "high", "critical"] as const;
export const PR_BOT_SEVERITIES = ["medium", "high", "critical"] as const;
export const THEMES = ["system", "light", "dark"] as const;
/** "All core packs" (ML_ARCHITECTURE, MODEL_SERVING §3): the default rule packs per language. */
export const CORE_RULE_PACKS = ["c-core", "py-core", "js-core"] as const;

export const preferencesSchema = new Schema(
  {
    userId: { type: String, required: true },
    defaultLanguage: { type: String, enum: LANGUAGES, default: "auto", required: true },
    policy: { type: String, enum: POLICIES, default: "balanced", required: true },
    minSeverity: { type: String, enum: SEVERITIES, default: "low", required: true },
    rulePacks: { type: [String], default: () => [...CORE_RULE_PACKS], required: true },
    theme: { type: String, enum: THEMES, default: "system", required: true },
    // NFR-PRIV-01 / ADR-0014: source code is stored only after an explicit opt-in.
    saveCode: { type: Boolean, default: false, required: true },
    prBot: {
      type: new Schema(
        {
          minSeverity: { type: String, enum: PR_BOT_SEVERITIES, default: "medium", required: true },
          maxInlineComments: { type: Number, min: 0, max: 50, default: 25, required: true },
        },
        { _id: false },
      ),
      default: () => ({}),
      required: true,
    },
  },
  { timestamps: true, collection: "preferences", autoIndex: false, autoCreate: false },
);

export type PreferencesDoc = InferSchemaType<typeof preferencesSchema>;

export const preferencesModel = (connection: Connection) =>
  connection.model("Preferences", preferencesSchema);
