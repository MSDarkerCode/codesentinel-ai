// T-AUTH-004 against real Better Auth: the cookie the proxy looks for is the cookie Better Auth really
// sets and clears, over http and https (FR-AUTH-04, AUTH-01, AUTH-08).
import { MongoDBContainer, type StartedMongoDBContainer } from "@testcontainers/mongodb";
import { NextRequest } from "next/server";
import type { StartedTestContainer } from "testcontainers";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { safeNext } from "../../lib/auth-redirect";
import { proxy } from "../../proxy";
import type { StubIdentity } from "../support/oidc-stub";
import { Jar, MONGO_IMAGE, signIn, startHarness, startRedis, type Harness } from "./helpers";

let mongoC: StartedMongoDBContainer;
let redisC: StartedTestContainer;
const harnesses: Harness[] = [];

const ada: StubIdentity = {
  sub: "g-ada",
  email: "ada@example.com",
  email_verified: true,
  name: "Ada",
};

beforeAll(async () => {
  [mongoC, redisC] = await Promise.all([new MongoDBContainer(MONGO_IMAGE).start(), startRedis()]);
});
afterAll(async () => {
  for (const h of harnesses) await h.close();
  await Promise.all([mongoC?.stop(), redisC?.stop()]);
});

async function harness(publicWebUrl?: string): Promise<Harness> {
  const h = await startHarness(mongoC, redisC, publicWebUrl ? { publicWebUrl } : {});
  harnesses.push(h);
  return h;
}

const visit = (h: Harness, path: string, jar?: Jar) =>
  proxy(
    new NextRequest(`${h.config.origin}${path}`, jar ? { headers: { cookie: jar.header() } } : {}),
  );
const passes = (r: Response) => r.headers.get("x-middleware-next") === "1";

describe("FR-AUTH-04 protected pages redirect and return correctly", () => {
  it.each([
    ["http", undefined, "cs.session_token"],
    ["https", "https://app.example.test", "__Secure-cs.session_token"],
  ])(
    "over %s: signed out → /login?next=, signed in → through, return to the page",
    async (_n, url, cookie) => {
      const h = await harness(url);

      const out = visit(h, "/history?page=2");
      expect(out.status).toBe(307);
      const login = new URL(out.headers.get("location") ?? "");
      expect(login.origin).toBe(h.config.origin);
      expect(login.pathname).toBe("/login");
      const next = login.searchParams.get("next");
      expect(next).toBe("/history?page=2");

      // The login page starts sign-in with safeNext(next); the callback sends the browser back there.
      const { jar, location } = await signIn(h, ada, { callbackURL: safeNext(next) });
      expect(jar.names()).toContain(cookie);
      expect(location).toBe("/history?page=2");

      expect(passes(visit(h, "/history?page=2", jar))).toBe(true);
      expect(passes(visit(h, "/dashboard", jar))).toBe(true);
    },
  );

  it("redirects again after sign-out clears the cookie", async () => {
    const h = await harness();
    const { jar } = await signIn(h, ada);
    expect(passes(visit(h, "/dashboard", jar))).toBe(true);

    const out = await h.auth.handler(
      new Request(`${h.config.origin}/api/auth/sign-out`, {
        method: "POST",
        headers: {
          "content-type": "application/json",
          origin: h.config.origin,
          cookie: jar.header(),
        },
        body: "{}",
      }),
    );
    expect(out.ok).toBe(true);
    jar.absorb(out);

    expect(jar.names()).not.toContain("cs.session_token");
    expect(visit(h, "/dashboard", jar).status).toBe(307);
  });

  it("is only an optimistic check: a forged cookie passes the proxy and the session lookup rejects it", async () => {
    const h = await harness();
    const forged = new Jar();
    forged.absorb(
      new Response(null, { headers: { "set-cookie": "cs.session_token=forged.value; Path=/" } }),
    );

    expect(passes(visit(h, "/dashboard", forged))).toBe(true);
    expect(
      await h.auth.api.getSession({ headers: new Headers({ cookie: forged.header() }) }),
    ).toBeNull();
  });
});
