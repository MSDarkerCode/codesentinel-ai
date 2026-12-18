// Server transport for Server Components and Route Handlers (FRONTEND_API_INTEGRATION §2.2): mints the
// user's Gateway JWT and calls GATEWAY_URL directly. Server only; client code must use lib/gateway.
import { getAuth } from "./auth";
import { mintGatewayToken } from "./auth-gateway-token";
import { createGatewayClient, type Transport } from "./gateway";
import { loadGatewayConfig } from "./gateway-env";

const TIMEOUT_MS = 10_000;

/** A transport acting for the user behind `headers` (the incoming request's headers). */
export function serverTransport(headers: Headers): Transport {
  return async ({ method, path, body, headers: extra, signal }) => {
    const { gatewayOrigin } = loadGatewayConfig(process.env);
    const token = await mintGatewayToken(headers, getAuth());
    const timeout = AbortSignal.timeout(TIMEOUT_MS);
    return fetch(new URL(`/api/v1${path}`, gatewayOrigin), {
      method,
      cache: "no-store",
      redirect: "manual",
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      headers: {
        Accept: "application/json",
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...extra,
      },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
  };
}

export const gatewayServer = (headers: Headers) => createGatewayClient(serverTransport(headers));
