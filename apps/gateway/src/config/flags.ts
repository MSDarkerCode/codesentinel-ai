// Feature flags (SYSTEM_DESIGN §10): environment-driven, read once at boot. `FLAGS` is a comma list
// of `name=on|off` that overrides the defaults below, e.g. `prBot=on,semanticSearch=off`.
export const FLAG_NAMES = [
  "uploads",
  "repoScan",
  "prBot",
  "mlExplain",
  "semanticSearch",
  "llmFix",
  "guestMode",
  "maintenance",
  "statusBanner",
] as const;
export type FlagName = (typeof FLAG_NAMES)[number];
export type Flags = Record<FlagName, boolean>;

export const DEFAULT_FLAGS: Flags = {
  uploads: true,
  repoScan: true,
  prBot: false,
  mlExplain: true,
  semanticSearch: false,
  llmFix: false,
  guestMode: true,
  maintenance: false,
  statusBanner: false,
};

export type FlagsParse = { ok: true; flags: Flags } | { ok: false; issue: string };

/** A bad entry refuses boot: a typo in a flag must not silently leave a feature on or off. */
export function parseFlags(raw: string | undefined): FlagsParse {
  const flags: Flags = { ...DEFAULT_FLAGS };
  const entries = (raw ?? "")
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean);
  for (const entry of entries) {
    const [name, value, ...rest] = entry.split("=");
    if (rest.length > 0 || name === undefined || value === undefined) {
      return { ok: false, issue: "flags_malformed" };
    }
    const flag = FLAG_NAMES.find((known) => known === name.trim());
    if (!flag) return { ok: false, issue: "flags_unknown_name" };
    const state = value.trim();
    if (state !== "on" && state !== "off") return { ok: false, issue: "flags_value_not_on_off" };
    flags[flag] = state === "on";
  }
  return { ok: true, flags };
}
