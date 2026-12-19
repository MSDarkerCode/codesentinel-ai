// `pnpm --filter web admin:grant --email you@example.com [--revoke]` (T-AUTH-006, AS-1).
import { runAdminGrant } from "../lib/auth-admin-grant.ts";

process.exitCode = await runAdminGrant(process.argv.slice(2), process.env, {
  out: (line) => console.log(line),
  err: (line) => console.error(line),
});
