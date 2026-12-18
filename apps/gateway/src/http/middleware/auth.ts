// requireUser: the user-JWT gate for /api/v1 routes (AUTHENTICATION_FLOW §3.1–3.2).
// Order: bearer present → signature, algorithm, iss, aud, exp, lifetime → denylist.
import type { RequestHandler } from "express";
import { AppError } from "../../lib/errors.ts";
import type { Denylist } from "../../modules/auth/denylist.ts";
import type { UserJwtVerifier } from "../../modules/auth/jwt.ts";

/** A real token is well under 1 KB; anything this long is not one. */
const MAX_TOKEN_LENGTH = 4096;
const BEARER = /^Bearer ([A-Za-z0-9._~+/-]+=*)$/i;

/** The compact token from `Authorization: Bearer …`, or undefined. */
export function bearerToken(header: string | undefined): string | undefined {
  const token = header ? BEARER.exec(header)?.[1] : undefined;
  return token && token.length <= MAX_TOKEN_LENGTH ? token : undefined;
}

export type AuthDeps = { verifier: UserJwtVerifier; denylist: Denylist };

/** Verifies the bearer token and the denylist. `required: false` lets a request with no header through as a guest. */
function authenticate({ verifier, denylist }: AuthDeps, required: boolean): RequestHandler {
  return async (req, _res, next) => {
    try {
      const header = req.get("authorization");
      // A guest sends no Authorization header at all. A header that is present but unusable is
      // refused on every route, so a broken or tampered token never degrades to guest access.
      if (!required && header === undefined) return next();
      const token = bearerToken(header);
      if (!token) throw new AppError("UNAUTHENTICATED");
      const result = await verifier.verify(token);
      if (!result.ok) {
        // Expired tokens are retryable: the BFF re-mints once. Everything else is final.
        throw new AppError(result.reason === "expired" ? "TOKEN_EXPIRED" : "UNAUTHENTICATED");
      }
      // Redis failures reach the error handler as DEPENDENCY_UNAVAILABLE: no token is trusted unchecked.
      if (await denylist.isDenied(result.user.id)) throw new AppError("ACCOUNT_DISABLED");
      req.user = result.user;
      next();
    } catch (err) {
      next(err);
    }
  };
}

export const requireUser = (deps: AuthDeps): RequestHandler => authenticate(deps, true);
/** For routes open to guests (#2, #3): no header means guest, any header must be a valid token. */
export const optionalUser = (deps: AuthDeps): RequestHandler => authenticate(deps, false);
