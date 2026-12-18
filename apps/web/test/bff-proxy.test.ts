// @vitest-environment node
import { validateSchema } from "contracts/harness";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  buildUpstreamUrl,
  createBffHandler,
  defaultLog,
  MAX_BODY_BYTES,
  type BffDeps,
  type BffLogEntry,
  type BffSession,
} from "../lib/bff/proxy";

/** The i-th element, failing the test (not the type checker) when it is missing. */
function nth<T>(items: readonly T[], index: number): T {
  const item = items[index];
  if (item === undefined) throw new Error(`expected an element at index ${index}`);
  return item;
}

const WEB = "http://localhost:3000";
const GATEWAY = "http://gateway.test:8080";
const TOKEN = "eyJ.TOKEN_ONE.sig";

type Seen = {
  url: URL;
  method: string;
  headers: Headers;
  body: string;
  redirect: string | undefined;
};

function setup(
  options: {
    session?: BffSession;
    tokens?: string[];
    upstream?: (seen: Seen, call: number) => Response | Promise<Response>;
  } = {},
) {
  const seen: Seen[] = [];
  const logs: BffLogEntry[] = [];
  const tokens = [...(options.tokens ?? [TOKEN])];
  const mintToken = vi.fn(async () => tokens.shift() ?? null);
  const fetchSpy = vi.fn(async (input: URL | string | Request, init?: RequestInit) => {
    const url = input instanceof URL ? input : new URL(String(input));
    const body = init?.body ? await new Response(init.body).text() : "";
    const entry: Seen = {
      url,
      method: init?.method ?? "GET",
      headers: new Headers(init?.headers),
      body,
      redirect: init?.redirect,
    };
    seen.push(entry);
    return (options.upstream ?? (() => Response.json({ ok: true })))(entry, seen.length);
  });
  const deps: BffDeps = {
    config: { gatewayOrigin: GATEWAY, webOrigin: WEB },
    getSession: vi.fn(async (): Promise<BffSession> =>
      options.session === undefined ? { role: "user" } : options.session,
    ),
    mintToken,
    fetch: fetchSpy as unknown as typeof fetch,
    log: (entry) => logs.push(entry),
    now: () => 1_000,
    newRequestId: () => "req_generated",
  };
  return { handle: createBffHandler(deps), seen, logs, mintToken, deps };
}

const call = (path: string, init: RequestInit & { origin?: string | null } = {}) => {
  const { origin = WEB, headers, ...rest } = init;
  const h = new Headers(headers);
  if (origin !== null && rest.method && rest.method !== "GET") h.set("origin", origin);
  return new Request(`${WEB}/api/bff${path}`, { ...rest, headers: h });
};
const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "content-type": "application/json" },
  body: JSON.stringify(body),
});

afterEach(() => vi.useRealTimers());

describe("T-WEB-004 acceptance: the JWT never reaches the browser", () => {
  it("strips every credential a hostile Gateway tries to hand back, and the token only goes upstream", async () => {
    const { handle, seen } = setup({
      upstream: () =>
        new Response(JSON.stringify({ user: { id: "u1" } }), {
          status: 200,
          headers: {
            "content-type": "application/json",
            authorization: `Bearer ${TOKEN}`,
            "set-cookie": `session=${TOKEN}; Path=/`,
            "set-auth-jwt": TOKEN,
            "x-powered-by": "express",
            "www-authenticate": "Bearer",
            location: "https://evil.example",
            ratelimit: "limit=100",
            "ratelimit-remaining": "99",
            "retry-after": "5",
          },
        }),
    });
    const response = await handle(call("/me", { headers: { cookie: "cs.session=browsercookie" } }));

    expect(response.status).toBe(200);
    const names = [...response.headers.keys()];
    for (const forbidden of [
      "authorization",
      "set-cookie",
      "set-auth-jwt",
      "x-powered-by",
      "www-authenticate",
      "location",
    ])
      expect(names).not.toContain(forbidden);
    expect(names).toEqual(
      expect.arrayContaining([
        "content-type",
        "cache-control",
        "ratelimit",
        "ratelimit-remaining",
        "retry-after",
        "x-request-id",
      ]),
    );
    expect(response.headers.get("cache-control")).toBe("no-store");

    const everythingTheBrowserSees =
      JSON.stringify([...response.headers]) + (await response.text());
    expect(everythingTheBrowserSees).not.toContain(TOKEN);
    expect(seen[0]?.headers.get("authorization")).toBe(`Bearer ${TOKEN}`);
  });

  it("never echoes the token in a BFF-made error either", async () => {
    const { handle } = setup({ upstream: () => Response.json({ error: {} }, { status: 500 }) });
    const response = await handle(call("/me"));
    expect(JSON.stringify([...response.headers]) + (await response.text())).not.toContain(TOKEN);
  });
});

