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
