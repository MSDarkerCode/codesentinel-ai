// SYSTEM_DESIGN §10 feature flags and the public limits (ENVIRONMENT_CONFIGURATION §3).
import { describe, expect, it } from "vitest";
import { ConfigError, loadConfig } from "../../src/config/env.ts";
import { DEFAULT_FLAGS, FLAG_NAMES, parseFlags } from "../../src/config/flags.ts";
import { publicConfig } from "../../src/modules/flags/publicConfig.ts";

const BASE = {
  PUBLIC_WEB_URL: "http://localhost:3000",
  MONGODB_URI: "mongodb://localhost:27017/?replicaSet=rs0",
  REDIS_URL: "redis://localhost:6379",
};
const AT = new Date("2027-01-20T09:00:00.000Z");

const issues = (env: Record<string, string>) => {
  try {
    loadConfig({ ...BASE, ...env }, AT);
  } catch (err) {
    if (err instanceof ConfigError) return err.issues;
    throw err;
  }
  throw new Error("configuration was accepted");
};

describe("SYSTEM_DESIGN §10 FLAGS", () => {
  it("has the documented defaults", () => {
    expect(DEFAULT_FLAGS).toEqual({
      uploads: true,
      repoScan: true,
      prBot: false,
      mlExplain: true,
      semanticSearch: false,
      llmFix: false,
      guestMode: true,
      maintenance: false,
      statusBanner: false,
    });
    expect(Object.keys(DEFAULT_FLAGS)).toEqual([...FLAG_NAMES]);
  });

  it("keeps the defaults when FLAGS is unset or empty", () => {
    expect(loadConfig(BASE, AT).flags).toEqual(DEFAULT_FLAGS);
    expect(loadConfig({ ...BASE, FLAGS: "" }, AT).flags).toEqual(DEFAULT_FLAGS);
  });

  it("overrides single flags and ignores spaces", () => {
    const flags = loadConfig(
      { ...BASE, FLAGS: " prBot=on , guestMode=off,statusBanner=on" },
      AT,
    ).flags;
    expect(flags).toEqual({ ...DEFAULT_FLAGS, prBot: true, guestMode: false, statusBanner: true });
  });

  it("the last entry wins when a flag is repeated", () => {
    expect(parseFlags("prBot=on,prBot=off")).toMatchObject({ ok: true, flags: { prBot: false } });
  });

  it.each([
    ["prbot=on", "flags_unknown_name"],
    ["nope=on", "flags_unknown_name"],
    ["prBot=yes", "flags_value_not_on_off"],
    ["prBot=ON", "flags_value_not_on_off"],
    ["prBot", "flags_malformed"],
    ["prBot=on=off", "flags_malformed"],
    ["=on", "flags_unknown_name"],
  ])("refuses %j", (raw, issue) => {
    expect(parseFlags(raw)).toEqual({ ok: false, issue });
  });

  it("refuses to boot on a bad FLAGS value and names the variable, not the value", () => {
    const found = issues({ FLAGS: "prBot=maybe-secret-looking" });
    expect(found).toEqual([{ variable: "FLAGS", issue: "flags_invalid" }]);
    expect(JSON.stringify(found)).not.toContain("maybe-secret-looking");
  });
});

describe("public limits (SYSTEM_DESIGN §9 †)", () => {
  it("defaults to 2000 lines, 204800 bytes, 50 files and 10 MiB", () => {
    expect(loadConfig(BASE, AT).limits).toEqual({
      snippetMaxLines: 2000,
      snippetMaxBytes: 204_800,
      uploadMaxFiles: 50,
      uploadMaxZipBytes: 10_485_760,
    });
  });

  it("reads overrides and refuses zero, negative, fractional and absurd values", () => {
    expect(
      loadConfig({ ...BASE, SNIPPET_MAX_LINES: "500", UPLOAD_MAX_FILES: "10" }, AT).limits,
    ).toMatchObject({ snippetMaxLines: 500, uploadMaxFiles: 10 });
    for (const bad of ["0", "-1", "1.5", "abc", "100001"]) {
      expect(issues({ SNIPPET_MAX_LINES: bad }).map((i) => i.variable)).toEqual([
        "SNIPPET_MAX_LINES",
      ]);
    }
  });
});

describe("publicConfig", () => {
  it("returns copies, so a caller cannot change the live configuration", () => {
    const config = loadConfig(BASE, AT);
    const out = publicConfig(config);
    out.flags.prBot = true;
    out.limits.snippetMaxLines = 1;
    out.languages.pop();
    expect(config.flags.prBot).toBe(false);
    expect(config.limits.snippetMaxLines).toBe(2000);
    expect(publicConfig(config).languages).toHaveLength(4);
  });

  it("lists C and C++ as stable, Python and JavaScript as experimental", () => {
    expect(publicConfig(loadConfig(BASE, AT)).languages).toEqual([
      { id: "c", label: "C", experimental: false },
      { id: "cpp", label: "C++", experimental: false },
      { id: "python", label: "Python", experimental: true },
      { id: "javascript", label: "JavaScript", experimental: true },
    ]);
  });
});