describe("request headers (FRONTEND_API_INTEGRATION §3.2)", () => {
  it("forwards only the allow-listed headers and adds Authorization", async () => {
    const { handle, seen } = setup();
    await handle(
      call("/me", {
        headers: {
          cookie: "cs.session=abc",
          authorization: "Bearer BROWSER_SUPPLIED",
          host: "evil.example",
          "x-api-key": "secret",
          accept: "application/json",
          "idempotency-key": "idem-1",
          "x-request-id": "req_from_browser",
          traceparent: "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
          "x-forwarded-for": "203.0.113.9, 10.0.0.1",
        },
      }),
    );
    const h = nth(seen, 0).headers;
    expect(h.get("authorization")).toBe(`Bearer ${TOKEN}`);
    expect(h.get("cookie")).toBeNull();
    expect(h.get("host")).toBeNull();
    expect(h.get("x-api-key")).toBeNull();
    expect(h.get("accept")).toBe("application/json");
    expect(h.get("idempotency-key")).toBe("idem-1");
    expect(h.get("x-request-id")).toBe("req_from_browser");
    expect(h.get("traceparent")).toBe("00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01");
    expect(h.get("x-forwarded-for")).toBe("203.0.113.9");
    expect(nth(seen, 0).url.href).toBe(`${GATEWAY}/api/v1/me`);
    expect(nth(seen, 0).redirect).toBe("manual");
  });

  it.each([
    ["x-forwarded-for", "not-an-ip, 1.2.3.4", "x-forwarded-for"],
    ["traceparent", "00-00000000000000000000000000000000-b7ad6b7169203331-01", "traceparent"],
    ["traceparent", "garbage", "traceparent"],
    ["x-request-id", "bad id\u0000", "x-request-id"],
  ])("drops an invalid %s", async (name, value, header) => {
    const { handle, seen } = setup();
    const request = call("/me");
    request.headers.set(name, value.replace("\u0000", ""));
    await handle(request);
    expect(nth(seen, 0).headers.get(header)).not.toBe(value);
  });

  it("answers with the Gateway's request ID when valid, ours otherwise", async () => {
    const good = setup({
      upstream: () => Response.json({}, { headers: { "x-request-id": "req_upstream" } }),
    });
    expect((await good.handle(call("/me"))).headers.get("x-request-id")).toBe("req_upstream");
    const bad = setup({
      upstream: () => Response.json({}, { headers: { "x-request-id": "no spaces allowed" } }),
    });
    expect((await bad.handle(call("/me"))).headers.get("x-request-id")).toBe("req_generated");
  });

  it("passes Content-Disposition and RateLimit headers on exports", async () => {
    const { handle } = setup({
      upstream: () =>
        new Response("a,b", {
          headers: {
            "content-type": "text/csv",
            "content-disposition": 'attachment; filename="scan.csv"',
            "ratelimit-reset": "30",
          },
        }),
    });
    const response = await handle(call("/scans/abc/export"));
    expect(response.headers.get("content-disposition")).toBe('attachment; filename="scan.csv"');
    expect(response.headers.get("ratelimit-reset")).toBe("30");
    expect(await response.text()).toBe("a,b");
  });
});

