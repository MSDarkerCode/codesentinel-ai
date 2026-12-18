// Production wiring of the BFF handler: real Better Auth session, JWT minting and fetch.
import { getAuth, type Auth } from "../auth";
import { mintGatewayToken } from "../auth-gateway-token";
import { loadGatewayConfig } from "../gateway-env";
import { createBffHandler, defaultLog, type BffSession } from "./proxy";

/** Reads the browser session behind `headers` and keeps only what the BFF needs: the role. */
export function sessionReader(auth: Pick<Auth, "api">) {
  return async (headers: Headers): Promise<BffSession> => {
    const session = await auth.api.getSession({ headers });
    return session ? { role: session.user.role === "admin" ? "admin" : "user" } : null;
  };
}

let handler: ReturnType<typeof createBffHandler> | undefined;

/** Built on the first request so `next build` needs no environment. */
export function getBffHandler(): ReturnType<typeof createBffHandler> {
  handler ??= createBffHandler({
    config: loadGatewayConfig(process.env),
    getSession: sessionReader(getAuth()),
    mintToken: (headers) => mintGatewayToken(headers, getAuth()),
    fetch,
    log: defaultLog,
    now: Date.now,
    newRequestId: () => `req_${crypto.randomUUID().replaceAll("-", "").slice(0, 26)}`,
  });
  return handler;
}
