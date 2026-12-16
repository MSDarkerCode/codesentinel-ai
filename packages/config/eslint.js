// Shared flat config for every TypeScript workspace. Workspaces re-export it from eslint.config.js
// and append their own blocks (for example eslint-config-next in apps/web).
import js from "@eslint/js";
import { defineConfig } from "eslint/config";
import globals from "globals";
import tseslint from "typescript-eslint";

export default defineConfig(
  { ignores: ["**/dist/**", "**/build/**", "**/.next/**", "**/coverage/**", "**/.turbo/**"] },
  js.configs.recommended,
  tseslint.configs.strict,
  {
    languageOptions: { globals: { ...globals.node } },
    rules: {
      // AGENTS.md §5: no `any` unless an eslint-disable comment next to it explains why.
      "@typescript-eslint/no-explicit-any": "error",
      "@typescript-eslint/no-unused-vars": ["error", { argsIgnorePattern: "^_" }],
    },
  },
);
