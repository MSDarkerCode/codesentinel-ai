// Integration tests (INTEGRATION_TEST_PLAN §2): real MongoDB through Testcontainers, so Docker must run.
import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    include: ["test/integration/**/*.test.ts"],
    environment: "node",
    // Starting a container can take a while on a cold machine.
    hookTimeout: 120_000,
    testTimeout: 60_000,
    // One MongoDB container per test file; files run one after another to keep memory low.
    fileParallelism: false,
  },
});
