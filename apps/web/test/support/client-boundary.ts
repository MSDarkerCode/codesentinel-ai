// Static import-graph check for FS-1: code that ships to the browser must not reach server-only modules.
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";

export const SERVER_ONLY = [
  /^lib\/auth(-env|-mongo|-redis|-gateway-token)?$/,
  /^lib\/gateway-server$/,
  /^lib\/gateway-env$/,
  /^lib\/bff\/(proxy|server|errors|allowlist)$/,
];
const SERVER_PACKAGES = /^(node:|better-auth|jose$|mongodb|ioredis|server-only)/;
const EXTENSIONS = ["", ".ts", ".tsx", "/index.ts", "/index.tsx"];

export type Files = ReadonlyMap<string, string>;

export function loadFiles(root: string, dirs: readonly string[]): Files {
  const files = new Map<string, string>();
  const walk = (dir: string) => {
    for (const name of readdirSync(path.join(root, dir))) {
      const rel = `${dir}/${name}`;
      if (statSync(path.join(root, rel)).isDirectory()) walk(rel);
      else if (/\.(ts|tsx)$/.test(name)) files.set(rel, readFileSync(path.join(root, rel), "utf8"));
    }
  };
  for (const dir of dirs) if (existsSync(path.join(root, dir))) walk(dir);
  return files;
}

const isClient = (source: string) =>
  /^\s*(?:\/\/[^\n]*\n|\/\*[\s\S]*?\*\/\s*)*["']use client["']/.test(source);

function importsOf(source: string): string[] {
  const found: string[] = [];
  for (const m of source.matchAll(
    /(?:import|export)\s[^'"]*?from\s*["']([^"']+)["']|import\s*["']([^"']+)["']|import\(\s*["']([^"']+)["']\s*\)/g,
  )) {
    const specifier = m[1] ?? m[2] ?? m[3];
    if (specifier) found.push(specifier);
  }
  return found;
}

function resolve(from: string, specifier: string, files: Files): string | null {
  const base = specifier.startsWith("@/")
    ? specifier.slice(2)
    : specifier.startsWith(".")
      ? path.posix.join(path.posix.dirname(from), specifier)
      : null;
  if (base === null) return null;
  for (const ext of EXTENSIONS) if (files.has(base + ext)) return base + ext;
  return base;
}

const stripExt = (file: string) => file.replace(/(\/index)?\.(ts|tsx)$/, "");

/** Every "client file -> ... -> server-only module" chain found in `files`. */
export function clientViolations(files: Files): string[] {
  const violations: string[] = [];
  for (const [entry, source] of files) {
    if (!isClient(source)) continue;
    const seen = new Set<string>();
    const visit = (file: string, trail: string[]) => {
      if (seen.has(file)) return;
      seen.add(file);
      const text = files.get(file);
      if (text === undefined) return;
      for (const specifier of importsOf(text)) {
        if (SERVER_PACKAGES.test(specifier)) {
          violations.push([...trail, specifier].join(" -> "));
          continue;
        }
        const target = resolve(file, specifier, files);
        if (target === null) continue;
        if (SERVER_ONLY.some((re) => re.test(stripExt(target))))
          violations.push([...trail, target].join(" -> "));
        else visit(target, [...trail, target]);
      }
    };
    visit(entry, [entry]);
  }
  return violations;
}
