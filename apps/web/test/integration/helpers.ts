// Containers and a cookie-aware driver for the Better Auth handler (no HTTP server needed).
import type { StartedMongoDBContainer } from "@testcontainers/mongodb";
import { Redis } from "ioredis";
import { MongoClient } from "mongodb";
import { GenericContainer, Wait, type StartedTestContainer } from "testcontainers";
import { createAuth, type Auth } from "../../lib/auth";
import { loadAuthConfig, type AuthConfig } from "../../lib/auth-env";
import { OidcStub, type StubIdentity } from "../support/oidc-stub";

/** Same images as infra/docker-compose.yml and the Gateway tests. */
export const MONGO_IMAGE = "mongo:8.0.40";
export const REDIS_IMAGE = "redis:8.6.10";

export const SECRET = "test-secret-test-secret-test-secret-0123456789";

export async function startRedis(): Promise<StartedTestContainer> {
  return new GenericContainer(REDIS_IMAGE)
    .withExposedPorts(6379)
    .withCommand(["redis-server", "--maxmemory-policy", "noeviction"])
    .withWaitStrategy(Wait.forLogMessage(/Ready to accept connections/))
    .start();
}

let counter = 0;

export type Harness = {
  auth: Auth;
  config: AuthConfig;
  stub: OidcStub;
  mongo: MongoClient;
  redis: Redis;
  dbName: string;
  /** Key prefix of this harness (`ba:{env}:`): each harness has its own, so rate limits do not leak between tests. */
  prefix: string;
  /** Raw Redis client without prefix handling, for looking at `ba:*` keys. */
  keys: () => Promise<string[]>;
  close: () => Promise<void>;
};

export async function startHarness(
  mongoContainer: StartedMongoDBContainer,
  redisContainer: StartedTestContainer,
  options: { publicWebUrl?: string; keyEnv?: string } = {},
): Promise<Harness> {
  const stub = new OidcStub();
  await stub.start();
  const dbName = `auth_it_${process.pid}_${++counter}`;
  const config = loadAuthConfig({
    APP_ENV: "test",
    PUBLIC_WEB_URL: options.publicWebUrl ?? "http://localhost:3000",
    BETTER_AUTH_SECRET: SECRET,
    MONGODB_URI: `mongodb://${mongoContainer.getHost()}:${mongoContainer.getMappedPort(27017)}/?directConnection=true`,
    MONGODB_DB: dbName,
    REDIS_URL: `redis://${redisContainer.getHost()}:${redisContainer.getMappedPort(6379)}`,
    REDIS_KEY_ENV: options.keyEnv ?? `t${counter}`,
    AUTH_TEST_MODE: "1",
    AUTH_TEST_IDP_URL: stub.baseUrl,
  });
  const mongo = new MongoClient(config.mongo.uri);
  await mongo.connect();
  const redis = new Redis(config.redis.url);
  const auth = createAuth(config, { mongo, redis });
  const prefix = `ba:${config.redis.keyEnv}:`;
  return {
    auth,
    config,
    stub,
    mongo,
    redis,
    dbName,
    prefix,
    keys: () => redis.keys(`${prefix}*`),
    close: async () => {
      await mongo.db(dbName).dropDatabase();
      await mongo.close();
      redis.disconnect();
      await stub.stop();
    },
  };
}

/** A minimal cookie jar keyed by cookie name. */
export class Jar {
  private readonly cookies = new Map<string, string>();
  readonly rawSetCookies: string[] = [];

  absorb(response: Response): void {
    for (const line of response.headers.getSetCookie()) {
      this.rawSetCookies.push(line);
      const [pair = ""] = line.split(";");
      const eq = pair.indexOf("=");
      const name = pair.slice(0, eq).trim();
      const value = pair.slice(eq + 1).trim();
      if (value === "" || /max-age=0/i.test(line)) this.cookies.delete(name);
      else this.cookies.set(name, value);
    }
  }

  header(): string {
    return [...this.cookies].map(([k, v]) => `${k}=${v}`).join("; ");
  }

  names(): string[] {
    return [...this.cookies.keys()];
  }

  get(name: string): string | undefined {
    return this.cookies.get(name);
  }
}

export type SignInResult = { jar: Jar; callback: Response; location: string | null };

/** Drives the whole sign-in: start, stub IdP login, callback. Returns the callback response. */
export async function signIn(
  h: Harness,
  identity: StubIdentity,
  options: { callbackURL?: string; jar?: Jar; tamperState?: boolean } = {},
): Promise<SignInResult> {
  const jar = options.jar ?? new Jar();
  h.stub.identity = identity;
  const origin = h.config.origin;

  const start = await h.auth.handler(
    new Request(`${origin}/api/auth/sign-in/social`, {
      method: "POST",
      headers: { "content-type": "application/json", origin, cookie: jar.header() },
      body: JSON.stringify({
        provider: "test-idp",
        callbackURL: options.callbackURL ?? "/dashboard",
      }),
    }),
  );
  jar.absorb(start);
  if (!start.ok)
    throw new Error(
      `sign-in start ${start.status} ${start.headers.get("location")} ${await start.text()}`,
    );
  const { url } = (await start.json()) as { url: string };

  const authorize = await fetch(url, { redirect: "manual" });
  const back = new URL(authorize.headers.get("location") ?? "");
  if (options.tamperState) back.searchParams.set("state", "tampered-state");

  const callback = await h.auth.handler(
    new Request(`${origin}${back.pathname}${back.search}`, { headers: { cookie: jar.header() } }),
  );
  jar.absorb(callback);
  return { jar, callback, location: callback.headers.get("location") };
}
