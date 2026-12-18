// T-AUTH-003: the admin plugin is installed for its fields only. Every HTTP endpoint it exposes
// must be switched off (AUTHORIZATION_RULES AS-1, AZ-5), including ones a Better Auth upgrade adds.
import { admin } from "better-auth/plugins";
import { describe, expect, it } from "vitest";
import { ADMIN_PLUGIN_PATHS } from "../lib/auth";

describe("AS-1 / AZ-5 admin plugin endpoints", () => {
  const plugin = admin({ defaultRole: "user", adminRoles: ["admin"] });
  const exposed = Object.values(plugin.endpoints)
    .map((endpoint) => (endpoint as { path?: string }).path)
    .filter((path): path is string => typeof path === "string");

  it("finds the plugin's endpoints", () => {
    expect(exposed.length).toBeGreaterThan(10);
  });

  it("disables every endpoint the plugin exposes, so a new one fails here", () => {
    const disabled = new Set<string>(ADMIN_PLUGIN_PATHS);
    expect(exposed.filter((path) => !disabled.has(path))).toEqual([]);
  });

  it("lists no path the plugin does not have (the list stays honest)", () => {
    expect(ADMIN_PLUGIN_PATHS.filter((path) => !exposed.includes(path))).toEqual([]);
  });
});
