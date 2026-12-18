// Router file for #1 and #2 (API_SPECIFICATION §4). Routes call one module function each (L-1).
import type { Config } from "../../../config/env.ts";
import type { Account } from "../../../modules/account/me.ts";
import { publicConfig } from "../../../modules/flags/publicConfig.ts";
import { respond } from "../../respond.ts";
import { defineRoute, type AnyRoute } from "../registry.ts";

export type MeDeps = { account: Account; config: Pick<Config, "flags" | "limits"> };

export const meRoutes = ({ account, config }: MeDeps): AnyRoute[] => [
  defineRoute({
    id: "me.get",
    method: "GET",
    path: "/me",
    auth: "user",
    rate: "read",
    handler: async (ctx) => respond.view(await account.getMe(ctx)),
  }),
  defineRoute({
    id: "config.get",
    method: "GET",
    path: "/config",
    auth: "optionalUser",
    rate: "read",
    handler: async () => respond.view(publicConfig(config)),
  }),
];