describe("AUTH-32 / AUTHORIZATION_RULES §3: access is decided before the Gateway is called", () => {
  it.each([
    ["GET", "/me"],
    ["GET", "/scans"],
    ["DELETE", "/scans/abc"],
    ["GET", "/admin/users"],
    ["POST", "/analyze"],
  ])(
    "answers 401 UNAUTHENTICATED for a guest on the known user route %s %s, with no upstream call",
    async (method, path) => {
      const { handle, seen, mintToken } = setup({ session: null });
      const response = await handle(call(path, { method }));
      expect(response.status).toBe(401);
      expect(await response.json()).toMatchObject({
        error: { code: "UNAUTHENTICATED", requestId: "req_generated" },
      });
      expect(seen).toHaveLength(0);
      expect(mintToken).not.toHaveBeenCalled();
    },
  );

  it.each([
    ["GET", "/nope"],
    ["GET", "/jobs/abc/events"],
    ["POST", "/uploads"],
    ["POST", "/webhooks/github"],
    ["GET", "/healthz"],
    ["GET", "/metrics"],
    ["GET", "/scans/abc/"],
  ])(
    "answers 403 FORBIDDEN for %s %s even for an admin, with no upstream call",
    async (method, path) => {
      const { handle, seen } = setup({ session: { role: "admin" } });
      const response = await handle(call(path, { method }));
      expect(response.status).toBe(403);
      expect(await response.json()).toMatchObject({ error: { code: "FORBIDDEN" } });
      expect(seen).toHaveLength(0);
    },
  );

  it("answers 403 FORBIDDEN for a signed-in non-admin on /admin/**, with no upstream call", async () => {
    const { handle, seen } = setup({ session: { role: "user" } });
    for (const method of ["GET", "POST", "PATCH", "DELETE"]) {
      const response = await handle(call("/admin/users", { method }));
      expect(response.status).toBe(403);
    }
    expect(seen).toHaveLength(0);
  });

  it("lets an admin through on /admin/**", async () => {
    const { handle, seen } = setup({ session: { role: "admin" } });
    expect((await handle(call("/admin/users"))).status).toBe(200);
    expect(nth(seen, 0).url.pathname).toBe("/api/v1/admin/users");
  });

  it("serves a guest the guest routes without an Authorization header", async () => {
    const { handle, seen, mintToken } = setup({ session: null });
    expect((await handle(call("/config"))).status).toBe(200);
    expect(nth(seen, 0).headers.get("authorization")).toBeNull();
    expect(mintToken).not.toHaveBeenCalled();
  });

  it("lets a guest analyze only with ?guest=true", async () => {
    const { handle, seen } = setup({ session: null });
    expect((await handle(call("/analyze", json({ code: "x" })))).status).toBe(401);
    expect(seen).toHaveLength(0);
    expect((await handle(call("/analyze?guest=true", json({ code: "x" })))).status).toBe(200);
    expect(nth(seen, 0).url.search).toBe("?guest=true");
    expect(nth(seen, 0).headers.get("authorization")).toBeNull();
  });

  it("answers 401 when the session disappears between the session read and the token mint", async () => {
    const { handle, seen } = setup({ session: { role: "user" }, tokens: [] });
    expect((await handle(call("/me"))).status).toBe(401);
    expect(seen).toHaveLength(0);
  });
});

