import base from "@codesentinel/config/eslint";
import nextVitals from "eslint-config-next/core-web-vitals";
import { defineConfig } from "eslint/config";
import globals from "globals";

export default defineConfig(
  base,
  nextVitals,
  { ignores: ["next-env.d.ts"] },
  { languageOptions: { globals: { ...globals.browser } } },
);
