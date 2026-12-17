// Response helpers (API_RESPONSE_FORMAT §6): handlers return a Reply instead of calling res.json.
// The route registry (T-GW-002) extends this with ok/page/accepted/noContent and mappers.
import type { Response } from "express";

export type Reply = { status: number; body: object };

export const respond = {
  /** A composite view or probe body, sent as-is. */
  view: (body: object, status = 200): Reply => ({ status, body }),
};

export function send(res: Response, reply: Reply): void {
  res.status(reply.status).json(reply.body);
}
