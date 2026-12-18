// Server transport for Server Components and Route Handlers (FRONTEND_API_INTEGRATION §2.2): mints the
// user's Gateway JWT and calls GATEWAY_URL directly. Server only; client code must use lib/gateway.
import { getAuth } from "./auth";
import { mintGatewayToken } from "./auth-gateway-token";
import { createGatewayClient, type Transport } from "./gateway";
import { loadGatewayConfig } from "./gateway-env";

const TIMEOUT_MS = 10_000;

export type ServerTransportDeps = {
  gatewayOrigin: () => string;
  mintToken: (headers: Headers) => Promise<string | null>;
  fetch: typeof fetch;
};

const defaults: ServerTransportDeps = {
  gatewayOrigin: () => loadGatewayConfig(process.env).gatewayOrigin,
  mintToken: (headers) => mintGatewayToken(headers, getAuth()),
  fetch: (input, init) => fetch(input, init),
};

/** Only this transport decides who the caller is: a caller-supplied Authorization is dropped. */
const withoutAuthorization = (headers: Readonly<Record<string, string>> = {}) =>
  Object.fromEntries(
    Object.entries(headers).filter(([name]) => name.toLowerCase() !== "authorization"),
  );

/** A transport acting for the user behind `headers` (the incoming request's headers). */
export function serverTransport(headers: Headers, deps: ServerTransportDeps = defaults): Transport {
  return async ({ method, path, body, headers: extra, signal }) => {
    const token = await deps.mintToken(headers);
    const timeout = AbortSignal.timeout(TIMEOUT_MS);
    return deps.fetch(new URL(`/api/v1${path}`, deps.gatewayOrigin()), {
      method,
      cache: "no-store",
      redirect: "manual",
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      headers: {
        Accept: "application/json",
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
        ...withoutAuthorization(extra),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
  };
}

export const gatewayServer = (headers: Headers) => createGatewayClient(serverTransport(headers));
