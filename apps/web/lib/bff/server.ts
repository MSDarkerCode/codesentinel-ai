// Production wiring of the BFF handler: real Better Auth session, JWT minting and fetch.
import { getAuth } from "../auth";
import { mintGatewayToken } from "../auth-gateway-token";
import { loadGatewayConfig } from "../gateway-env";
import { createBffHandler, defaultLog } from "./proxy";

let handler: ReturnType<typeof createBffHandler> | undefined;

/** Built on the first request so `next build` needs no environment. */
export function getBffHandler(): ReturnType<typeof createBffHandler> {
  handler ??= createBffHandler({
    config: loadGatewayConfig(process.env),
    getSession: async (headers) => {
      const session = await getAuth().api.getSession({ headers });
      return session ? { role: session.user.role === "admin" ? "admin" : "user" } : null;
    },
    mintToken: (headers) => mintGatewayToken(headers, getAuth()),
    fetch,
    log: defaultLog,
    now: Date.now,
    newRequestId: () => `req_${crypto.randomUUID().replaceAll("-", "").slice(0, 26)}`,
  });
  return handler;
}
