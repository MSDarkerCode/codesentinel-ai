import path from "node:path";
import { defineConfig } from "vitest/config";

export default defineConfig({
  oxc: { jsx: { runtime: "automatic" } },
  resolve: { alias: { "@": path.resolve(import.meta.dirname) } },
  test: {
    include: ["test/**/*.test.{ts,tsx}"],
    // Integration tests need Docker (Testcontainers); they run with `pnpm test:int`.
    exclude: ["test/integration/**", "node_modules/**"],
    environment: "jsdom",
    setupFiles: ["test/setup.ts"],
  },
});
