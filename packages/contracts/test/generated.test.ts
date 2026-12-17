// Acceptance: "types generate". Regenerates the TS types from gateway.yaml and ml.yaml with the same
// pipeline as `pnpm build` (openapi-typescript, then Prettier) and compares with the committed files.
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { format, resolveConfig } from "prettier";
import { afterAll, describe, expect, it } from "vitest";

const root = fileURLToPath(new URL("..", import.meta.url));
const bin = join(root, "node_modules", ".bin", "openapi-typescript");
const scratch = mkdtempSync(join(tmpdir(), "contracts-gen-"));

afterAll(() => rmSync(scratch, { recursive: true, force: true }));

describe("generated types are up to date with the contracts", () => {
  it.each(["gateway", "ml"])(
    "src/generated/%s.ts matches a fresh build",
    async (name) => {
      const committedPath = join(root, "src", "generated", `${name}.ts`);
      const out = join(scratch, `${name}.ts`);
      execFileSync(bin, [join(root, `${name}.yaml`), "-o", out], { stdio: "pipe" });
      const config = (await resolveConfig(committedPath)) ?? {};
      const fresh = await format(readFileSync(out, "utf8"), { ...config, filepath: committedPath });
      expect(fresh, "run `pnpm --filter contracts build` and commit the result").toBe(
        readFileSync(committedPath, "utf8"),
      );
    },
    60_000,
  );
});
