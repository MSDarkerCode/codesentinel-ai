// The BFF proxy (FRONTEND_API_INTEGRATION §3.2, SEC-16, AUTH-32). Browser -> BFF -> Gateway.
// Server only: it handles the Gateway JWT, which must never reach the browser (AUTHENTICATION §4.1).
// Everything it touches is injected, so tests drive it without a server, database or network.
import { isIP } from "node:net";
import { matchRoute, UNSAFE_METHODS, type Access } from "./allowlist";
import { envelope, type BffErrorCode } from "./errors";
import type { GatewayConfig } from "../gateway-env";

export const BFF_PREFIX = "/api/bff";
/** Gateway API base path appended to GATEWAY_URL. */
export const GATEWAY_API_PREFIX = "/api/v1/";

export const MAX_BODY_BYTES = 256 * 1024;
const MAX_QUERY_CHARS = 2048;
const TIMEOUT_MS = 20_000;
const ANALYZE_TIMEOUT_MS = 25_000;

export type BffSession = { role: "admin" | "user" } | null;

/** The only fields ever logged: no query string, token, cookie, body or user ID (SEC logging rules). */
export type BffLogEntry = {
  method: string;
  route: string;
  status: number;
  durationMs: number;
  requestId: string;
};

export type BffDeps = {
  config: GatewayConfig;
  /** The browser session behind these request headers; null for a guest. */
  getSession: (headers: Headers) => Promise<BffSession>;
  /** A fresh 5-minute Gateway JWT for the session behind these headers; null when signed out. */
  mintToken: (headers: Headers) => Promise<string | null>;
  fetch: typeof fetch;
  log: (entry: BffLogEntry) => void;
  now: () => number;
  newRequestId: () => string;
};

export function defaultLog(entry: BffLogEntry): void {
  console.info(JSON.stringify({ msg: "bff_request", ...entry }));
}

/**
 * The upstream URL for an already validated path, or null when it is not under the Gateway API on
 * the configured Gateway origin. The matcher makes a different host impossible; this is the second lock.
 */
export function buildUpstreamUrl(gatewayOrigin: string, path: string, search: string): URL | null {
  let url: URL;
  try {
    url = new URL(`${GATEWAY_API_PREFIX.slice(0, -1)}${path}${search}`, gatewayOrigin);
  } catch {
    return null;
  }
  if (url.origin !== gatewayOrigin || !url.pathname.startsWith(GATEWAY_API_PREFIX)) return null;
  return url;
}

const REQUEST_ID = /^[A-Za-z0-9_-]{1,64}$/;
const TRACEPARENT = /^00-(?!0{32})[0-9a-f]{32}-(?!0{16})[0-9a-f]{16}-[0-9a-f]{2}$/;

/** The left-most valid IP of X-Forwarded-For, or null: the Gateway rate-limits guests by it. */
function clientIp(header: string | null): string | null {
  const first = header?.split(",")[0]?.trim();
  return first && isIP(first) !== 0 ? first : null;
}

function upstreamHeaders(
  request: Request,
  requestId: string,
  token: string | null,
  hasBody: boolean,
): Headers {
  const headers = new Headers({ "X-Request-Id": requestId });
  if (hasBody) headers.set("Content-Type", "application/json");
  const accept = request.headers.get("accept");
  if (accept) headers.set("Accept", accept);
  const idempotencyKey = request.headers.get("idempotency-key");
  if (idempotencyKey) headers.set("Idempotency-Key", idempotencyKey);
  const traceparent = request.headers.get("traceparent");
  if (traceparent && TRACEPARENT.test(traceparent)) headers.set("traceparent", traceparent);
  const ip = clientIp(request.headers.get("x-forwarded-for"));
  if (ip) headers.set("X-Forwarded-For", ip);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return headers;
}

const PASS_THROUGH = new Set(["content-type", "content-disposition", "retry-after"]);

function browserHeaders(upstream: Headers, requestId: string): Headers {
  const headers = new Headers({ "Cache-Control": "no-store" });
  for (const [name, value] of upstream) {
    if (PASS_THROUGH.has(name) || name.startsWith("ratelimit")) headers.set(name, value);
  }
  const upstreamId = upstream.get("x-request-id");
  headers.set("X-Request-Id", upstreamId && REQUEST_ID.test(upstreamId) ? upstreamId : requestId);
  return headers;
}

/** The request body, at most `max` bytes: null when the request has none, "too_large" past the cap. */
async function readBody(request: Request, max: number): Promise<Uint8Array | null | "too_large"> {
  if (request.body === null) return null;
  const declared = Number(request.headers.get("content-length") ?? 0);
  if (declared > max) return "too_large";
  const reader = request.body.getReader();
  const chunks: Uint8Array[] = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > max) {
      await reader.cancel();
      return "too_large";
    }
    chunks.push(value);
  }
  if (size === 0) return null;
  const body = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) {
    body.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return body;
}

function errorCodeOf(text: string): string | undefined {
  try {
    const parsed: unknown = JSON.parse(text);
    const code = (parsed as { error?: { code?: unknown } } | null)?.error?.code;
    return typeof code === "string" ? code : undefined;
  } catch {
    return undefined;
  }
}

