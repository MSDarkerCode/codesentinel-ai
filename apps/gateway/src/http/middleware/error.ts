// notFound and the error handler (ERROR_HANDLING §4.1, API_RESPONSE_FORMAT §3, FR-SYS-02).
// Responses never contain stack traces, internal messages or submitted values (EH-4).
import type { ErrorRequestHandler, RequestHandler } from "express";
import { ZodError } from "zod";
import { AppError, CATALOG, toFieldErrors } from "../../lib/errors.ts";
import { errorFields } from "../../lib/logger.ts";

export const notFound = (): RequestHandler => (_req, _res, next) => {
  next(new AppError("NOT_FOUND"));
};

/** Errors from Express's body parser carry a `type` such as "entity.too.large". */
function parserErrorType(err: unknown): string | undefined {
  const type = (err as { type?: unknown } | null)?.type;
  return typeof type === "string" && type.startsWith("entity.") ? type : undefined;
}

function clientStatus(err: unknown): number | undefined {
  const status = (err as { status?: unknown } | null)?.status;
  return typeof status === "number" && status >= 400 && status < 500 ? status : undefined;
}

export function normalize(err: unknown): AppError {
  if (err instanceof AppError) return err;
  if (err instanceof ZodError) {
    return new AppError("VALIDATION_ERROR", { fields: toFieldErrors(err) }, { cause: err });
  }
  const parserType = parserErrorType(err);
  if (parserType === "entity.too.large") {
    return new AppError("PAYLOAD_TOO_LARGE", undefined, { cause: err });
  }
  // Unparseable JSON, a wrong charset or a truncated body: the request could not be read.
  if (parserType || clientStatus(err)) {
    return new AppError("MALFORMED_JSON", undefined, { cause: err });
  }
  return new AppError("INTERNAL", undefined, { cause: err });
}

function retryAfterSeconds(error: AppError): number | undefined {
  const value = error.details?.retryAfter;
  return Number.isInteger(value) && (value as number) > 0 ? (value as number) : undefined;
}

export const errorHandler = (): ErrorRequestHandler => (err, req, res, next) => {
  const error = normalize(err);
  const spec = CATALOG[error.code];
  const isServerError = spec.status >= 500;
  if (res.headersSent) {
    // Too late for an envelope: record the failure and let Express close the connection.
    res.locals.failure = { code: "INTERNAL", err: errorFields(err, true) };
    next(err);
    return;
  }
  res.locals.failure = {
    code: error.code,
    ...(isServerError && { err: errorFields(error.cause ?? error, true) }),
  };
  const retryAfter = retryAfterSeconds(error);
  if (retryAfter && (spec.status === 429 || spec.status === 503)) {
    res.set("Retry-After", String(retryAfter));
  }
  res.status(spec.status).json({
    error: {
      code: error.code,
      message: spec.message(error.details),
      ...(error.details && !isServerError && { details: error.details }),
      retryable: spec.retryable,
      requestId: req.id,
    },
  });
};
