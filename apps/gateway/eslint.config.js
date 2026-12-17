import base from "@codesentinel/config/eslint";
import { defineConfig } from "eslint/config";

// Layering rules L-2 and L-3 (BACKEND_ARCHITECTURE §3): modules never see Express; routes never
// reach data stores directly.
export default defineConfig(
  base,
  {
    files: ["src/modules/**/*.ts"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          paths: ["express", "cors", "helmet"],
          patterns: [
            { group: ["**/http/**"], message: "Modules take a Ctx, never Express types (L-2)." },
          ],
        },
      ],
    },
  },
  {
    // BACKEND_ARCHITECTURE L-5, REDIS_DESIGN §3: every Redis key comes from the builders in keys.ts.
    files: ["src/**/*.ts"],
    ignores: ["src/data/keys.ts"],
    rules: {
      "no-restricted-syntax": [
        "error",
        {
          selector: "Literal[value=/^cs:/]",
          message: "Build Redis keys with data/keys.ts, never with a cs: literal (L-5).",
        },
        {
          selector: "TemplateElement[value.raw=/^cs:/]",
          message: "Build Redis keys with data/keys.ts, never with a cs: literal (L-5).",
        },
      ],
    },
  },
  {
    files: ["src/http/routes/**/*.ts"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          paths: ["mongoose", "ioredis"],
          patterns: [{ group: ["**/data/**"], message: "Routes call modules, never data/ (L-3)." }],
        },
      ],
    },
  },
);
