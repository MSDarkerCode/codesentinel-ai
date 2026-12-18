// Request context (BACKEND_ARCHITECTURE §3.1): routes build it once from the request and modules
// receive only this, never `req` or `res` (L-2).
import type { Request } from "express";
import type { Logger } from "./logger.ts";
import type { Clock } from "./time.ts";

export type Ctx = {
  requestId: string;
  /** The verified caller, or null for a guest on an optionalUser route. */
  user: { id: string; role: "user" | "admin" } | null;
  now: Date;
  /** Child logger bound to the request ID. */
  log: Logger;
};

export function ctxFrom(req: Request, clock: Clock): Ctx {
  return { requestId: req.id, user: req.user ?? null, now: clock(), log: req.log };
}