describe("SEC-16 / T23: cross-site requests", () => {
  it.each([
    ["a foreign Origin", "https://evil.example"],
    ["the string null", "null"],
    ["a look-alike", "http://localhost:3000.evil.example"],
    ["another port", "http://localhost:3001"],
    ["a missing Origin", null],
  ])("blocks an unsafe request with %s before anything else happens", async (_name, origin) => {
    const { handle, seen, deps } = setup();
    const response = await handle(call("/preferences", { ...json({}), method: "PATCH", origin }));
    expect(response.status).toBe(403);
    expect(await response.json()).toMatchObject({ error: { code: "FORBIDDEN" } });
    expect(seen).toHaveLength(0);
    expect(deps.getSession).not.toHaveBeenCalled();
  });

  it("accepts the same origin, and ignores Origin on safe methods", async () => {
    const { handle } = setup({ tokens: ["t1", "t2"] });
    expect((await handle(call("/preferences", { ...json({}), method: "PATCH" }))).status).toBe(200);
    expect((await handle(call("/me"))).status).toBe(200);
  });

  it("rejects a body that is not JSON", async () => {
    const { handle, seen } = setup();
    const response = await handle(
      call("/preferences", {
        method: "PATCH",
        body: "a=b",
        headers: { "content-type": "application/x-www-form-urlencoded" },
      }),
    );
    expect(response.status).toBe(400);
    expect(await response.json()).toMatchObject({ error: { code: "VALIDATION_ERROR" } });
    expect(seen).toHaveLength(0);
  });

  it("forwards a JSON body unchanged", async () => {
    const { handle, seen } = setup();
    await handle(call("/analyze", json({ code: "print(1)", options: { policy: "balanced" } })));
    expect(nth(seen, 0).body).toBe('{"code":"print(1)","options":{"policy":"balanced"}}');
    expect(nth(seen, 0).headers.get("content-type")).toBe("application/json");
  });
});

describe("body cap (256 KB)", () => {
  const padded = (bytes: number) => JSON.stringify({ code: "a".repeat(bytes - 11) });

  it("answers 413 from Content-Length without reading the body or calling the Gateway", async () => {
    const { handle, seen } = setup();
    // Never produces data: reading it would hang, so a pass proves the declared length decided.
    const stream = new ReadableStream<Uint8Array>({ pull: () => new Promise(() => undefined) });
    const request = new Request(`${WEB}/api/bff/analyze`, {
      method: "POST",
      body: stream,
      duplex: "half",
      headers: {
        origin: WEB,
        "content-type": "application/json",
        "content-length": String(MAX_BODY_BYTES + 1),
      },
    } as RequestInit);
    const response = await handle(request);
    expect(response.status).toBe(413);
    expect(await response.json()).toMatchObject({ error: { code: "PAYLOAD_TOO_LARGE" } });
    expect(seen).toHaveLength(0);
    expect(request.bodyUsed).toBe(false);
  });

  it("answers 413 for a body of 256 KB plus one byte", async () => {
    const { handle, seen } = setup();
    const response = await handle(
      call("/analyze", { ...json({}), body: padded(MAX_BODY_BYTES + 1) }),
    );
    expect(response.status).toBe(413);
    expect(seen).toHaveLength(0);
  });

  it("answers 413 for a streamed body with no Content-Length", async () => {
    const { handle, seen } = setup();
    const chunk = new TextEncoder().encode("x".repeat(64 * 1024));
    let sent = 0;
    const stream = new ReadableStream<Uint8Array>({
      pull(controller) {
        if (sent++ < 8) controller.enqueue(chunk);
        else controller.close();
      },
    });
    const request = new Request(`${WEB}/api/bff/analyze`, {
      method: "POST",
      body: stream,
      duplex: "half",
      headers: { origin: WEB, "content-type": "application/json" },
    } as RequestInit);
    expect((await handle(request)).status).toBe(413);
    expect(seen).toHaveLength(0);
  });

  it("accepts a body of exactly 256 KB", async () => {
    const { handle, seen } = setup();
    const body = padded(MAX_BODY_BYTES);
    expect(body.length).toBe(MAX_BODY_BYTES);
    expect((await handle(call("/analyze", { ...json({}), body }))).status).toBe(200);
    expect(nth(seen, 0).body).toBe(body);
  });
});

