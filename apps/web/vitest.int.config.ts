// Integration tests: real MongoDB and Redis through Testcontainers, so Docker must run.
import path from "node:path";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: { alias: { "@": path.resolve(import.meta.dirname) } },
  test: {
    include: ["test/integration/**/*.test.ts"],
    environment: "node",
    hookTimeout: 120_000,
    testTimeout: 60_000,
    fileParallelism: false,
  },
});
