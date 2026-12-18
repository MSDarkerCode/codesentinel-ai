// The Web's cross-service test (apps/web/test/integration/gateway-jwt.test.ts) loads these two
// Gateway files as they are. Its TypeScript setup cannot follow `./x.ts` imports, so each file may
// import only an npm package. Guarding it here fails the Gateway's own run, not just the Web's.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const SHARED = {
  "src/config/env.ts": ["zod"],
  "src/modules/auth/jwt.ts": ["jose"],
} as const;

describe("files the Web imports stay free of relative imports", () => {
  it.each(Object.entries(SHARED))("%s imports only %j", (file, allowed) => {
    const source = readFileSync(fileURLToPath(new URL(`../../${file}`, import.meta.url)), "utf8");
    const imports = [...source.matchAll(/^\s*import\s[^;]*?from\s+["']([^"']+)["']/gms)].map(
      (m) => m[1],
    );
    expect(imports.length).toBeGreaterThan(0);
    expect(imports.filter((spec) => !(allowed as readonly string[]).includes(spec ?? ""))).toEqual(
      [],
    );
  });
});
