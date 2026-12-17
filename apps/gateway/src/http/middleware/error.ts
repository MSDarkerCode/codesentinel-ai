// notFound and the error handler (ERROR_HANDLING §4.1, API_RESPONSE_FORMAT §3, FR-SYS-02).
// Responses never contain stack traces, internal messages or submitted values (EH-4).
import type { ErrorRequestHandler, RequestHandler, Response } from "express";
import { AppError, CATALOG, type ErrorCode } from "../../lib/errors.ts";
import { isMongoUnreachable } from "../../data/mongo.ts";
import { isRedisUnreachable } from "../../data/redis.ts";
import { errorFields } from "../../lib/logger.ts";

export const notFound = (): RequestHandler => (_req, _res, next) => {
  next(new AppError("NOT_FOUND"));
};

/**
 * Body-parser error types caused by the request itself: it could not be read. Other errors that
 * happen to carry a 4xx `status` (GitHub or other HTTP client errors) are server-side failures.
 */
const UNREADABLE_REQUEST = new Set([
  "entity.parse.failed",
  "entity.verify.failed",
  "encoding.unsupported",
  "charset.unsupported",
  "request.aborted",
  "request.size.invalid",
  "parameters.too.many",
]);

function parserErrorType(err: unknown): string | undefined {
  const type = (err as { type?: unknown } | null)?.type;
  return typeof type === "string" ? type : undefined;
}

export function normalize(err: unknown): AppError {
  // Request validation throws AppError("VALIDATION_ERROR") itself. Any other error, including a
  // bare ZodError from parsing ML, database or job data, is a server failure (ERROR_HANDLING §4.1).
  if (err instanceof AppError) return err;
  if (isMongoUnreachable(err) || isRedisUnreachable(err))
    return new AppError("DEPENDENCY_UNAVAILABLE", undefined, { cause: err });
  const parserType = parserErrorType(err);
  if (parserType === "entity.too.large") {
    return new AppError("PAYLOAD_TOO_LARGE", undefined, { cause: err });
  }
  if (parserType && UNREADABLE_REQUEST.has(parserType)) {
    return new AppError("MALFORMED_JSON", undefined, { cause: err });
  }
  return new AppError("INTERNAL", undefined, { cause: err });
}

function retryAfterSeconds(error: AppError): number | undefined {
  const value = error.details?.retryAfter;
  return Number.isInteger(value) && (value as number) > 0 ? (value as number) : undefined;
}

function sendEnvelope(
  res: Response,
  requestId: string,
  code: ErrorCode,
  details: AppError["details"],
): void {
  const spec = CATALOG[code];
  res.status(spec.status).json({
    error: {
      code,
      message: spec.message(details),
      ...(details && { details }),
      retryable: spec.retryable,
      requestId,
    },
  });
}

export const errorHandler = (): ErrorRequestHandler => (err, req, res, _next) => {
  if (res.headersSent) {
    // Too late for an envelope. Close the connection ourselves: Express's final handler would
    // print the raw error, message included, to stderr outside the JSON logs.
    res.locals.failure = { code: "INTERNAL", err: errorFields(err, true) };
    res.destroy();
    return;
  }
  const error = normalize(err);
  const spec = CATALOG[error.code];
  res.locals.failure = {
    code: error.code,
    ...(spec.status >= 500 && { err: errorFields(error.cause ?? error, true) }),
  };
  const retryAfter = retryAfterSeconds(error);
  if (retryAfter && (spec.status === 429 || spec.status === 503)) {
    res.set("Retry-After", String(retryAfter));
  }
  // Details are code-specific public hints (API_RESPONSE_FORMAT §3); INTERNAL never has any.
  const details = error.code === "INTERNAL" ? undefined : error.details;
  try {
    sendEnvelope(res, req.id, error.code, details);
  } catch (sendError) {
    // Details that cannot be serialized must not reach Express's HTML error page.
    res.locals.failure = { code: "INTERNAL", err: errorFields(sendError, true) };
    sendEnvelope(res, req.id, "INTERNAL", undefined);
  }
};
