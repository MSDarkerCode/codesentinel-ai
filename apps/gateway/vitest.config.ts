import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["test/**/*.test.ts"],
    // Integration tests need Docker (Testcontainers): `pnpm --filter gateway test:int`.
    exclude: ["test/integration/**", "node_modules/**"],
    environment: "node",
  },
});
