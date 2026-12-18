// Role gate for /api/v1 routes (AUTHORIZATION_RULES §5, AZ-4). Runs after requireUser, which sets
// `req.user` from the verified JWT claim; a request body or header can never set a role.
import type { RequestHandler } from "express";
import { AppError } from "../../lib/errors.ts";

/** 401 when nobody is signed in (a route that forgot requireUser fails closed), 403 for the wrong role. */
export function requireRole(role: "admin"): RequestHandler {
  return (req, _res, next) => {
    if (!req.user) return next(new AppError("UNAUTHENTICATED"));
    next(req.user.role === role ? undefined : new AppError("FORBIDDEN"));
  };
}

export const requireAdmin: RequestHandler = requireRole("admin");
