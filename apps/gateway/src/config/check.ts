// `pnpm --filter gateway env:check` (ENVIRONMENT_CONFIGURATION §6): validate without starting.
import { ConfigError, loadConfig } from "./env.ts";

try {
  loadConfig(process.env, new Date());
  process.stdout.write("Configuration OK\n");
} catch (err) {
  if (!(err instanceof ConfigError)) throw err;
  process.stderr.write(`${err.message}\n`);
  process.exitCode = 1;
}
