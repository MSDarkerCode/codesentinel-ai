// A stand-in for the Web's Better Auth: an EdDSA key pair, a JWKS endpoint and a token minter.
import { randomUUID } from "node:crypto";
import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import {
  exportJWK,
  generateKeyPair,
  SignJWT,
  type CryptoKey,
  type JWK,
  type JWTPayload,
} from "jose";

export const ISSUER = "https://app.example.test";
export const AUDIENCE = "codesentinel-gateway";

export type Key = { kid: string; privateKey: CryptoKey; publicJwk: JWK };

export async function newKey(kid: string, alg: "EdDSA" | "RS256" = "EdDSA"): Promise<Key> {
  const { publicKey, privateKey } = await generateKeyPair(alg, { extractable: true });
  return { kid, privateKey, publicJwk: { ...(await exportJWK(publicKey)), kid, alg, use: "sig" } };
}

export type MintOptions = {
  key?: Key;
  alg?: string;
  /** Replaces the claim set instead of merging into the defaults. */
  claims?: JWTPayload;
  iss?: string | undefined;
  aud?: string | undefined;
  sub?: string | undefined;
  jti?: string | undefined;
  iat?: number | undefined;
  exp?: number | undefined;
  role?: string;
};

export class TestIdp {
  readonly keys: Key[] = [];
  jwksRequests = 0;
  down = false;
  url = "";
  private server: Server | undefined;

  async start(): Promise<void> {
    this.keys.push(await newKey("key-1"));
    const server = createServer((req, res) => {
      if (req.url !== "/api/auth/jwks") {
        res.writeHead(404).end();
        return;
      }
      this.jwksRequests += 1;
      if (this.down) {
        res.writeHead(503).end();
        return;
      }
      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify({ keys: this.keys.map((k) => k.publicJwk) }));
    });
    this.server = server;
    await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
    this.url = `http://127.0.0.1:${(server.address() as AddressInfo).port}/api/auth/jwks`;
  }

  async stop(): Promise<void> {
    this.server?.closeAllConnections();
    await new Promise<void>((resolve) =>
      this.server ? this.server.close(() => resolve()) : resolve(),
    );
  }

  get key(): Key {
    const key = this.keys[0];
    if (!key) throw new Error("not started");
    return key;
  }

  /** A well-formed token by default; every claim and header can be bent for a test. */
  async mint(options: MintOptions = {}): Promise<string> {
    const now = Math.floor(Date.now() / 1000);
    const has = (k: keyof MintOptions) => k in options;
    const payload: JWTPayload = {
      ...(options.claims ?? { role: options.role ?? "user" }),
    };
    const jwt = new SignJWT(payload).setProtectedHeader({
      alg: options.alg ?? "EdDSA",
      kid: (options.key ?? this.key).kid,
    });
    const iss = has("iss") ? options.iss : ISSUER;
    const aud = has("aud") ? options.aud : AUDIENCE;
    const sub = has("sub") ? options.sub : "usr_1";
    const jti = has("jti") ? options.jti : randomUUID();
    const iat = has("iat") ? options.iat : now;
    const exp = has("exp") ? options.exp : now + 300;
    if (iss !== undefined) jwt.setIssuer(iss);
    if (aud !== undefined) jwt.setAudience(aud);
    if (sub !== undefined) jwt.setSubject(sub);
    if (jti !== undefined) jwt.setJti(jti);
    if (iat !== undefined) jwt.setIssuedAt(iat);
    if (exp !== undefined) jwt.setExpirationTime(exp);
    return jwt.sign((options.key ?? this.key).privateKey);
  }
}

export const b64url = (value: unknown): string =>
  Buffer.from(JSON.stringify(value)).toString("base64url");
