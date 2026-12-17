import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { fixedTokens, themedTokens } from "../src/index.ts";

// Tokens for T-WEB-001: light/dark parity, contrast computed from the hex values (WCAG 2.x), and
// the name list in src/index.ts matching tokens.css. Tagged UT-WEB-08 (component/token states).

const css = readFileSync(new URL("../tokens.css", import.meta.url), "utf8");

/** Returns the text between the braces of the block whose header starts a line (not a comment). */
function block(source: string, header: string): string {
  const escaped = header.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const found = new RegExp(`^\\s*${escaped}`, "m").exec(source);
  if (!found) throw new Error(`block not found: ${header}`);
  const start = found.index;
  const open = source.indexOf("{", start);
  let depth = 0;
  for (let i = open; i < source.length; i += 1) {
    if (source[i] === "{") depth += 1;
    if (source[i] === "}") depth -= 1;
    if (depth === 0) return source.slice(open + 1, i);
  }
  throw new Error(`unclosed block: ${header}`);
}

function declarations(body: string): Map<string, string> {
  const map = new Map<string, string>();
  for (const match of body.matchAll(/(--[a-z0-9-]+)\s*:\s*([^;]+);/g)) {
    map.set(match[1] as string, (match[2] as string).trim());
  }
  return map;
}

const light = declarations(block(css, ":root {"));
const dark = declarations(block(css, ':root[data-theme="dark"]'));
const media = declarations(block(block(css, "@media (prefers-color-scheme: dark)"), ":root"));

type Rgb = [number, number, number];

/** Parses `#rrggbb` or `rgb(r g b / a)`; alpha defaults to 1. */
function parseColour(value: string): { rgb: Rgb; alpha: number } {
  const hex = /^#([0-9a-f]{6})$/i.exec(value);
  if (hex) {
    const n = parseInt(hex[1] as string, 16);
    return { rgb: [(n >> 16) & 255, (n >> 8) & 255, n & 255], alpha: 1 };
  }
  const fn = /^rgb\((\d+) (\d+) (\d+)(?: \/ ([\d.]+))?\)$/.exec(value);
  if (fn) {
    return {
      rgb: [Number(fn[1]), Number(fn[2]), Number(fn[3])],
      alpha: fn[4] === undefined ? 1 : Number(fn[4]),
    };
  }
  throw new Error(`unsupported colour: ${value}`);
}

function luminance([r, g, b]: Rgb): number {
  const lin = (c: number): number => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
}

function theme(name: "light" | "dark"): (token: string) => Rgb {
  const values =
    name === "light" ? light : { ...Object.fromEntries(light), ...Object.fromEntries(dark) };
  const get = (token: string): string => {
    const v = name === "light" ? light.get(token) : (values as Record<string, string>)[token];
    if (v === undefined) throw new Error(`missing ${token} in ${name}`);
    return v;
  };
  return (token) => {
    const { rgb, alpha } = parseColour(get(token));
    if (alpha === 1) return rgb;
    // Translucent tints are composited over the surface they sit on.
    const base = parseColour(get("--bg-surface")).rgb;
    return rgb.map((c, i) => Math.round(c * alpha + (base[i] as number) * (1 - alpha))) as Rgb;
  };
}

function ratio(a: Rgb, b: Rgb): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
}

