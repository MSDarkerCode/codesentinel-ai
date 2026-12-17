// One log line per request (LOGGING_MONITORING §3.5, ERROR_HANDLING §7). Logs the route template,
// never the URL (it can carry `?st=` tokens), headers or bodies.
import type { Request, RequestHandler, Response } from "express";
import type { Logger } from "../../lib/logger.ts";

type Level = "info" | "warn" | "error";

/** ERROR_HANDLING §7: 5xx error, 401/403/429 warn, other 4xx info. */
export function failureLevel(status: number, code: string): Level {
  if (status >= 500 || code === "INTERNAL") return "error";
  if (status === 401 || status === 403 || status === 429) return "warn";
  return "info";
}

/**
 * Marks a mount point such as /api/v1. Express resets `req.baseUrl` when an error leaves a router,
 * so the logger reads the prefix recorded here instead.
 */
export function markMount(): RequestHandler {
  return (req, res, next) => {
    res.locals.mountPath = req.baseUrl;
    next();
  };
}

/** Route template such as "/api/v1/scans/:scanId", or "unmatched". */
function routeOf(req: Request, res: Response): string {
  const path = (req.route as { path?: unknown } | undefined)?.path;
  if (typeof path !== "string") return "unmatched";
  return `${res.locals.mountPath ?? req.baseUrl}${path}`;
}

function logRequest(req: Request, res: Response, durationMs: number): void {
  const http = {
    method: req.method,
    route: routeOf(req, res),
    status: res.statusCode,
    durationMs: Math.round(durationMs),
  };
  // A response closed before it finished was aborted by the client or cut off after a crash.
  const aborted = res.writableFinished ? {} : { aborted: true };
  const failure = res.locals.failure;
  if (!failure) {
    req.log.info({ http, ...aborted }, "request_completed");
    return;
  }
  const fields = { http, code: failure.code, ...aborted, ...(failure.err && { err: failure.err }) };
  req.log[failureLevel(http.status, failure.code)](fields, "request_failed");
}

export function httpLogger(logger: Logger): RequestHandler {
  return (req, res, next) => {
    const started = performance.now();
    req.log = logger.child({ requestId: req.id });
    res.once("close", () => logRequest(req, res, performance.now() - started));
    next();
  };
}
