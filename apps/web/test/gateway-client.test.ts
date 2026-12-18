// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  ApiError,
  bffTransport,
  createGatewayClient,
  newIdempotencyKey,
  newRequestId,
  type Transport,
  type TransportRequest,
} from "../lib/gateway";
import { serverTransport } from "../lib/gateway-server";

/** The i-th element, failing the test (not the type checker) when it is missing. */
function nth<T>(items: readonly T[], index: number): T {
  const item = items[index];
  if (item === undefined) throw new Error(`expected an element at index ${index}`);
  return item;
}

const ME = { user: { id: "u1", name: "Asha", email: "a@example.com", image: null, role: "user" } };

function client(respond: (req: TransportRequest) => Response) {
  const requests: TransportRequest[] = [];
  const transport: Transport = async (req) => {
    requests.push(req);
    return respond(req);
  };
  return { gateway: createGatewayClient(transport), requests };
}

afterEach(() => vi.unstubAllGlobals());

describe("typed Gateway client (FRONTEND_API_INTEGRATION §2)", () => {
  it("GETs a typed path through the transport with a request ID", async () => {
    const { gateway, requests } = client(() => Response.json(ME));
    const me = await gateway.get("/me");
    expect(me).toEqual(ME);
    expect(requests).toHaveLength(1);
    expect(requests[0]).toMatchObject({ method: "GET", path: "/me" });
    expect(nth(requests, 0).headers?.["X-Request-Id"]).toMatch(/^req_[0-9a-f]{26}$/);
    expect(requests[0]).not.toHaveProperty("body");
  });

  it("only accepts paths that exist in gateway.yaml (checked by tsc)", async () => {
    const { gateway } = client(() => Response.json({}));
    // @ts-expect-error "/definitely-not-a-route" is not a path of the contract
    await gateway.get("/definitely-not-a-route");
    // @ts-expect-error "/me" has no POST operation
    await gateway.post("/me", {});
  });

  it("turns an error envelope into an ApiError", async () => {
    const { gateway } = client(() =>
      Response.json(
        {
          error: {
            code: "RATE_LIMITED",
            message: "Too many requests.",
            retryable: true,
            requestId: "req_1",
            details: { retryAfter: 12 },
          },
        },
        { status: 429 },
      ),
    );
    const error = await gateway.get("/me").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 429,
      code: "RATE_LIMITED",
      retryable: true,
      requestId: "req_1",
      details: { retryAfter: 12 },
      message: "Too many requests.",
    });
  });

  it("maps a non-envelope failure to a generic INTERNAL ApiError that keeps the request ID", async () => {
    const { gateway } = client(
      () =>
        new Response("<html>bad gateway</html>", {
          status: 502,
          headers: { "x-request-id": "req_2" },
        }),
    );
    const error = await gateway.get("/me").catch((e: unknown) => e);
    expect(error).toMatchObject({
      status: 502,
      code: "INTERNAL",
      retryable: true,
      requestId: "req_2",
    });
    expect((error as Error).message).not.toContain("html");
  });

  it("lets the caller supply headers such as Idempotency-Key", async () => {
    const { gateway, requests } = client(() => Response.json({}));
    await gateway.get("/config", { headers: { "Idempotency-Key": "k1" } });
    expect(nth(requests, 0).headers).toMatchObject({ "Idempotency-Key": "k1" });
  });

  it("generates request IDs that satisfy the contract pattern, and unique idempotency keys", () => {
    expect(newRequestId()).toMatch(/^[A-Za-z0-9_-]{1,64}$/);
    expect(newRequestId()).not.toBe(newRequestId());
    expect(newIdempotencyKey()).not.toBe(newIdempotencyKey());
  });
});

describe("bffTransport (browser)", () => {
  it("calls the same-origin BFF with no credentials of its own", async () => {
    const fetchSpy = vi.fn(async () => Response.json({}));
    vi.stubGlobal("fetch", fetchSpy);
    await bffTransport({
      method: "POST",
      path: "/analyze",
      body: { code: "x" },
      headers: { "X-Request-Id": "req_1" },
    });
    const [url, init] = fetchSpy.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/bff/analyze");
    expect(init).toMatchObject({
      method: "POST",
      credentials: "same-origin",
      cache: "no-store",
      body: '{"code":"x"}',
    });
    const headers = new Headers(init.headers);
    expect(headers.get("content-type")).toBe("application/json");
    expect(headers.get("x-request-id")).toBe("req_1");
    expect(headers.get("authorization")).toBeNull();
  });
});

describe("serverTransport (Server Components)", () => {
  const deps = (token: string | null) => {
    const fetchSpy = vi.fn(async (_url: URL | string | Request, _init?: RequestInit) =>
      Response.json(ME),
    );
    return {
      fetchSpy,
      deps: {
        gatewayOrigin: () => "http://gateway.test:8080",
        mintToken: async () => token,
        fetch: fetchSpy as unknown as typeof fetch,
      },
    };
  };

  it("mints a token and calls GATEWAY_URL/api/v1 without following redirects", async () => {
    const { fetchSpy, deps: d } = deps("tok");
    const me = await createGatewayClient(
      serverTransport(new Headers({ cookie: "cs.session=x" }), d),
    ).get("/me");
    expect(me).toEqual(ME);
    const [url, init] = nth(fetchSpy.mock.calls, 0);
    expect(String(url)).toBe("http://gateway.test:8080/api/v1/me");
    expect(init).toMatchObject({ redirect: "manual", cache: "no-store" });
    const headers = new Headers(init?.headers);
    expect(headers.get("authorization")).toBe("Bearer tok");
    expect(headers.get("cookie")).toBeNull();
  });

  it("sends no Authorization for a guest, and drops one supplied by the caller", async () => {
    const { fetchSpy, deps: d } = deps(null);
    await createGatewayClient(serverTransport(new Headers(), d)).get("/config", {
      headers: { Authorization: "Bearer forged" },
    });
    expect(new Headers(nth(fetchSpy.mock.calls, 0)[1]?.headers).get("authorization")).toBeNull();
  });
});