type Upstream = { status: number; headers: Headers; body: ReadableStream<Uint8Array> | null };

class Refusal extends Error {
  readonly code: BffErrorCode;
  constructor(code: BffErrorCode) {
    super(code);
    this.code = code;
  }
}

export function createBffHandler(deps: BffDeps): (request: Request) => Promise<Response> {
  async function call(
    url: URL,
    method: string,
    headers: Headers,
    body: Uint8Array | null,
    timeoutMs: number,
  ): Promise<Upstream> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await deps.fetch(url, {
        method,
        headers,
        body: body ? new Blob([body.slice()]) : undefined,
        redirect: "manual",
        cache: "no-store",
        signal: controller.signal,
      });
      return { status: response.status, headers: response.headers, body: response.body };
    } catch {
      throw new Refusal(controller.signal.aborted ? "UPSTREAM_TIMEOUT" : "DEPENDENCY_UNAVAILABLE");
    } finally {
      clearTimeout(timer);
    }
  }

  function authorize(access: Access, session: BffSession, search: URLSearchParams): void {
    if (access === "guest") return;
    if (access === "guestFlag" && (session || search.get("guest") === "true")) return;
    // A known route that needs a session: 401 so the UI can offer sign-in (FRONTEND_API_INTEGRATION §6.2).
    if (!session) throw new Refusal("UNAUTHENTICATED");
    if (access === "admin" && session.role !== "admin") throw new Refusal("FORBIDDEN");
  }

  async function proxy(request: Request, requestId: string, setRoute: (r: string) => void) {
    const url = new URL(request.url);
    const matched = url.pathname.startsWith(BFF_PREFIX)
      ? matchRoute(request.method, url.pathname.slice(BFF_PREFIX.length))
      : ({ kind: "denied" } as const);
    if (matched.kind === "denied") throw new Refusal("FORBIDDEN");
    setRoute(matched.route);

    const upstreamUrl = buildUpstreamUrl(deps.config.gatewayOrigin, matched.path, url.search);
    if (!upstreamUrl) throw new Refusal("FORBIDDEN");
    if (url.search.length > MAX_QUERY_CHARS) throw new Refusal("VALIDATION_ERROR");

    // CSRF (SEC-16, T23): an unsafe call must come from our own origin; a missing Origin is refused.
    const unsafe = UNSAFE_METHODS.has(request.method);
    if (unsafe && request.headers.get("origin") !== deps.config.webOrigin)
      throw new Refusal("FORBIDDEN");

    const session = await deps.getSession(request.headers);
    authorize(matched.access, session, url.searchParams);

    if (request.body !== null) {
      const type = request.headers.get("content-type")?.split(";")[0]?.trim().toLowerCase();
      if (type !== "application/json") throw new Refusal("VALIDATION_ERROR");
    }
    const body = await readBody(request, MAX_BODY_BYTES);
    if (body === "too_large") throw new Refusal("PAYLOAD_TOO_LARGE");

    const timeoutMs = matched.route === "/analyze" ? ANALYZE_TIMEOUT_MS : TIMEOUT_MS;
    const send = async (token: string | null) =>
      call(
        upstreamUrl,
        request.method,
        upstreamHeaders(request, requestId, token, body !== null),
        body,
        timeoutMs,
      );

    let token: string | null = null;
    if (session) {
      token = await deps.mintToken(request.headers);
      // The session vanished between the two reads: treat it as signed out.
      if (!token && matched.access !== "guest" && matched.access !== "guestFlag")
        throw new Refusal("UNAUTHENTICATED");
    }

    let upstream = await send(token);
    let bufferedText: string | undefined;
    if (upstream.status === 401 && token) {
      bufferedText = await new Response(upstream.body).text();
      if (errorCodeOf(bufferedText) === "TOKEN_EXPIRED") {
        // One retry with a freshly minted token and the same buffered body; never a third attempt.
        const fresh = await deps.mintToken(request.headers);
        if (!fresh) throw new Refusal("UNAUTHENTICATED");
        upstream = await send(fresh);
        bufferedText = undefined;
      }
    }

    if (upstream.status >= 300 && upstream.status < 400) {
      await upstream.body?.cancel();
      throw new Refusal("DEPENDENCY_UNAVAILABLE");
    }
    return new Response(bufferedText ?? upstream.body, {
      status: upstream.status,
      headers: browserHeaders(upstream.headers, requestId),
    });
  }

  return async function handle(request: Request): Promise<Response> {
    const started = deps.now();
    const supplied = request.headers.get("x-request-id");
    const requestId = supplied && REQUEST_ID.test(supplied) ? supplied : deps.newRequestId();
    let route = "(refused)";

    let response: Response;
    try {
      response = await proxy(request, requestId, (r) => (route = r));
    } catch (error) {
      // Unknown failures (session store down, token signing failed) look like an unavailable dependency.
      response = envelope(
        error instanceof Refusal ? error.code : "DEPENDENCY_UNAVAILABLE",
        requestId,
      );
    }
    deps.log({
      method: request.method,
      route,
      status: response.status,
      durationMs: deps.now() - started,
      requestId,
    });
    return response;
  };
}