describe("UT-WEB-08 tokens: parity", () => {
  it("defines every themed token in light and in dark (or keeps it identical)", () => {
    for (const token of themedTokens) {
      expect(light.has(token), `${token} missing in :root`).toBe(true);
    }
    for (const token of dark.keys()) {
      expect(light.has(token), `${token} is dark-only`).toBe(true);
    }
  });

  it("overrides in dark every themed token that differs from light (colour tokens)", () => {
    const mustDiffer = themedTokens.filter(
      (t) => t.startsWith("--bg-") || t.startsWith("--text-") || t === "--brand",
    );
    for (const token of mustDiffer) {
      expect(dark.get(token), `${token} not overridden in dark`).toBeDefined();
      expect(dark.get(token)).not.toBe(light.get(token));
    }
  });

  it("keeps the fixed tokens out of the dark block", () => {
    for (const token of fixedTokens) {
      expect(light.has(token), `${token} missing in :root`).toBe(true);
      expect(dark.has(token), `${token} should not be themed`).toBe(false);
    }
  });

  it("lists exactly the tokens that tokens.css defines", () => {
    const listed = new Set<string>([...themedTokens, ...fixedTokens]);
    expect(new Set(light.keys())).toEqual(listed);
  });

  it("repeats the dark values in the no-theme media query without drift", () => {
    expect(Object.fromEntries(media)).toEqual(Object.fromEntries(dark));
  });

  it("applies the media-query fallback only when no theme is set", () => {
    const query = block(css, "@media (prefers-color-scheme: dark)");
    expect(query).toContain(":root:not([data-theme])");
    expect(query).not.toMatch(/:root\s*\{/);
  });

  it("uses only hex or rgb() colour values", () => {
    for (const map of [light, dark]) {
      for (const [token, value] of map) {
        if (!/^--(bg|text|border|brand|focus|danger|sev|model|metric|risk|delta)/.test(token)) {
          continue;
        }
        expect(() => parseColour(value), `${token}: ${value}`).not.toThrow();
      }
    }
  });
});

describe("UT-WEB-08 tokens: contrast computed from hex (WCAG 2.x)", () => {
  // [foreground, background, light ratio in DESIGN_SYSTEM, dark ratio in DESIGN_SYSTEM]
  const documented: [string, string, number, number][] = [
    ["--text-primary", "--bg-surface", 17.6, 15.3],
    ["--text-secondary", "--bg-surface", 5.7, 6.4],
    ["--brand", "--bg-surface", 6.7, 5.9],
    ["--on-brand", "--brand", 6.7, 6.6],
  ];

  for (const mode of ["light", "dark"] as const) {
    const at = theme(mode);

    it(`${mode}: documented ratios match the values computed from the tokens`, () => {
      for (const [fg, bg, lightRatio, darkRatio] of documented) {
        const expected = mode === "light" ? lightRatio : darkRatio;
        expect(ratio(at(fg), at(bg)), `${fg} on ${bg}`).toBeCloseTo(expected, 0);
      }
    });

    it(`${mode}: body and secondary text reach 4.5:1 on page, surface, raised and subtle`, () => {
      for (const fg of ["--text-primary", "--text-secondary"]) {
        for (const bg of ["--bg-page", "--bg-surface", "--bg-raised", "--bg-subtle"]) {
          expect(ratio(at(fg), at(bg)), `${fg} on ${bg}`).toBeGreaterThanOrEqual(4.5);
        }
      }
    });

    it(`${mode}: brand text and on-brand text reach 4.5:1`, () => {
      expect(ratio(at("--brand"), at("--bg-surface"))).toBeGreaterThanOrEqual(4.5);
      expect(ratio(at("--on-brand"), at("--brand"))).toBeGreaterThanOrEqual(4.5);
      expect(ratio(at("--text-primary"), at("--brand-tint"))).toBeGreaterThanOrEqual(4.5);
    });

    it(`${mode}: severity and success text reach 4.5:1 on the surface and on their tint`, () => {
      for (const name of ["critical", "high", "medium", "low", "success"]) {
        const text = at(`--sev-${name}-text`);
        expect(ratio(text, at("--bg-surface")), `${name} on surface`).toBeGreaterThanOrEqual(4.5);
        expect(ratio(text, at(`--sev-${name}-tint`)), `${name} on tint`).toBeGreaterThanOrEqual(
          4.5,
        );
      }
    });

    it(`${mode}: focus ring and input borders reach 3:1 on the surface`, () => {
      expect(ratio(at("--focus-ring"), at("--bg-surface"))).toBeGreaterThanOrEqual(3);
      expect(ratio(at("--border-input"), at("--bg-surface"))).toBeGreaterThanOrEqual(3);
    });

    it(`${mode}: disabled text stays below body contrast (exempt, 3:1 or more)`, () => {
      expect(ratio(at("--text-disabled"), at("--bg-surface"))).toBeGreaterThanOrEqual(3);
    });
  }

  it("light: white text on the danger fill reaches 4.5:1", () => {
    const at = theme("light");
    expect(ratio([255, 255, 255], at("--danger-fill"))).toBeGreaterThanOrEqual(4.5);
  });

  it("dark: danger fill with bold 16px+ labels reaches 3:1 (DESIGN_SYSTEM §2.2 rule)", () => {
    const at = theme("dark");
    expect(ratio([255, 255, 255], at("--danger-fill"))).toBeGreaterThanOrEqual(3);
  });

  it("model colours stay distinct from the brand hue in both themes (DP-4)", () => {
    for (const mode of ["light", "dark"] as const) {
      const at = theme(mode);
      for (const model of ["--model-codebert", "--model-xgboost", "--model-gboost"]) {
        expect(at(model)).not.toEqual(at("--brand"));
      }
    }
  });
});
