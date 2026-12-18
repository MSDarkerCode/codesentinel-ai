// Route registry (API_SPECIFICATION §1): every /api/v1 route is declared as data and mounted here,
// so middleware order, authorization and the contract-coverage test come from one list (AZ-1).
// Order per route: authenticate → denylist → role → flag → rate limit → validate → handler → send.
import { Router, type RequestHandler } from "express";
import type { ZodType } from "zod";
import { z } from "zod";
import type { Flags, FlagName } from "../../config/flags.ts";
import { AppError, toFieldErrors } from "../../lib/errors.ts";
import { ctxFrom, type Ctx } from "../../lib/ctx.ts";
import type { Clock } from "../../lib/time.ts";
import { optionalUser, requireUser, type AuthDeps } from "../middleware/auth.ts";
import { requireAdmin } from "../middleware/authorize.ts";
import { send, type Reply } from "../respond.ts";

/** Rate-limit tiers of RATE_LIMITING §2. The limiter itself arrives with T-GW-003. */
export const RATE_TIERS = [
  "read",
  "write",
  "analyze",
  "guest-analyze",
  "explain",
  "export",
  "search",
  "assist",
  "stream",
  "beacon",
  "webhook",
  "admin",
] as const;
export type RateTier = (typeof RATE_TIERS)[number];

/** Access classes this registry mounts. Token and webhook routes join with the tasks that need them. */
export type RouteAuth = "user" | "optionalUser" | "admin";
export type HttpVerb = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

type Schemas = { params?: ZodType; query?: ZodType; body?: ZodType };
type Out<S extends Schemas, K extends keyof Schemas> =
  S extends Record<K, infer T extends ZodType> ? z.output<T> : undefined;
export type Input<S extends Schemas> = {
  params: Out<S, "params">;
  query: Out<S, "query">;
  body: Out<S, "body">;
};

export type RouteDef<S extends Schemas = Schemas> = {
  /** "me.get": stable ID used in tests and logs. */
  id: string;
  method: HttpVerb;
  /** Express path under /api/v1, e.g. "/scans/:scanId". */
  path: string;
  auth: RouteAuth;
  rate: RateTier;
  /** A route behind an off flag answers 404 NOT_FOUND (AZ-6). */
  flag?: FlagName;
  schemas?: S;
  /** Calls one module function and returns a Reply. */
  handler: (ctx: Ctx, input: Input<S>) => Promise<Reply>;
};
export type AnyRoute = RouteDef;

/** Keeps each route's schema types while letting different routes share one list. */
export function defineRoute<const S extends Schemas = Record<never, never>>(
  def: RouteDef<S>,
): AnyRoute {
  // The handler's input type depends on S; the registry only ever calls it with what S parsed.
  return def as unknown as AnyRoute;
}

export type RegistryDeps = {
  auth: AuthDeps;
  flags: Flags;
  clock: Clock;
  /** Plugged in by T-GW-003; without it the tier is recorded but not enforced. */
  rateLimit?: (tier: RateTier) => RequestHandler;
};

/** Unknown query parameters are rejected, so typos surface early (REQUEST_VALIDATION §4.2). */
const NO_PARAMS = z.object({}).strict();

const requireFlag =
  (flags: Flags, flag: FlagName): RequestHandler =>
  (_req, _res, next) =>
    next(flags[flag] ? undefined : new AppError("NOT_FOUND"));

type Parsed = { params: unknown; query: unknown; body: unknown };
/** What validation parsed for a request, read by the handler wrapper. */
const parsed = new WeakMap<object, Parsed>();

function validate(schemas: Schemas | undefined): RequestHandler {
  const params = schemas?.params ?? NO_PARAMS;
  const query = schemas?.query ?? NO_PARAMS;
  return (req, _res, next) => {
    const path = params.safeParse(req.params);
    // A malformed path ID looks exactly like a missing one (REQUEST_VALIDATION §4.1, AZ-3).
    if (!path.success) return next(new AppError("NOT_FOUND"));
    const q = query.safeParse(req.query);
    if (!q.success) {
      return next(new AppError("VALIDATION_ERROR", { fields: toFieldErrors(q.error, "query") }));
    }
    let body: unknown;
    if (schemas?.body) {
      const b = schemas.body.safeParse(req.body);
      if (!b.success) {
        return next(new AppError("VALIDATION_ERROR", { fields: toFieldErrors(b.error, "body") }));
      }
      body = b.data;
    }
    parsed.set(req, { params: path.data, query: q.data, body });
    next();
  };
}

const SUPPORTED_AUTH: ReadonlySet<string> = new Set<RouteAuth>(["user", "optionalUser", "admin"]);

/** Mounts every route on `router`. Throws at startup on an unsafe or duplicate declaration (AZ-1). */
export function registerRoutes(
  router: Router,
  defs: readonly AnyRoute[],
  deps: RegistryDeps,
): Router {
  const seen = new Set<string>();
  for (const def of defs) {
    const signature = `${def.method} ${def.path}`;
    if (seen.has(signature) || !SUPPORTED_AUTH.has(def.auth) || !RATE_TIERS.includes(def.rate)) {
      throw new Error(`Invalid route declaration: ${def.id}`);
    }
    seen.add(signature);

    const chain: RequestHandler[] = [
      def.auth === "optionalUser" ? optionalUser(deps.auth) : requireUser(deps.auth),
    ];
    if (def.auth === "admin") chain.push(requireAdmin);
    if (def.flag) chain.push(requireFlag(deps.flags, def.flag));
    if (deps.rateLimit) chain.push(deps.rateLimit(def.rate));
    chain.push(validate(def.schemas));

    const handle: RequestHandler = async (req, res) => {
      const input = parsed.get(req) as Input<Schemas>;
      send(res, await def.handler(ctxFrom(req, deps.clock), input));
    };
    router[def.method.toLowerCase() as Lowercase<HttpVerb>](def.path, ...chain, handle);
  }
  return router;
}