describe("TOKEN_EXPIRED retry", () => {
  const expired = () =>
    Response.json(
      {
        error: {
          code: "TOKEN_EXPIRED",
          message: "Please sign in again.",
          retryable: false,
          requestId: "req_up",
        },
      },
      { status: 401 },
    );

  it("re-mints once and resends the same body with the new token", async () => {
    const { handle, seen, mintToken } = setup({
      tokens: ["token-1", "token-2"],
      upstream: (_s, n) => (n === 1 ? expired() : Response.json({ id: "scan_1" }, { status: 201 })),
    });
    const body = JSON.stringify({ code: "def f():\n  return 1\n", note: "ünïcode ✓" });
    const response = await handle(call("/analyze", { ...json({}), body }));

    expect(response.status).toBe(201);
    expect(await response.json()).toEqual({ id: "scan_1" });
    expect(seen).toHaveLength(2);
    expect(nth(seen, 0).headers.get("authorization")).toBe("Bearer token-1");
    expect(nth(seen, 1).headers.get("authorization")).toBe("Bearer token-2");
    expect(nth(seen, 1).body).toBe(body);
    expect(nth(seen, 1).body).toBe(nth(seen, 0).body);
    expect(mintToken).toHaveBeenCalledTimes(2);
  });

  it("never makes a third attempt and returns the second TOKEN_EXPIRED answer", async () => {
    const { handle, seen, mintToken } = setup({ tokens: ["t1", "t2", "t3"], upstream: expired });
    const response = await handle(call("/me"));
    expect(seen).toHaveLength(2);
    expect(mintToken).toHaveBeenCalledTimes(2);
    expect(response.status).toBe(401);
    expect(await response.json()).toMatchObject({ error: { code: "TOKEN_EXPIRED" } });
  });

  it("does not retry other 401 answers, and passes their envelope through", async () => {
    const { handle, seen } = setup({
      upstream: () =>
        Response.json(
          {
            error: {
              code: "UNAUTHENTICATED",
              message: "Please sign in again.",
              retryable: false,
              requestId: "req_up",
            },
          },
          { status: 401 },
        ),
    });
    const response = await handle(call("/me"));
    expect(seen).toHaveLength(1);
    expect(await response.json()).toMatchObject({
      error: { code: "UNAUTHENTICATED", requestId: "req_up" },
    });
  });

  it("answers 401 when the session is gone at retry time", async () => {
    const { handle, seen } = setup({ tokens: ["only-one"], upstream: expired });
    expect((await handle(call("/me"))).status).toBe(401);
    expect(seen).toHaveLength(1);
  });
});

