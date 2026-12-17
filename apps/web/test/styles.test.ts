import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

// UT-WEB-08: stylesheet wiring and the DESIGN_SYSTEM §10 governance rule (tokens are the only
// source of colour in components).

const root = path.resolve(import.meta.dirname, "..");
const css = readFileSync(path.join(root, "styles/globals.css"), "utf8");

function sourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = path.join(dir, name);
    if (statSync(full).isDirectory()) return sourceFiles(full);
    return /\.(ts|tsx)$/.test(name) ? [full] : [];
  });
}

describe("UT-WEB-08 globals.css", () => {
  it("imports Tailwind and the token package", () => {
    expect(css).toContain('@import "tailwindcss";');
    expect(css).toContain('@import "ui-tokens/tokens.css";');
  });

  it("makes dark: utilities follow data-theme, not the OS", () => {
    expect(css).toContain(
      "@custom-variant dark (&:where([data-theme=dark], [data-theme=dark] *));",
    );
  });

  it("maps utilities to token variables with @theme inline", () => {
    expect(css).toContain("@theme inline {");
    expect(css).toContain("--color-brand: var(--brand);");
    expect(css).toContain("--color-primary: var(--brand);");
  });

  it("holds no raw colour values (colours come from tokens)", () => {
    expect(css).not.toMatch(/#[0-9a-f]{3,8}\b/i);
  });
});

describe("UT-WEB-08 no raw hex in components or routes", () => {
  const files = [
    ...sourceFiles(path.join(root, "components")),
    ...sourceFiles(path.join(root, "app")),
  ];

  it("scans at least the skeleton files", () => {
    expect(files.length).toBeGreaterThan(4);
  });

  it.each(files.map((f) => [path.relative(root, f), f]))("%s", (_name, file) => {
    expect(readFileSync(file as string, "utf8")).not.toMatch(/#[0-9a-f]{6}\b|#[0-9a-f]{3}\b/i);
  });
});
