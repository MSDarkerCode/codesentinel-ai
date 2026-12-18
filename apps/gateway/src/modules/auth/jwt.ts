// Verification of the 5-minute user JWT minted by the Web's Better Auth (AUTHENTICATION §4.2,
// AUTHENTICATION_FLOW §3). Self-contained on purpose: it imports only `jose`, so the Web's
// integration tests can run it against the real Better Auth output.
import { createRemoteJWKSet, errors, jwtVerify, type JWTPayload } from "jose";

/** Pinned: never "none" or an HS* algorithm (ADR-0006, AUTHENTICATION §4.1). */
export const JWT_ALGORITHM = "EdDSA";
/** Token lifetime the Web mints (`exp - iat`), seconds. */
export const MAX_TOKEN_LIFETIME_S = 300;
export const CLOCK_TOLERANCE_S = 30;
const JWKS_CACHE_MAX_AGE_MS = 10 * 60_000;
const JWKS_COOLDOWN_MS = 30_000;
const JWKS_TIMEOUT_MS = 5_000;

export type VerifierConfig = { issuer: string; audience: string; jwksUrl: string };
export type AuthUser = { id: string; role: "user" | "admin" };
export type VerifyFailure = "expired" | "invalid" | "jwks_unavailable";
export type VerifyResult = { ok: true; user: AuthUser } | { ok: false; reason: VerifyFailure };

export type UserJwtVerifier = {
  verify: (token: string) => Promise<VerifyResult>;
  /** Fetches the key set once so the first request does not wait for it. Never throws. */
  warm: () => Promise<boolean>;
};

const hasLifetime = (p: JWTPayload): boolean =>
  typeof p.iat === "number" &&
  typeof p.exp === "number" &&
  p.exp - p.iat > 0 &&
  p.exp - p.iat <= MAX_TOKEN_LIFETIME_S;

export function createUserJwtVerifier(
  config: VerifierConfig,
  options: { onJwksFailure?: () => void; jwksCooldownMs?: number } = {},
): UserJwtVerifier {
  const jwks = createRemoteJWKSet(new URL(config.jwksUrl), {
    cacheMaxAge: JWKS_CACHE_MAX_AGE_MS,
    cooldownDuration: options.jwksCooldownMs ?? JWKS_COOLDOWN_MS,
    timeoutDuration: JWKS_TIMEOUT_MS,
  });

  async function verify(token: string): Promise<VerifyResult> {
    let payload: JWTPayload;
    try {
      ({ payload } = await jwtVerify(token, jwks, {
        issuer: config.issuer,
        audience: config.audience,
        algorithms: [JWT_ALGORITHM],
        clockTolerance: CLOCK_TOLERANCE_S,
        // A token older than its intended life is refused even if its `exp` claims otherwise.
        maxTokenAge: `${MAX_TOKEN_LIFETIME_S}s`,
        requiredClaims: ["iat", "exp", "sub", "jti"],
      }));
    } catch (err) {
      return { ok: false, reason: classify(err, options.onJwksFailure) };
    }
    // A token minted with a longer lifetime by mistake is rejected while still young.
    if (!hasLifetime(payload) || typeof payload.sub !== "string" || payload.sub === "") {
      return { ok: false, reason: "invalid" };
    }
    return {
      ok: true,
      user: { id: payload.sub, role: payload.role === "admin" ? "admin" : "user" },
    };
  }

  async function warm(): Promise<boolean> {
    try {
      await jwks.reload();
      return true;
    } catch {
      options.onJwksFailure?.();
      return false;
    }
  }

  return { verify, warm };
}

function classify(err: unknown, onJwksFailure: (() => void) | undefined): VerifyFailure {
  // Only a token whose `exp` has passed is "expired" (the BFF re-mints and retries once).
  if (err instanceof errors.JWTExpired && err.claim === "exp") return "expired";
  if (err instanceof errors.JOSEError) {
    // Key-set trouble (timeout, bad document) is the Web's JWKS being unreachable, not the caller.
    // jose reports a non-200 answer from the key-set URL as a generic error.
    if (
      err instanceof errors.JWKSTimeout ||
      err instanceof errors.JWKSInvalid ||
      err.code === "ERR_JOSE_GENERIC"
    ) {
      onJwksFailure?.();
      return "jwks_unavailable";
    }
    return "invalid";
  }
  // A network failure while fetching the key set surfaces as a TypeError or system error.
  onJwksFailure?.();
  return "jwks_unavailable";
}