describe("upstream failures", () => {
  it("answers UPSTREAM_TIMEOUT after 20 s, and 25 s for analyze", async () => {
    vi.useFakeTimers();
    const hang = (signal: AbortSignal | undefined) =>
      new Promise<Response>((_resolve, reject) =>
        signal?.addEventListener("abort", () => reject(new Error("aborted"))),
      );
    const { deps } = setup();
    const inner = deps.fetch;
    deps.fetch = ((url: URL, init?: RequestInit) => {
      void inner(url, init);
      return hang(init?.signal ?? undefined);
    }) as typeof fetch;
    const handle = createBffHandler(deps);

    const plain = handle(call("/me"));
    await vi.advanceTimersByTimeAsync(20_000);
    const plainResponse = await plain;
    expect(plainResponse.status).toBe(504);
    expect(await plainResponse.json()).toMatchObject({
      error: { code: "UPSTREAM_TIMEOUT", retryable: true },
    });

    const analyze = handle(call("/analyze", json({ code: "x" })));
    let settled = false;
    void analyze.then(() => (settled = true));
    await vi.advanceTimersByTimeAsync(20_000);
    expect(settled).toBe(false);
    await vi.advanceTimersByTimeAsync(5_000);
    expect((await analyze).status).toBe(504);
  });

  it("answers DEPENDENCY_UNAVAILABLE when the Gateway is unreachable", async () => {
    const { handle } = setup({
      upstream: () => {
        throw new TypeError("fetch failed: ECONNREFUSED 10.0.0.5:8080");
      },
    });
    const response = await handle(call("/me"));
    expect(response.status).toBe(503);
    const text = await response.text();
    expect(text).toContain("DEPENDENCY_UNAVAILABLE");
    expect(text).not.toContain("10.0.0.5");
  });

  it("does not follow redirects and never forwards Location", async () => {
    const { handle, seen } = setup({
      upstream: () =>
        new Response(null, { status: 302, headers: { location: "https://evil.example/steal" } }),
    });
    const response = await handle(call("/me"));
    expect(seen).toHaveLength(1);
    expect(nth(seen, 0).redirect).toBe("manual");
    expect(response.status).toBe(503);
    expect(response.headers.get("location")).toBeNull();
    expect(await response.text()).not.toContain("evil.example");
  });

  it("answers DEPENDENCY_UNAVAILABLE when the session store or token signing fails", async () => {
    const failing = setup();
    failing.deps.getSession = vi.fn(async () => {
      throw new Error("redis ECONNREFUSED secret-host");
    });
    const response = await createBffHandler(failing.deps)(call("/me"));
    expect(response.status).toBe(503);
    expect(await response.text()).not.toContain("secret-host");
    expect(failing.seen).toHaveLength(0);
  });

  it("passes Gateway errors such as 429 through with Retry-After", async () => {
    const { handle } = setup({
      upstream: () =>
        Response.json(
          {
            error: {
              code: "RATE_LIMITED",
              message: "Too many requests.",
              retryable: true,
              requestId: "req_up",
            },
          },
          { status: 429, headers: { "retry-after": "12" } },
        ),
    });
    const response = await handle(call("/me"));
    expect(response.status).toBe(429);
    expect(response.headers.get("retry-after")).toBe("12");
  });
});

describe("upstream URL cannot leave the Gateway (SEC-16)", () => {
  const tricks = [
    "/me",
    "//evil.example/x",
    "/@evil.example",
    "@evil.example/x",
    ":@evil.example",
    "\\\\evil.example",
    "/%2f%2fevil.example",
    "/../../evil.example",
    "http://evil.example/x",
    "/\t/evil.example",
    "",
  ];

  it.each(tricks)(
    "buildUpstreamUrl(%j) stays on the Gateway origin under /api/v1/ or is refused",
    (path) => {
      const url = buildUpstreamUrl(GATEWAY, path, "");
      if (url !== null) {
        expect(url.origin).toBe(GATEWAY);
        expect(url.pathname.startsWith("/api/v1/")).toBe(true);
      }
    },
  );

  it("refuses a path that would leave /api/v1/", () => {
    expect(buildUpstreamUrl(GATEWAY, "@evil.example/x", "")).toBeNull();
    expect(buildUpstreamUrl(GATEWAY, "", "")).toBeNull();
  });

  it("keeps a query string out of the host", () => {
    const url = buildUpstreamUrl(GATEWAY, "/scans", "?cursor=@evil.example&x=//evil.example");
    expect(url?.origin).toBe(GATEWAY);
  });

  it.each([
    "/api/bff//evil.example/x",
    "/api/bff/%2f%2fevil.example",
    "/api/bff/%2e%2e/%2e%2e/me",
    "/api/bff/@evil.example",
    "/api/bff/http://evil.example/me",
    "/api/bff/\\evil.example",
    "/api/bff/scans/%2e%2e/admin/users",
    "/api/bff/me%00",
    "/api/bff/me%2f",
    "/api/bff",
    "/api/bff/",
    "/api/bffx/me",
    "/other/me",
  ])("never calls anything but the Gateway for %s", async (path) => {
    const { handle, seen } = setup({ session: { role: "user" } });
    await handle(new Request(`${WEB}${path}`));
    for (const s of seen) {
      expect(s.url.origin).toBe(GATEWAY);
      expect(s.url.pathname.startsWith("/api/v1/")).toBe(true);
    }
    // Nothing that is not on the allow-list reaches the Gateway, and /admin is never reached by a user.
    expect(seen.filter((s) => s.url.pathname.startsWith("/api/v1/admin"))).toHaveLength(0);
  });
});

