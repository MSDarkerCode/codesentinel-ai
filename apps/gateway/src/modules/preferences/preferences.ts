// Preferences (DATABASE_SCHEMA §6.1, BUSINESS_LOGIC §7): one document per user, created with the
// documented defaults on the first read (FR-PREF-01).
import type { Model } from "mongoose";
import type { PreferencesDoc } from "../../data/models/preferences.ts";
import { AppError } from "../../lib/errors.ts";
import type { Ctx } from "../../lib/ctx.ts";

/** The `Preferences` schema of gateway.yaml: no storage fields. */
export type PreferencesView = {
  defaultLanguage: PreferencesDoc["defaultLanguage"];
  policy: PreferencesDoc["policy"];
  minSeverity: PreferencesDoc["minSeverity"];
  rulePacks: string[];
  theme: PreferencesDoc["theme"];
  saveCode: boolean;
  prBot: { minSeverity: PreferencesDoc["prBot"]["minSeverity"]; maxInlineComments: number };
};

export function toView(doc: PreferencesDoc): PreferencesView {
  return {
    defaultLanguage: doc.defaultLanguage,
    policy: doc.policy,
    minSeverity: doc.minSeverity,
    rulePacks: [...doc.rulePacks],
    theme: doc.theme,
    saveCode: doc.saveCode,
    prBot: {
      minSeverity: doc.prBot.minSeverity,
      maxInlineComments: doc.prBot.maxInlineComments,
    },
  };
}

export type Preferences = { getOrCreate: (ctx: Ctx) => Promise<PreferencesView> };

export function createPreferences(model: Model<PreferencesDoc>): Preferences {
  return {
    getOrCreate: async (ctx) => {
      if (!ctx.user) throw new AppError("UNAUTHENTICATED");
      const userId = ctx.user.id;
      // One atomic upsert. Two first requests at once cannot create two documents: the unique
      // `userId` index makes MongoDB retry the loser as a plain read (checked by the 10-calls test).
      const doc = await model
        .findOneAndUpdate(
          { userId },
          { $setOnInsert: { userId } },
          { upsert: true, returnDocument: "after", setDefaultsOnInsert: true },
        )
        .lean();
      return toView(doc as PreferencesDoc);
    },
  };
}
