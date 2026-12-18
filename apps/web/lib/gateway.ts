// Typed Gateway client (FRONTEND_API_INTEGRATION §2, §4, §6). Browser-safe: it imports no server code.
// Types come from packages/contracts; the transport decides where a call goes (BFF in the browser,
// the Gateway directly from Server Components).
import type { GatewayPaths } from "contracts";
import { z } from "zod";

type HttpMethod = "get" | "post" | "put" | "patch" | "delete";

/** The 200 JSON body of `method` on `path` in gateway.yaml. */
type JsonBody<
  P extends keyof GatewayPaths,
  M extends HttpMethod,
> = GatewayPaths[P] extends infer Item
  ? Item extends Record<M, infer Op>
    ? Op extends { responses: { 200: { content: { "application/json": infer Body } } } }
      ? Body
      : never
    : never
  : never;

/** Paths that have a `method` operation with a 200 JSON response. */
type PathsWith<M extends HttpMethod> = {
  [P in keyof GatewayPaths]: [JsonBody<P, M>] extends [never] ? never : P;
}[keyof GatewayPaths];

export type TransportRequest = {
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  /** Path below /api/v1, for example "/me". */
  path: string;
  body?: unknown;
  headers?: Readonly<Record<string, string>>;
  signal?: AbortSignal;
};
export type Transport = (request: TransportRequest) => Promise<Response>;

const ErrorBody = z.object({
  error: z.object({
    code: z.string(),
    message: z.string(),
    retryable: z.boolean(),
    requestId: z.string(),
    details: z.record(z.string(), z.unknown()).optional(),
  }),
});

/** A non-2xx answer (ERROR_HANDLING §2): the envelope when there is one, a generic error otherwise. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly retryable: boolean;
  readonly requestId: string | undefined;
  readonly details: Readonly<Record<string, unknown>> | undefined;

  constructor(init: {
    status: number;
    code: string;
    message: string;
    retryable: boolean;
    requestId?: string | undefined;
    details?: Readonly<Record<string, unknown>> | undefined;
  }) {
    super(init.message);
    this.name = "ApiError";
    this.status = init.status;
    this.code = init.code;
    this.retryable = init.retryable;
    this.requestId = init.requestId;
    this.details = init.details;
  }
}

export async function toApiError(response: Response): Promise<ApiError> {
  const parsed = ErrorBody.safeParse(await response.json().catch(() => null));
  if (parsed.success) return new ApiError({ status: response.status, ...parsed.data.error });
  return new ApiError({
    status: response.status,
    code: "INTERNAL",
    message: "Something went wrong.",
    retryable: response.status >= 500,
    requestId: response.headers.get("x-request-id") ?? undefined,
  });
}

/** `req_` + 26 hex characters, unique per call; shown to users as "Reference". */
export const newRequestId = (): string =>
  `req_${crypto.randomUUID().replaceAll("-", "").slice(0, 26)}`;

/** One key per user intent (per click), reused on automatic retries, dropped after success. */
export const newIdempotencyKey = (): string => crypto.randomUUID();

export type CallOptions = {
  headers?: Readonly<Record<string, string>>;
  signal?: AbortSignal;
};

export function createGatewayClient(transport: Transport) {
  async function send<T>(
    method: TransportRequest["method"],
    path: string,
    body: unknown,
    options: CallOptions | undefined,
  ): Promise<T> {
    const response = await transport({
      method,
      path,
      ...(body === undefined ? {} : { body }),
      headers: { "X-Request-Id": newRequestId(), ...options?.headers },
      ...(options?.signal ? { signal: options.signal } : {}),
    });
    if (!response.ok) throw await toApiError(response);
    return (await response.json()) as T;
  }

  return {
    get: <P extends PathsWith<"get">>(path: P, options?: CallOptions) =>
      send<JsonBody<P, "get">>("GET", path, undefined, options),
    post: <P extends PathsWith<"post">>(path: P, body: unknown, options?: CallOptions) =>
      send<JsonBody<P, "post">>("POST", path, body, options),
    patch: <P extends PathsWith<"patch">>(path: P, body: unknown, options?: CallOptions) =>
      send<JsonBody<P, "patch">>("PATCH", path, body, options),
    put: <P extends PathsWith<"put">>(path: P, body: unknown, options?: CallOptions) =>
      send<JsonBody<P, "put">>("PUT", path, body, options),
  };
}

export type GatewayClient = ReturnType<typeof createGatewayClient>;

/** Browser transport: same-origin calls to the BFF. The browser adds its own Origin and cookies. */
export const bffTransport: Transport = ({ method, path, body, headers, signal }) =>
  fetch(`/api/bff${path}`, {
    method,
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      Accept: "application/json",
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
      ...headers,
    },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    ...(signal ? { signal } : {}),
  });

/** For client components and hooks. */
export const gateway = createGatewayClient(bffTransport);
