// Request ID at the edge (FR-SYS-03, API_RESPONSE_FORMAT §4): keep a well-formed X-Request-Id,
// otherwise generate one, and echo it on every response.
import type { RequestHandler } from "express";
import { isValidRequestId, newRequestId } from "../../lib/ids.ts";

export const REQUEST_ID_HEADER = "X-Request-Id";

export function requestId(): RequestHandler {
  return (req, res, next) => {
    const incoming = req.get(REQUEST_ID_HEADER);
    req.id = isValidRequestId(incoming) ? incoming : newRequestId();
    res.set(REQUEST_ID_HEADER, req.id);
    next();
  };
}
