// In-process OpenID Connect provider for tests (AUTHENTICATION_FLOW §8, AUTH_TESTING §1).
// It checks PKCE and signs ID tokens, so the Better Auth callback runs its real verification.
import { createHash, randomUUID } from "node:crypto";
import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { exportJWK, generateKeyPair, SignJWT, type JWK, type CryptoKey } from "jose";

export type StubIdentity = {
  sub: string;
  email: string;
  email_verified: boolean;
  name: string;
  picture?: string;
};

export type StubFaults = {
  /** Sign the ID token for another audience. */
  wrongAudience?: boolean;
  /** Put a different nonce in the ID token. */
  wrongNonce?: boolean;
};

type PendingCode = {
  challenge: string | null;
  nonce: string | null;
  identity: StubIdentity;
  clientId: string;
};

export class OidcStub {
  identity: StubIdentity = {
    sub: "stub-user-1",
    email: "ada@example.com",
    email_verified: true,
    name: "Ada Lovelace",
    picture: "https://example.com/ada.png",
  };
  faults: StubFaults = {};
  /** Number of token requests served (a rejected PKCE verifier does not count). */
  tokenRequests = 0;
  /** Tokens handed out, so tests can look for them in the database. */
  readonly issued: { accessToken: string[]; idToken: string[] } = { accessToken: [], idToken: [] };

  private readonly codes = new Map<string, PendingCode>();
  private server: Server | undefined;
  private privateKey: CryptoKey | undefined;
  private publicJwk: JWK | undefined;
  baseUrl = "";

  async start(): Promise<void> {
    const { publicKey, privateKey } = await generateKeyPair("RS256");
    this.privateKey = privateKey;
    this.publicJwk = { ...(await exportJWK(publicKey)), kid: "stub-key", alg: "RS256", use: "sig" };
    const server = createServer((req, res) => void this.handle(req, res));
    this.server = server;
    await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
    this.baseUrl = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  }

  async stop(): Promise<void> {
    await new Promise<void>((resolve) =>
      this.server ? this.server.close(() => resolve()) : resolve(),
    );
    this.server?.closeAllConnections();
  }

  private async handle(
    req: import("node:http").IncomingMessage,
    res: import("node:http").ServerResponse,
  ): Promise<void> {
    const privateKey = this.privateKey;
    if (!privateKey) throw new Error("stub not started");
    const url = new URL(req.url ?? "/", this.baseUrl);
    const json = (status: number, body: unknown) => {
      res.writeHead(status, { "content-type": "application/json" });
      res.end(JSON.stringify(body));
    };

    if (url.pathname === "/.well-known/openid-configuration") {
      return json(200, {
        issuer: this.baseUrl,
        authorization_endpoint: `${this.baseUrl}/authorize`,
        token_endpoint: `${this.baseUrl}/token`,
        userinfo_endpoint: `${this.baseUrl}/userinfo`,
        jwks_uri: `${this.baseUrl}/jwks`,
        response_types_supported: ["code"],
        subject_types_supported: ["public"],
        id_token_signing_alg_values_supported: ["RS256"],
        code_challenge_methods_supported: ["S256"],
      });
    }
    if (url.pathname === "/jwks") return json(200, { keys: [this.publicJwk] });

    if (url.pathname === "/authorize") {
      const redirectUri = url.searchParams.get("redirect_uri");
      if (!redirectUri) return json(400, { error: "invalid_request" });
      const code = randomUUID();
      this.codes.set(code, {
        challenge: url.searchParams.get("code_challenge"),
        nonce: url.searchParams.get("nonce"),
        identity: this.identity,
        clientId: url.searchParams.get("client_id") ?? "",
      });
      const back = new URL(redirectUri);
      back.searchParams.set("code", code);
      back.searchParams.set("state", url.searchParams.get("state") ?? "");
      res.writeHead(302, { location: back.toString() });
      return void res.end();
    }

    if (url.pathname === "/token" && req.method === "POST") {
      const form = new URLSearchParams(await readBody(req));
      const pending = this.codes.get(form.get("code") ?? "");
      this.codes.delete(form.get("code") ?? "");
      const verifier = form.get("code_verifier");
      const challenge = verifier ? createHash("sha256").update(verifier).digest("base64url") : null;
      if (!pending || !pending.challenge || challenge !== pending.challenge) {
        return json(400, { error: "invalid_grant" });
      }
      this.tokenRequests += 1;
      const accessToken = `at-${randomUUID()}`;
      const idToken = await new SignJWT({
        email: pending.identity.email,
        email_verified: pending.identity.email_verified,
        name: pending.identity.name,
        picture: pending.identity.picture,
        nonce: this.faults.wrongNonce ? "not-the-nonce" : (pending.nonce ?? undefined),
      })
        .setProtectedHeader({ alg: "RS256", kid: "stub-key" })
        .setIssuer(this.baseUrl)
        .setAudience(this.faults.wrongAudience ? "someone-else" : pending.clientId)
        .setSubject(pending.identity.sub)
        .setIssuedAt()
        .setExpirationTime("5m")
        .sign(privateKey);
      this.issued.accessToken.push(accessToken);
      this.issued.idToken.push(idToken);
      return json(200, {
        access_token: accessToken,
        refresh_token: `rt-${randomUUID()}`,
        id_token: idToken,
        token_type: "Bearer",
        expires_in: 3600,
        scope: "openid email profile",
      });
    }

    if (url.pathname === "/userinfo") {
      const { sub, email, email_verified, name, picture } = this.identity;
      return json(200, { sub, email, email_verified, name, picture });
    }
    return json(404, { error: "not_found" });
  }
}

async function readBody(req: import("node:http").IncomingMessage): Promise<string> {
  const chunks: Buffer[] = [];
  for await (const chunk of req) chunks.push(chunk as Buffer);
  return Buffer.concat(chunks).toString("utf8");
}