describe("logging", () => {
  const MARKERS = [
    "MARKER_QUERY",
    "MARKER_COOKIE",
    "MARKER_BODY",
    "MARKER_TOKEN",
    "MARKER_IDEM",
    "MARKER_ID",
  ];

  it("logs method, route pattern, status, duration and request ID, and nothing else", async () => {
    const { handle, logs } = setup({ tokens: ["MARKER_TOKEN"] });
    const response = await handle(
      call("/scans/MARKER_ID/rescan?q=MARKER_QUERY", {
        ...json({ code: "MARKER_BODY" }),
        headers: {
          "content-type": "application/json",
          cookie: "cs.session=MARKER_COOKIE",
          "idempotency-key": "MARKER_IDEM",
        },
      }),
    );
    expect(response.status).toBe(200);
    expect(logs).toEqual([
      {
        method: "POST",
        route: "/scans/:id/rescan",
        status: 200,
        durationMs: 0,
        requestId: "req_generated",
      },
    ]);
    const text = JSON.stringify(logs);
    for (const marker of MARKERS) expect(text).not.toContain(marker);
  });

  it("logs refused and failed requests the same way, with a fixed route placeholder", async () => {
    const { handle, logs } = setup({ session: null });
    await handle(call("/MARKER_ID/MARKER_QUERY?x=MARKER_QUERY"));
    await handle(call("/scans/MARKER_ID"));
    expect(logs.map((l) => [l.route, l.status])).toEqual([
      ["(refused)", 403],
      ["/scans/:id", 401],
    ]);
    for (const marker of MARKERS) expect(JSON.stringify(logs)).not.toContain(marker);
  });

  it("the default logger writes one JSON line with only those fields", () => {
    const spy = vi.spyOn(console, "info").mockImplementation(() => undefined);
    defaultLog({ method: "GET", route: "/me", status: 200, durationMs: 3, requestId: "req_1" });
    expect(spy).toHaveBeenCalledOnce();
    expect(JSON.parse(String(spy.mock.calls[0]?.[0]))).toEqual({
      msg: "bff_request",
      method: "GET",
      route: "/me",
      status: 200,
      durationMs: 3,
      requestId: "req_1",
    });
    spy.mockRestore();
  });
});

describe("BFF-made errors follow the contract envelope (FR-SYS-02)", () => {
  it.each([
    ["FORBIDDEN", () => setup().handle(call("/nope"))],
    ["UNAUTHENTICATED", () => setup({ session: null }).handle(call("/me"))],
    [
      "PAYLOAD_TOO_LARGE",
      () => setup().handle(call("/analyze", { ...json({}), body: "x".repeat(MAX_BODY_BYTES + 1) })),
    ],
    [
      "VALIDATION_ERROR",
      () =>
        setup().handle(
          call("/preferences", {
            method: "PATCH",
            body: "x",
            headers: { "content-type": "text/plain" },
          }),
        ),
    ],
    [
      "DEPENDENCY_UNAVAILABLE",
      () =>
        setup({
          upstream: () => {
            throw new Error("down");
          },
        }).handle(call("/me")),
    ],
  ])("%s validates against ErrorEnvelope", async (code, run) => {
    const response = await run();
    const body: unknown = await response.json();
    expect(body).toMatchObject({ error: { code } });
    expect(validateSchema("gateway", "ErrorEnvelope", body)).toEqual({ valid: true, errors: [] });
    expect(response.headers.get("cache-control")).toBe("no-store");
  });
});
