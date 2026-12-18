// GET /config (API_SPECIFICATION #2): what the browser may know about flags and limits. Flags hide
// UI; the Gateway enforces them on the routes themselves (AZ-6).
import type { Config } from "../../config/env.ts";
import type { Flags } from "../../config/flags.ts";

export type Language = "c" | "cpp" | "python" | "javascript";
export type PublicConfig = {
  flags: Flags;
  limits: Config["limits"];
  languages: { id: Language; label: string; experimental: boolean }[];
};

/** C and C++ are R1's supported languages; Python and JavaScript ship as experimental (OQ-03, OQ-29). */
const LANGUAGES: PublicConfig["languages"] = [
  { id: "c", label: "C", experimental: false },
  { id: "cpp", label: "C++", experimental: false },
  { id: "python", label: "Python", experimental: true },
  { id: "javascript", label: "JavaScript", experimental: true },
];

export const publicConfig = ({
  flags,
  limits,
}: Pick<Config, "flags" | "limits">): PublicConfig => ({
  flags: { ...flags },
  limits: { ...limits },
  languages: LANGUAGES.map((language) => ({ ...language })),
});
